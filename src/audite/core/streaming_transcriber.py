"""
Streaming transcription for Audite
Real-time streaming with overlap handling and performance optimization
"""

import logging
import queue
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

# Handle dependencies gracefully
try:
    import torch

    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    torch = None
    logger.warning("PyTorch not available. Install with: pip install torch")

try:
    import whisper

    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    whisper = None
    logger.warning("Whisper not available. Install with: pip install openai-whisper")

try:
    import numpy as np

    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    np = None
    logger.warning("NumPy not available. Install with: pip install numpy")


@dataclass
class TranscriptionResult:
    """Result of a transcription operation"""

    text: str
    confidence: float
    timestamp: float
    language: Optional[str] = None
    processing_time: float = 0.0
    chunk_id: int = 0


class StreamingTranscriber:
    """Streaming transcription with overlap handling"""

    def __init__(self, model_manager, config: Dict[str, Any]):
        """
        Initialize streaming transcriber

        Args:
            model_manager: Model manager instance
            config: Configuration dictionary
        """
        self.model_manager = model_manager
        self.config = config

        # Check dependencies
        self.available = self._check_dependencies()

        # Streaming parameters
        self.chunk_duration = config.get("chunk_duration", 1.5)
        self.overlap_duration = config.get("overlap_duration", 0.3)
        self.sample_rate = config.get("sample_rate", 16000)

        # Audio processing
        self.audio_buffer = []
        self.buffer_lock = threading.Lock()

        # Transcription queue
        self.transcription_queue = queue.Queue()
        self.result_callbacks = []

        # State
        self.is_transcribing = False
        self.transcription_thread = None

        # Performance tracking
        self.latency_history = []
        self.last_transcription_time = 0

        self.logger = logging.getLogger(__name__)

    def _check_dependencies(self) -> bool:
        """Check if all required dependencies are available"""
        if not TORCH_AVAILABLE:
            self.logger.error("PyTorch is required for streaming transcription")
            return False
        if not WHISPER_AVAILABLE:
            self.logger.error("Whisper is required for streaming transcription")
            return False
        if not NUMPY_AVAILABLE:
            self.logger.error("NumPy is required for streaming transcription")
            return False
        return True

    def start_transcription(self, model_name: str = "base") -> bool:
        """Start streaming transcription"""
        if not self.available:
            self.logger.error(
                "Streaming transcription not available - missing dependencies"
            )
            return False

        try:
            # Load model
            if not self.model_manager.load_model(model_name):
                return False

            self.is_transcribing = True

            # Start transcription thread
            self.transcription_thread = threading.Thread(
                target=self._transcription_loop, daemon=True
            )
            self.transcription_thread.start()

            self.logger.info(f"Started streaming transcription with model {model_name}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to start transcription: {e}")
            return False

    def stop_transcription(self):
        """Stop streaming transcription"""
        self.is_transcribing = False

        if self.transcription_thread:
            self.transcription_thread.join(timeout=2.0)

        self.logger.info("Streaming transcription stopped")

    def add_audio_data(self, audio_data):
        """Add audio data to buffer"""
        if not NUMPY_AVAILABLE:
            self.logger.error("NumPy not available for audio processing")
            return

        if not isinstance(audio_data, np.ndarray):
            return

        with self.buffer_lock:
            self.audio_buffer.extend(audio_data.tolist())

            # Keep buffer size manageable
            max_buffer_size = self.sample_rate * 10  # 10 seconds
            if len(self.audio_buffer) > max_buffer_size:
                self.audio_buffer = self.audio_buffer[-max_buffer_size:]

    def _transcription_loop(self):
        """Main transcription loop"""
        while self.is_transcribing:
            try:
                # Get audio chunk for transcription
                chunk = self._get_transcription_chunk()

                if chunk is not None:
                    # Transcribe chunk
                    result = self._transcribe_chunk(chunk)

                    if result and result.text.strip():
                        self._handle_transcription_result(result)

                time.sleep(0.1)  # Brief pause to prevent busy waiting

            except Exception as e:
                self.logger.error(f"Transcription loop error: {e}")
                time.sleep(0.5)

    def _get_transcription_chunk(self):
        """Get audio chunk for transcription"""
        if not NUMPY_AVAILABLE:
            return None

        chunk_size = int(self.sample_rate * self.chunk_duration)

        with self.buffer_lock:
            if len(self.audio_buffer) >= chunk_size:
                chunk_data = self.audio_buffer[:chunk_size]

                # Convert back to numpy array
                chunk = np.array(chunk_data, dtype=np.float32)

                # Keep overlap for next chunk
                overlap_size = int(self.sample_rate * self.overlap_duration)
                if len(self.audio_buffer) > chunk_size:
                    self.audio_buffer = self.audio_buffer[chunk_size - overlap_size :]
                else:
                    self.audio_buffer = []

                return chunk

        return None

    def _transcribe_chunk(self, audio_chunk):
        """Transcribe audio chunk"""
        if not self.available or not NUMPY_AVAILABLE:
            return None

        start_time = time.time()

        try:
            # Get current model
            model = self.model_manager.current_model
            if model is None:
                return None

            # Transcribe using Whisper
            result = model.transcribe(audio_chunk, language=None)

            processing_time = time.time() - start_time

            # Create result
            transcription_result = TranscriptionResult(
                text=result.get("text", "").strip(),
                confidence=result.get("avg_logprob", 0.0),
                timestamp=time.time(),
                language=result.get("language"),
                processing_time=processing_time,
            )

            # Update performance tracking
            self.latency_history.append(processing_time)
            if len(self.latency_history) > 100:
                self.latency_history.pop(0)

            return transcription_result

        except Exception as e:
            self.logger.error(f"Transcription error: {e}")
            return None

    def _handle_transcription_result(self, result: TranscriptionResult):
        """Handle transcription result"""
        # Add to queue
        self.transcription_queue.put(result)

        # Notify callbacks
        for callback in self.result_callbacks:
            try:
                callback(result)
            except Exception as e:
                self.logger.error(f"Transcription callback error: {e}")

        self.last_transcription_time = result.timestamp

    def get_results(self) -> List[TranscriptionResult]:
        """Get all pending transcription results"""
        results = []
        while not self.transcription_queue.empty():
            try:
                results.append(self.transcription_queue.get_nowait())
            except queue.Empty:
                break
        return results

    def add_result_callback(self, callback: Callable[[TranscriptionResult], None]):
        """Add transcription result callback"""
        self.result_callbacks.append(callback)

    def get_performance_stats(self) -> Dict[str, float]:
        """Get performance statistics"""
        if not self.latency_history or not NUMPY_AVAILABLE:
            return {
                "avg_latency": 0.0,
                "min_latency": 0.0,
                "max_latency": 0.0,
                "p95_latency": 0.0,
            }

        return {
            "avg_latency": float(np.mean(self.latency_history)),
            "min_latency": float(np.min(self.latency_history)),
            "max_latency": float(np.max(self.latency_history)),
            "p95_latency": float(np.percentile(self.latency_history, 95)),
        }

    def get_status(self) -> Dict[str, Any]:
        """Get transcription status"""
        return {
            "is_transcribing": self.is_transcribing,
            "model_name": self.model_manager.get_current_model(),
            "buffer_size": len(self.audio_buffer),
            "queue_size": self.transcription_queue.qsize(),
            "last_transcription": self.last_transcription_time,
            "performance": self.get_performance_stats(),
            "dependencies_available": self.available,
        }

    def clear_buffer(self):
        """Clear audio buffer"""
        with self.buffer_lock:
            self.audio_buffer = []
            self.logger.info("Audio buffer cleared")

    def get_buffer_duration(self) -> float:
        """Get current buffer duration in seconds"""
        with self.buffer_lock:
            return len(self.audio_buffer) / self.sample_rate

    def update_config(self, new_config: Dict[str, Any]):
        """Update streaming configuration"""
        self.chunk_duration = new_config.get("chunk_duration", self.chunk_duration)
        self.overlap_duration = new_config.get(
            "overlap_duration", self.overlap_duration
        )
        self.sample_rate = new_config.get("sample_rate", self.sample_rate)

        self.logger.info(
            f"Updated config: chunk_duration={self.chunk_duration}, "
            f"overlap_duration={self.overlap_duration}, sample_rate={self.sample_rate}"
        )

    def load_config_from_manager(self, config_manager):
        """Load configuration from ConfigManager"""
        if not config_manager:
            return

        # Load streaming configuration
        streaming_config = config_manager.get("live", {})

        self.update_config(streaming_config)
        self.logger.info("Loaded configuration from ConfigManager")

    def get_current_config(self) -> Dict[str, Any]:
        """Get current configuration"""
        return {
            "chunk_duration": self.chunk_duration,
            "overlap_duration": self.overlap_duration,
            "sample_rate": self.sample_rate,
            "dependencies_available": self.available,
        }


class BatchTranscriber:
    """Batch transcription for improved GPU utilization"""

    def __init__(self, model_manager, batch_size: int = 4):
        """
        Initialize batch transcriber

        Args:
            model_manager: Model manager instance
            batch_size: Number of audio chunks to process together
        """
        self.model_manager = model_manager
        self.batch_size = batch_size

        # Batch processing
        self.batch_queue = queue.Queue(maxsize=batch_size * 2)
        self.result_queue = queue.Queue()

        # Threading
        self.is_processing = False
        self.processing_thread = None

        self.logger = logging.getLogger(__name__)

    def start_batch_processing(self):
        """Start batch transcription processing"""
        if self.is_processing:
            return

        self.is_processing = True
        self.processing_thread = threading.Thread(
            target=self._batch_processing_loop, daemon=True
        )
        self.processing_thread.start()

        self.logger.info(f"Started batch processing with batch size {self.batch_size}")

    def stop_batch_processing(self):
        """Stop batch transcription processing"""
        self.is_processing = False

        if self.processing_thread:
            self.processing_thread.join(timeout=2.0)

        self.logger.info("Batch processing stopped")

    def add_audio_chunk(self, audio_chunk, chunk_id: int = 0):
        """Add audio chunk to batch queue"""
        try:
            self.batch_queue.put(
                {"audio": audio_chunk, "chunk_id": chunk_id, "timestamp": time.time()},
                timeout=1.0,
            )
        except queue.Full:
            self.logger.warning("Batch queue full, dropping audio chunk")

    def _batch_processing_loop(self):
        """Main batch processing loop"""
        batch = []

        while self.is_processing:
            try:
                # Collect batch
                while len(batch) < self.batch_size:
                    try:
                        item = self.batch_queue.get(timeout=0.1)
                        batch.append(item)
                    except queue.Empty:
                        break

                if not batch:
                    time.sleep(0.1)
                    continue

                # Process batch
                self._process_batch(batch)
                batch = []

            except Exception as e:
                self.logger.error(f"Batch processing error: {e}")
                time.sleep(0.5)

    def _process_batch(self, batch: List[Dict[str, Any]]):
        """Process a batch of audio chunks"""
        if not batch:
            return

        start_time = time.time()

        try:
            # Get current model
            model = self.model_manager.current_model
            if model is None:
                return

            # Process batch (simplified - in real implementation would use batch processing)
            results = []
            for i, item in enumerate(batch):
                audio_chunk = item["audio"]

                # Transcribe individual chunk
                result = model.transcribe(audio_chunk, language=None)

                transcription_result = TranscriptionResult(
                    text=result.get("text", "").strip(),
                    confidence=result.get("avg_logprob", 0.0),
                    timestamp=item["timestamp"],
                    language=result.get("language"),
                    processing_time=0.0,  # Would be calculated per item
                )
                results.append(transcription_result)

            # Add results to output queue
            for result in results:
                self.result_queue.put(result)

            processing_time = time.time() - start_time
            self.logger.debug(
                f"Processed batch of {len(batch)} chunks in {processing_time:.2f}s"
            )

        except Exception as e:
            self.logger.error(f"Batch processing failed: {e}")

    def get_results(self) -> List[TranscriptionResult]:
        """Get all available results"""
        results = []
        while not self.result_queue.empty():
            try:
                results.append(self.result_queue.get_nowait())
            except queue.Empty:
                break
        return results

    def get_status(self) -> Dict[str, Any]:
        """Get batch processing status"""
        return {
            "is_processing": self.is_processing,
            "batch_size": self.batch_size,
            "batch_queue_size": self.batch_queue.qsize(),
            "result_queue_size": self.result_queue.qsize(),
            "model_name": self.model_manager.get_current_model(),
        }
