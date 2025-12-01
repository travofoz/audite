"""
Voice Activity Detection for Audite
Detects speech in audio streams to reduce processing of silence
"""

import logging
import threading
import time
from collections import deque
from typing import Any, Dict, List, Optional

import numpy as np

logger = logging.getLogger(__name__)

try:
    import webrtcvad

    WEBRTC_VAD_AVAILABLE = True
except ImportError:
    WEBRTC_VAD_AVAILABLE = False
    logger.warning("webrtcvad not available. Install with: pip install webrtcvad")


class VoiceActivityDetector:
    """Voice Activity Detection using WebRTC VAD"""

    def __init__(
        self,
        aggressiveness: int = 3,
        sample_rate: int = 16000,
        frame_duration: int = 30,
        speech_threshold: int = 3,
        silence_threshold: int = 5,
    ):
        """
        Initialize VAD

        Args:
            aggressiveness: VAD aggressiveness (0-3, higher = more aggressive)
            sample_rate: Audio sample rate (must be 8000, 16000, 32000, or 48000)
            frame_duration: Frame duration in ms (10, 20, or 30)
            speech_threshold: Minimum consecutive speech frames to detect speech
            silence_threshold: Minimum consecutive silence frames to end speech
        """
        self.aggressiveness = aggressiveness
        self.sample_rate = sample_rate
        self.frame_duration = frame_duration
        self.speech_threshold = speech_threshold
        self.silence_threshold = silence_threshold

        # Initialize VAD
        self.vad = None
        if WEBRTC_VAD_AVAILABLE:
            try:
                self.vad = webrtcvad.Vad(aggressiveness)  # type: ignore
                logger.info(
                    "VAD initialized with aggressiveness=%d, sample_rate=%dHz",
                    aggressiveness,
                    sample_rate,
                )
            except Exception as e:
                logger.error("Failed to initialize VAD: %s", e)
                self.vad = None
        else:
            logger.warning("VAD not available - will process all audio")

        # Frame size calculation
        self.frame_size = int(sample_rate * frame_duration / 1000)
        self.bytes_per_frame = self.frame_size * 2  # 16-bit audio

        # Speech detection state
        self.speech_buffer = deque(maxlen=10)

        # Thresholds already set from parameters

        # Statistics
        self.total_frames = 0
        self.speech_frames = 0
        self.current_speech_duration = 0
        self.last_speech_time = None

        self.lock = threading.Lock()

    def is_speech_frame(self, audio_frame: bytes) -> bool:
        """Check if single frame contains speech"""
        if not self.vad:
            return True  # No VAD available, assume speech

        try:
            # Ensure frame is correct size
            if len(audio_frame) != self.bytes_per_frame:
                return False

            return self.vad.is_speech(audio_frame, self.sample_rate)
        except Exception as e:
            logger.error(f"VAD error: {e}")
            return False

    def process_audio(self, audio_data: np.ndarray) -> bool:
        """Process audio data and return if speech is detected"""
        if not isinstance(audio_data, np.ndarray):
            return False

        # Convert to bytes for VAD
        try:
            audio_bytes = (audio_data * 32768).astype(np.int16).tobytes()
        except (ValueError, OverflowError) as e:
            logger.warning(f"Audio conversion error: {e}")
            return False

        # Process in frames
        speech_frames = 0
        total_frames = 0

        with self.lock:
            for i in range(
                0, len(audio_bytes) - self.bytes_per_frame + 1, self.bytes_per_frame
            ):
                frame = audio_bytes[i : i + self.bytes_per_frame]

                if self.is_speech_frame(frame):
                    speech_frames += 1

                total_frames += 1
                self.total_frames += 1

            # Update speech buffer
            if total_frames > 0:
                speech_ratio = speech_frames / total_frames
                is_speech = speech_ratio > 0.3  # 30% speech threshold
                self.speech_buffer.append(is_speech)

                # Update statistics
                if is_speech:
                    self.speech_frames += 1
                    self.current_speech_duration += self.frame_duration / 1000.0
                    self.last_speech_time = time.time()
                else:
                    self.current_speech_duration = 0

            return self.has_continuous_speech()

    def has_continuous_speech(self) -> bool:
        """Check if there's continuous speech above threshold"""
        return sum(self.speech_buffer) >= self.speech_threshold

    def has_speech_ended(self) -> bool:
        """Check if speech has ended (consecutive silence)"""
        if len(self.speech_buffer) < self.silence_threshold:
            return False

        # Check if recent frames are mostly silence
        recent_frames = list(self.speech_buffer)[-self.silence_threshold :]
        return sum(recent_frames) < (self.silence_threshold // 2)

    def get_speech_ratio(self) -> float:
        """Get ratio of speech frames in recent buffer"""
        if not self.speech_buffer:
            return 0.0
        return sum(self.speech_buffer) / len(self.speech_buffer)

    def filter_speech_segments(self, audio_data: np.ndarray) -> List[np.ndarray]:
        """Filter audio data to return only speech segments"""
        if not isinstance(audio_data, np.ndarray):
            return []

        try:
            audio_bytes = (audio_data * 32768).astype(np.int16).tobytes()
        except (ValueError, OverflowError) as e:
            logger.warning(f"Audio conversion error: {e}")
            return []

        speech_segments = []
        current_segment = []
        in_speech = False

        with self.lock:
            for i in range(
                0, len(audio_bytes) - self.bytes_per_frame + 1, self.bytes_per_frame
            ):
                frame = audio_bytes[i : i + self.bytes_per_frame]
                is_speech = self.is_speech_frame(frame)

                if is_speech and not in_speech:
                    # Start of speech segment
                    in_speech = True
                    current_segment = []
                elif not is_speech and in_speech:
                    # End of speech segment
                    in_speech = False
                    if current_segment:
                        segment_bytes = b"".join(current_segment)
                        segment_audio = (
                            np.frombuffer(segment_bytes, dtype=np.int16).astype(
                                np.float32
                            )
                            / 32768.0
                        )
                        speech_segments.append(segment_audio)
                        current_segment = []

                if in_speech:
                    current_segment.append(frame)

            # Handle case where audio ends during speech
            if in_speech and current_segment:
                segment_bytes = b"".join(current_segment)
                segment_audio = (
                    np.frombuffer(segment_bytes, dtype=np.int16).astype(np.float32)
                    / 32768.0
                )
                speech_segments.append(segment_audio)

        return speech_segments

    def update_aggressiveness(self, aggressiveness: int):
        """Update VAD aggressiveness"""
        if not (0 <= aggressiveness <= 3):
            logger.error(f"Invalid aggressiveness: {aggressiveness}. Must be 0-3")
            return

        self.aggressiveness = aggressiveness
        if WEBRTC_VAD_AVAILABLE and self.vad:
            try:
                self.vad = webrtcvad.Vad(aggressiveness)  # type: ignore
                logger.info("VAD aggressiveness updated to %d", aggressiveness)
            except Exception as e:
                logger.error("Failed to update VAD aggressiveness: %s", e)

    def update_thresholds(
        self,
        speech_threshold: Optional[int] = None,
        silence_threshold: Optional[int] = None,
    ):
        """Update speech and silence thresholds"""
        if speech_threshold is not None:
            self.speech_threshold = max(1, speech_threshold)  # Minimum 1
            logger.info("Speech threshold updated to %d", self.speech_threshold)

        if silence_threshold is not None:
            self.silence_threshold = max(1, silence_threshold)  # Minimum 1
            logger.info("Silence threshold updated to %d", self.silence_threshold)

    def update_frame_duration(self, frame_duration: int):
        """Update frame duration"""
        if frame_duration not in [10, 20, 30]:
            logger.error(
                f"Invalid frame duration: {frame_duration}. Must be 10, 20, or 30"
            )
            return

        self.frame_duration = frame_duration
        self.frame_size = int(self.sample_rate * frame_duration / 1000)
        self.bytes_per_frame = self.frame_size * 2

        logger.info(f"Frame duration updated to {frame_duration}ms")

    def load_config_from_manager(self, config_manager):
        """Load VAD configuration from ConfigManager"""
        if not config_manager:
            return

        # Load VAD configuration
        vad_config = config_manager.get("vad", {})

        # Update settings
        self.update_aggressiveness(vad_config.get("aggressiveness", 3))
        self.update_thresholds(
            speech_threshold=vad_config.get("speech_threshold", 3),
            silence_threshold=vad_config.get("silence_threshold", 5),
        )
        self.update_frame_duration(vad_config.get("frame_duration", 30))

        logger.info("Loaded VAD configuration from ConfigManager")

    def get_current_config(self) -> Dict[str, Any]:
        """Get current VAD configuration"""
        return {
            "aggressiveness": self.aggressiveness,
            "sample_rate": self.sample_rate,
            "frame_duration": self.frame_duration,
            "speech_threshold": self.speech_threshold,
            "silence_threshold": self.silence_threshold,
            "vad_available": self.vad is not None,
        }

    def get_status(self) -> Dict[str, Any]:
        """Get VAD status information"""
        with self.lock:
            speech_ratio = self.get_speech_ratio()
            total_ratio = self.speech_frames / max(self.total_frames, 1)

            return {
                "aggressiveness": self.aggressiveness,
                "sample_rate": self.sample_rate,
                "frame_duration": self.frame_duration,
                "frame_size": self.frame_size,
                "vad_available": self.vad is not None,
                "speech_ratio": speech_ratio,
                "total_speech_ratio": total_ratio,
                "is_speech_detected": self.has_continuous_speech(),
                "current_speech_duration": self.current_speech_duration,
                "total_frames_processed": self.total_frames,
                "speech_frames_detected": self.speech_frames,
                "buffer_size": len(self.speech_buffer),
                "last_speech_time": self.last_speech_time,
            }

    def reset_statistics(self):
        """Reset VAD statistics"""
        with self.lock:
            self.total_frames = 0
            self.speech_frames = 0
            self.current_speech_duration = 0
            self.last_speech_time = None
            self.speech_buffer.clear()
            logger.info("VAD statistics reset")

    def get_performance_metrics(self) -> Dict[str, float]:
        """Get VAD performance metrics"""
        with self.lock:
            if self.total_frames == 0:
                return {
                    "silence_reduction": 0.0,
                    "speech_detection_rate": 0.0,
                    "processing_efficiency": 1.0,
                }

            silence_ratio = 1.0 - (self.speech_frames / self.total_frames)
            speech_detection_rate = self.speech_frames / self.total_frames

            # Estimate processing efficiency (how much silence we're filtering out)
            processing_efficiency = 1.0 - silence_ratio

            return {
                "silence_reduction": silence_ratio
                * 100,  # Percentage of silence filtered
                "speech_detection_rate": speech_detection_rate
                * 100,  # Percentage of frames with speech
                "processing_efficiency": processing_efficiency
                * 100,  # Overall efficiency
            }


class SimpleVAD:
    """Simple energy-based VAD fallback when webrtcvad is not available"""

    def __init__(self, threshold: float = 0.01, sample_rate: int = 16000):
        self.threshold = threshold
        self.sample_rate = sample_rate
        self.frame_size = int(sample_rate * 0.03)  # 30ms frames

    def is_speech_frame(self, audio_frame: np.ndarray) -> bool:
        """Simple energy-based speech detection"""
        if not isinstance(audio_frame, np.ndarray):
            return False

        # Calculate RMS energy
        energy = np.sqrt(np.mean(audio_frame**2))
        return energy > self.threshold

    def process_audio(self, audio_data: np.ndarray) -> bool:
        """Process audio and return speech detection"""
        if not isinstance(audio_data, np.ndarray):
            return False

        # Process in frames
        frames = []
        for i in range(0, len(audio_data) - self.frame_size + 1, self.frame_size):
            frame = audio_data[i : i + self.frame_size]
            frames.append(self.is_speech_frame(frame))

        # Return True if any frame has speech
        return any(frames) if frames else False
