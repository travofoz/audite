"""
Audio processing module for Audite
Handles device management, audio recording, and preprocessing
"""

import logging
import queue
import threading
import time
from typing import Dict, List, Optional

# Import ModelManager for integration
try:
    from ..models.model_manager import ModelManager

    MODEL_MANAGER_AVAILABLE = True
except ImportError:
    MODEL_MANAGER_AVAILABLE = False
    ModelManager = None

logger = logging.getLogger(__name__)

try:
    import pyaudio

    PYAUDIO_AVAILABLE = True
except ImportError:
    PYAUDIO_AVAILABLE = False
    logger.warning("PyAudio not available. Install with: pip install pyaudio")

try:
    import numpy as np
    import soundfile as sf

    SOUNDFILE_AVAILABLE = True
except ImportError:
    SOUNDFILE_AVAILABLE = False
    logger.warning("SoundFile not available. Install with: pip install soundfile")


class AudioProcessor:
    """Handles audio recording, device management, and preprocessing"""

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        chunk_size: int = 1024,
        format: int = None,
        model_manager=None,
    ):
        """
        Initialize audio processor

        Args:
            sample_rate: Audio sample rate (16kHz for Whisper)
            channels: Number of audio channels (1 for mono)
            chunk_size: Audio buffer size
            format: PyAudio format (defaults to paInt16)
        """
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk_size = chunk_size
        self.model_manager = model_manager

        if PYAUDIO_AVAILABLE:
            self.format = format or pyaudio.paInt16
        else:
            self.format = None

        self.audio = None
        self.stream = None
        self.is_recording = False
        self.recording_thread = None
        self.audio_queue = queue.Queue()
        self.stop_event = threading.Event()

    def list_audio_devices(self) -> List[Dict]:
        """List available audio input devices"""
        if not PYAUDIO_AVAILABLE:
            logger.error("PyAudio not available")
            return []

        devices = []
        try:
            self.audio = pyaudio.PyAudio()

            for i in range(self.audio.get_device_count()):
                device_info = self.audio.get_device_info_by_index(i)

                # Only include input devices
                if device_info.get("maxInputChannels", 0) > 0:
                    devices.append(
                        {
                            "id": i,
                            "name": device_info.get("name", f"Device {i}"),
                            "channels": device_info.get("maxInputChannels", 0),
                            "sample_rate": int(device_info.get("defaultSampleRate", 0)),
                            "is_default": device_info.get(
                                "isDefaultInputDevice", False
                            ),
                        }
                    )

            self.audio.terminate()
            self.audio = None

            logger.info(f"Found {len(devices)} audio input devices")
            return devices

        except Exception as e:
            logger.error(f"Failed to list audio devices: {e}")
            return []

    def get_default_device(self) -> Optional[Dict]:
        """Get the default audio input device"""
        devices = self.list_audio_devices()
        for device in devices:
            if device.get("is_default"):
                return device
        return devices[0] if devices else None

    def initialize_device(self, device_id: Optional[int] = None) -> bool:
        """Initialize audio device for recording"""
        if not PYAUDIO_AVAILABLE:
            logger.error("PyAudio not available")
            return False

        try:
            self.audio = pyaudio.PyAudio()

            if device_id is None:
                device_info = self.audio.get_default_input_device_info()
                device_id = device_info["index"]
                logger.info(f"Using default audio device: {device_info['name']}")
            else:
                device_info = self.audio.get_device_info_by_index(device_id)
                logger.info(f"Using audio device {device_id}: {device_info['name']}")

            # Test if we can open the device
            test_stream = self.audio.open(
                format=self.format,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                input_device_index=device_id,
                frames_per_buffer=self.chunk_size,
            )
            test_stream.close()

            logger.info("Audio device initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize audio device: {e}")
            if self.audio:
                self.audio.terminate()
                self.audio = None
            return False

    def start_recording(self, device_id: Optional[int] = None) -> bool:
        """Start audio recording in a separate thread"""
        if not PYAUDIO_AVAILABLE:
            logger.error("PyAudio not available")
            return False

        if self.is_recording:
            logger.warning("Recording already in progress")
            return False

        if not self.initialize_device(device_id):
            return False

        try:
            self.stream = self.audio.open(
                format=self.format,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                input_device_index=device_id,
                frames_per_buffer=self.chunk_size,
            )

            self.is_recording = True
            self.stop_event.clear()
            self.recording_thread = threading.Thread(target=self._record_audio)
            self.recording_thread.daemon = True
            self.recording_thread.start()

            logger.info("Audio recording started")
            return True

        except Exception as e:
            logger.error(f"Failed to start recording: {e}")
            self.cleanup()
            return False

    def stop_recording(self) -> None:
        """Stop audio recording"""
        if not self.is_recording:
            return

        logger.info("Stopping audio recording...")
        self.is_recording = False
        self.stop_event.set()

        if self.recording_thread:
            self.recording_thread.join(timeout=2.0)

        self.cleanup()
        logger.info("Audio recording stopped")

    def _record_audio(self) -> None:
        """Record audio in a continuous loop"""
        try:
            while self.is_recording and not self.stop_event.is_set():
                try:
                    data = self.stream.read(
                        self.chunk_size, exception_on_overflow=False
                    )
                    self.audio_queue.put(data)
                except Exception as e:
                    logger.warning(f"Audio read error: {e}")
                    break

        except Exception as e:
            logger.error(f"Recording thread error: {e}")
        finally:
            self.is_recording = False

    def get_audio_chunk(self, timeout: float = 1.0) -> Optional[bytes]:
        """Get a single chunk of audio data"""
        try:
            return self.audio_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def save_audio_buffer(
        self,
        audio_data: List[bytes],
        output_path: str,
        duration_secs: Optional[float] = None,
    ) -> bool:
        """Save audio buffer to file"""
        if not SOUNDFILE_AVAILABLE:
            logger.error("SoundFile not available for saving audio")
            return False

        try:
            # Convert byte data to numpy array
            audio_bytes = b"".join(audio_data)

            # Convert to numpy array (assuming 16-bit PCM)
            audio_array = np.frombuffer(audio_bytes, dtype=np.int16)

            # Convert to float32 and normalize
            audio_float = audio_array.astype(np.float32) / 32768.0

            # Calculate duration if not provided
            if duration_secs is None:
                duration_secs = len(audio_float) / self.sample_rate

            logger.info(f"Saving {duration_secs:.1f}s of audio to {output_path}")

            # Save using soundfile
            sf.write(output_path, audio_float, self.sample_rate)

            logger.info(f"Audio saved successfully: {output_path}")
            return True

        except Exception as e:
            logger.error(f"Failed to save audio: {e}")
            return False

    def get_audio_buffer(
        self, max_chunks: int = 100, timeout: float = 1.0
    ) -> List[bytes]:
        """Get multiple audio chunks as a buffer"""
        buffer = []
        chunks_collected = 0

        while chunks_collected < max_chunks and self.is_recording:
            chunk = self.get_audio_chunk(timeout)
            if chunk:
                buffer.append(chunk)
                chunks_collected += 1
            else:
                break

        return buffer

    def save_recording(
        self, output_path: str, duration_secs: Optional[float] = None
    ) -> bool:
        """Save current recording to file"""
        if not self.is_recording:
            logger.warning("No active recording to save")
            return False

        # Collect audio chunks
        audio_buffer = []
        temp_queue = queue.Queue()

        # Move existing audio to temporary buffer
        while not self.audio_queue.empty():
            try:
                chunk = self.audio_queue.get_nowait()
                audio_buffer.append(chunk)
                temp_queue.put(chunk)
            except queue.Empty:
                break

        # Put chunks back for continued recording
        while not temp_queue.empty():
            try:
                chunk = temp_queue.get_nowait()
                self.audio_queue.put(chunk)
            except queue.Empty:
                break

        if not audio_buffer:
            logger.warning("No audio data to save")
            return False

        return self.save_audio_buffer(audio_buffer, output_path, duration_secs)

    def cleanup(self) -> None:
        """Clean up audio resources"""
        self.is_recording = False  # Stop recording flag

        if self.stream:
            try:
                self.stream.stop_stream()
                self.stream.close()
            except:
                pass
            self.stream = None

        if self.audio:
            try:
                self.audio.terminate()
            except:
                pass
            self.audio = None

        # Clear audio queue
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break

    def __del__(self):
        """Cleanup on deletion"""
        self.cleanup()

    def get_device_info(self, device_id: int) -> Optional[Dict]:
        """Get detailed information about a specific audio device"""
        if not PYAUDIO_AVAILABLE:
            return None

        try:
            audio = pyaudio.PyAudio()
            device_info = audio.get_device_info_by_index(device_id)
            audio.terminate()

            return {
                "id": device_id,
                "name": device_info.get("name", f"Device {device_id}"),
                "host_api": device_info.get("hostApiName", "Unknown"),
                "max_input_channels": device_info.get("maxInputChannels", 0),
                "max_output_channels": device_info.get("maxOutputChannels", 0),
                "default_sample_rate": device_info.get("defaultSampleRate", 0),
                "default_low_latency": device_info.get("defaultLowInputLatency", 0),
                "default_high_latency": device_info.get("defaultHighInputLatency", 0),
            }
        except Exception as e:
            logger.error(f"Failed to get device info for {device_id}: {e}")
            return None

    def set_model_manager(self, model_manager):
        """Set ModelManager for integration"""
        self.model_manager = model_manager
        logger.info("ModelManager integrated with AudioProcessor")

    def get_optimal_model_for_device(self, device_id: int) -> Optional[str]:
        """Get optimal model for specific device"""
        if not self.model_manager:
            return None

        device_info = self.get_device_info(device_id)
        if not device_info:
            return None

        # Get device recommendations from ModelManager
        recommendations = self.model_manager.get_model_recommendations()

        # Choose based on device capabilities
        if device_info.get("max_input_channels", 0) >= 2:
            # Multi-channel device, can handle larger models
            for model in reversed(recommendations):
                if model in ["medium", "large"]:
                    return model

        # Default to first recommendation
        return recommendations[0] if recommendations else "base"

    def test_device(self, device_id: int, test_duration: float = 3.0) -> bool:
        """Test if a device is working by recording a short sample"""
        logger.info(f"Testing audio device {device_id} for {test_duration}s...")

        if not self.initialize_device(device_id):
            return False

        try:
            # Start recording
            if not self.start_recording(device_id):
                return False

            # Record for test duration
            time.sleep(test_duration)

            # Get some audio data
            audio_buffer = self.get_audio_buffer(max_chunks=10)

            # Stop recording
            self.stop_recording()

            # Check if we got audio data
            if audio_buffer:
                total_bytes = sum(len(chunk) for chunk in audio_buffer)
                logger.info(f"Device test successful: {total_bytes} bytes recorded")
                return True
            logger.warning("Device test failed: no audio data received")
            return False

        except Exception as e:
            logger.error(f"Device test failed: {e}")
            self.stop_recording()
            return False
