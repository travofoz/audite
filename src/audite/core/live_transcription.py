"""
Live transcription service for Audite
Handles real-time audio recording and transcription
"""

import logging
import threading
import time
import uuid
import tempfile
import os
from typing import Optional, Dict, List, Callable
from queue import Queue, Empty
from pathlib import Path

from .audio_processor import AudioProcessor
from .whisperx_transcriber import WhisperXTranscriber

logger = logging.getLogger(__name__)


class LiveTranscriptionService:
    """Manages real-time audio recording and transcription"""

    def __init__(
        self,
        audio_processor: AudioProcessor,
        transcriber: WhisperXTranscriber,
        chunk_duration: float = 10.0,  # seconds
        overlap_duration: float = 2.0,  # seconds
    ):
        """
        Initialize live transcription service

        Args:
            audio_processor: Audio processor for recording
            transcriber: WhisperX transcriber
            chunk_duration: Duration of each audio chunk for transcription
            overlap_duration: Overlap between chunks to avoid missing speech
        """
        self.audio_processor = audio_processor
        self.transcriber = transcriber
        self.chunk_duration = chunk_duration
        self.overlap_duration = overlap_duration

        # Threading
        self.is_running = False
        self.recording_thread = None
        self.transcription_thread = None

        # Audio buffers
        self.audio_buffer = []
        self.transcription_queue = Queue()
        self.results_queue = Queue()

        # Callbacks
        self.on_transcription = None
        self.on_error = None

        # Statistics
        self.total_chunks_processed = 0
        self.total_transcription_time = 0.0
        self.start_time = None

    def set_callbacks(
        self,
        on_transcription: Optional[Callable] = None,
        on_error: Optional[Callable] = None,
    ):
        """Set callback functions for transcription results and errors"""
        self.on_transcription = on_transcription
        self.on_error = on_error

    def start_live_transcription(self, device_id: Optional[int] = None) -> bool:
        """Start live transcription"""
        if self.is_running:
            logger.warning("Live transcription already running")
            return False

        logger.info("Starting live transcription service...")

        # Clear queues and buffers
        self.audio_buffer.clear()
        while not self.transcription_queue.empty():
            try:
                self.transcription_queue.get_nowait()
            except Empty:
                break
        while not self.results_queue.empty():
            try:
                self.results_queue.get_nowait()
            except Empty:
                break

        # Reset statistics
        self.total_chunks_processed = 0
        self.total_transcription_time = 0.0
        self.start_time = time.time()

        # Start audio recording
        if not self.audio_processor.start_recording(device_id):
            logger.error("Failed to start audio recording")
            return False

        self.is_running = True

        # Start threads
        self.recording_thread = threading.Thread(target=self._recording_loop)
        self.recording_thread.daemon = True
        self.recording_thread.start()

        self.transcription_thread = threading.Thread(target=self._transcription_loop)
        self.transcription_thread.daemon = True
        self.transcription_thread.start()

        logger.info("Live transcription started successfully")
        return True

    def stop_live_transcription(self) -> None:
        """Stop live transcription"""
        if not self.is_running:
            return

        logger.info("Stopping live transcription...")
        self.is_running = False

        # Stop audio recording
        self.audio_processor.stop_recording()

        # Wait for threads to finish
        if self.recording_thread:
            self.recording_thread.join(timeout=2.0)
        if self.transcription_thread:
            self.transcription_thread.join(timeout=5.0)

        logger.info("Live transcription stopped")

    def _recording_loop(self) -> None:
        """Recording loop that collects audio chunks"""
        logger.info("Recording loop started")

        chunk_size = int(self.chunk_duration * self.audio_processor.sample_rate / 1024)
        overlap_size = int(
            self.overlap_duration * self.audio_processor.sample_rate / 1024
        )

        while self.is_running:
            try:
                # Collect audio chunks
                audio_chunks = []
                for _ in range(chunk_size):
                    chunk = self.audio_processor.get_audio_chunk(timeout=0.1)
                    if chunk:
                        audio_chunks.append(chunk)
                    elif not self.is_running:
                        break

                if audio_chunks and self.is_running:
                    # Add to transcription queue
                    self.transcription_queue.put(
                        {
                            "audio_chunks": audio_chunks,
                            "timestamp": time.time(),
                            "chunk_id": self.total_chunks_processed,
                        }
                    )

                    # Keep overlap for next chunk
                    if overlap_size > 0:
                        self.audio_buffer = audio_chunks[-overlap_size:]
                    else:
                        self.audio_buffer = []

            except Exception as e:
                logger.error(f"Recording loop error: {e}")
                if self.on_error:
                    self.on_error(f"Recording error: {e}")
                break

        logger.info("Recording loop ended")

    def _transcription_loop(self) -> None:
        """Transcription loop that processes audio chunks"""
        logger.info("Transcription loop started")

        while self.is_running:
            try:
                # Get audio chunk from queue
                try:
                    audio_data = self.transcription_queue.get(timeout=1.0)
                except Empty:
                    continue

                # Transcribe the audio
                start_time = time.time()
                result = self._transcribe_audio_chunk(audio_data)
                transcription_time = time.time() - start_time

                self.total_chunks_processed += 1
                self.total_transcription_time += transcription_time

                # Add result to results queue
                if result:
                    result["processing_time"] = transcription_time
                    result["chunk_id"] = audio_data["chunk_id"]
                    result["timestamp"] = audio_data["timestamp"]
                    self.results_queue.put(result)

                    # Call callback if set
                    if self.on_transcription:
                        self.on_transcription(result)

            except Exception as e:
                logger.error(f"Transcription loop error: {e}")
                if self.on_error:
                    self.on_error(f"Transcription error: {e}")

        logger.info("Transcription loop ended")

    def _transcribe_audio_chunk(self, audio_data: Dict) -> Optional[Dict]:
        """Transcribe a single audio chunk"""
        try:
            # Create temporary file for audio chunk
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_path = temp_file.name

            # Save audio chunk to file
            audio_chunks = audio_data["audio_chunks"]
            if not self.audio_processor.save_audio_buffer(
                audio_chunks, temp_path, self.chunk_duration
            ):
                logger.error("Failed to save audio chunk")
                return None

            # Transcribe the audio
            call_uuid = str(uuid.uuid4())
            transcription_result = self.transcriber.transcribe_audio(
                temp_path, call_uuid
            )

            # Clean up temporary file
            try:
                os.unlink(temp_path)
            except:
                pass

            if transcription_result and transcription_result.get("status") == "success":
                return transcription_result
            else:
                logger.warning(f"Transcription failed: {transcription_result}")
                return None

        except Exception as e:
            logger.error(f"Audio chunk transcription failed: {e}")
            return None

    def get_latest_result(self, timeout: float = 0.1) -> Optional[Dict]:
        """Get the latest transcription result"""
        try:
            return self.results_queue.get(timeout=timeout)
        except Empty:
            return None

    def get_all_results(self) -> List[Dict]:
        """Get all available transcription results"""
        results = []
        while not self.results_queue.empty():
            try:
                results.append(self.results_queue.get_nowait())
            except Empty:
                break
        return results

    def get_statistics(self) -> Dict:
        """Get transcription statistics"""
        if not self.start_time:
            return {}

        runtime = time.time() - self.start_time
        avg_transcription_time = self.total_transcription_time / max(
            self.total_chunks_processed, 1
        )

        return {
            "is_running": self.is_running,
            "runtime_seconds": runtime,
            "chunks_processed": self.total_chunks_processed,
            "total_transcription_time": self.total_transcription_time,
            "average_transcription_time": avg_transcription_time,
            "chunks_per_minute": (self.total_chunks_processed / runtime) * 60
            if runtime > 0
            else 0,
            "real_time_factor": avg_transcription_time / self.chunk_duration
            if self.chunk_duration > 0
            else 0,
        }

    def get_combined_transcript(self) -> str:
        """Get combined transcript from all results"""
        results = self.get_all_results()
        transcript_parts = []

        for result in results:
            if result.get("full_text"):
                transcript_parts.append(result["full_text"])

        return " ".join(transcript_parts).strip()

    def save_session(self, output_path: str) -> bool:
        """Save the entire session transcription to a file"""
        try:
            results = self.get_all_results()

            with open(output_path, "w", encoding="utf-8") as f:
                f.write("# Live Transcription Session\n")
                f.write(f"# Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"# Total chunks: {len(results)}\n\n")

                for i, result in enumerate(results):
                    f.write(f"## Chunk {i + 1}\n")
                    f.write(
                        f"Time: {time.strftime('%H:%M:%S', time.localtime(result.get('timestamp', 0)))}\n"
                    )
                    f.write(
                        f"Processing time: {result.get('processing_time', 0):.2f}s\n"
                    )
                    f.write(f"Text: {result.get('full_text', '')}\n\n")

            logger.info(f"Session saved to: {output_path}")
            return True

        except Exception as e:
            logger.error(f"Failed to save session: {e}")
            return False

    def __del__(self):
        """Cleanup on deletion"""
        self.stop_live_transcription()
