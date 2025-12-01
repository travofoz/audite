"""
Audio buffer management for Audite
Circular buffers and audio data handling utilities
"""

import logging
import threading
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class AudioChunk:
    """Represents a chunk of audio data"""

    data: np.ndarray
    timestamp: float
    duration: float
    sample_rate: int
    channels: int
    device_id: Optional[int] = None


class CircularAudioBuffer:
    """Circular buffer for efficient audio data management"""

    def __init__(
        self,
        max_size_seconds: float = 30.0,
        sample_rate: int = 16000,
        channels: int = 1,
    ):
        """
        Initialize circular buffer

        Args:
            max_size_seconds: Maximum buffer duration in seconds
            sample_rate: Audio sample rate
            channels: Number of audio channels
        """
        self.max_size_seconds = max_size_seconds
        self.sample_rate = sample_rate
        self.channels = channels
        self.max_samples = int(max_size_seconds * sample_rate * channels)

        # Initialize buffer
        self.buffer = np.zeros(self.max_samples, dtype=np.float32)
        self.write_pos = 0
        self.read_pos = 0
        self.current_size = 0

        self.lock = threading.Lock()
        self.logger = logging.getLogger(__name__)

        # Statistics
        self.total_samples_written = 0
        self.total_samples_read = 0
        self.overruns = 0
        self.underruns = 0

    def write(self, audio_data: np.ndarray) -> bool:
        """Write audio data to buffer"""
        if not isinstance(audio_data, np.ndarray):
            return False

        samples_to_write = len(audio_data)

        with self.lock:
            # Check if we have enough space
            available_space = self.max_samples - self.current_size
            if samples_to_write > available_space:
                # Overwrite old data (circular behavior)
                self.overruns += 1
                self.logger.warning(
                    f"Audio buffer overrun, overwriting {samples_to_write - available_space} samples"
                )

            # Write data in circular manner
            for i, sample in enumerate(audio_data):
                self.buffer[self.write_pos] = sample
                self.write_pos = (self.write_pos + 1) % self.max_samples

            # Update size
            self.current_size = min(
                self.current_size + samples_to_write, self.max_samples
            )
            self.total_samples_written += samples_to_write

        return True

    def read(self, num_samples: int) -> Optional[np.ndarray]:
        """Read audio data from buffer"""
        if num_samples <= 0:
            return None

        with self.lock:
            if self.current_size < num_samples:
                self.underruns += 1
                return None

            # Read data in circular manner
            audio_data = np.zeros(num_samples, dtype=np.float32)
            for i in range(num_samples):
                audio_data[i] = self.buffer[self.read_pos]
                self.read_pos = (self.read_pos + 1) % self.max_samples

            # Update size
            self.current_size -= num_samples
            self.total_samples_read += num_samples

        return audio_data

    def peek(self, num_samples: int) -> Optional[np.ndarray]:
        """Peek at audio data without advancing read position"""
        if num_samples <= 0:
            return None

        with self.lock:
            if self.current_size < num_samples:
                return None

            # Read data without advancing position
            audio_data = np.zeros(num_samples, dtype=np.float32)
            temp_read_pos = self.read_pos

            for i in range(num_samples):
                audio_data[i] = self.buffer[temp_read_pos]
                temp_read_pos = (temp_read_pos + 1) % self.max_samples

        return audio_data

    def get_duration_seconds(self) -> float:
        """Get current buffer duration in seconds"""
        with self.lock:
            return self.current_size / (self.sample_rate * self.channels)

    def get_available_samples(self) -> int:
        """Get number of samples available for reading"""
        with self.lock:
            return self.current_size

    def get_available_seconds(self) -> float:
        """Get available duration in seconds"""
        with self.lock:
            return self.current_size / (self.sample_rate * self.channels)

    def clear(self):
        """Clear the buffer"""
        with self.lock:
            self.buffer.fill(0)
            self.write_pos = 0
            self.read_pos = 0
            self.current_size = 0
            self.logger.info("Audio buffer cleared")

    def resize(self, new_max_size_seconds: float):
        """Resize buffer maximum size"""
        new_max_samples = int(new_max_size_seconds * self.sample_rate * self.channels)

        with self.lock:
            if new_max_samples == self.max_samples:
                return

            # Create new buffer
            new_buffer = np.zeros(new_max_samples, dtype=np.float32)

            # Copy existing data (up to new capacity)
            samples_to_copy = min(self.current_size, new_max_samples)
            for i in range(samples_to_copy):
                new_buffer[i] = self.buffer[self.read_pos]
                self.read_pos = (self.read_pos + 1) % self.max_samples

            # Update buffer
            self.buffer = new_buffer
            self.max_samples = new_max_samples
            self.max_size_seconds = new_max_size_seconds
            self.write_pos = samples_to_copy % new_max_samples
            self.read_pos = 0
            self.current_size = samples_to_copy

            self.logger.info(
                f"Audio buffer resized to {new_max_size_seconds:.1f}s ({new_max_samples} samples)"
            )

    def get_statistics(self) -> Dict[str, Any]:
        """Get buffer statistics"""
        with self.lock:
            return {
                "max_size_seconds": self.max_size_seconds,
                "max_samples": self.max_samples,
                "current_size_samples": self.current_size,
                "current_size_seconds": self.get_duration_seconds(),
                "available_samples": self.get_available_samples(),
                "available_seconds": self.get_available_seconds(),
                "write_position": self.write_pos,
                "read_position": self.read_pos,
                "total_samples_written": self.total_samples_written,
                "total_samples_read": self.total_samples_read,
                "overruns": self.overruns,
                "underruns": self.underruns,
                "buffer_utilization": (self.current_size / self.max_samples) * 100
                if self.max_samples > 0
                else 0,
            }


class AudioBufferManager:
    """Manages multiple audio buffers for different purposes"""

    def __init__(self, sample_rate: int = 16000, channels: int = 1):
        self.sample_rate = sample_rate
        self.channels = channels

        # Different buffers for different purposes
        self.buffers = {}
        self.callbacks = {}
        self.lock = threading.Lock()

        self.logger = logging.getLogger(__name__)

    def create_buffer(self, name: str, max_size_seconds: float = 30.0) -> bool:
        """Create a new named buffer"""
        with self.lock:
            if name in self.buffers:
                self.logger.warning(f"Buffer '{name}' already exists")
                return False

            self.buffers[name] = CircularAudioBuffer(
                max_size_seconds=max_size_seconds,
                sample_rate=self.sample_rate,
                channels=self.channels,
            )

            self.logger.info(
                f"Created audio buffer '{name}' with {max_size_seconds:.1f}s capacity"
            )
            return True

    def get_buffer(self, name: str) -> Optional[CircularAudioBuffer]:
        """Get a named buffer"""
        with self.lock:
            return self.buffers.get(name)

    def write_to_buffer(self, name: str, audio_data: np.ndarray) -> bool:
        """Write audio data to a specific buffer"""
        buffer = self.get_buffer(name)
        if buffer:
            return buffer.write(audio_data)
        return False

    def read_from_buffer(self, name: str, num_samples: int) -> Optional[np.ndarray]:
        """Read audio data from a specific buffer"""
        buffer = self.get_buffer(name)
        if buffer:
            return buffer.read(num_samples)
        return None

    def clear_buffer(self, name: str) -> bool:
        """Clear a specific buffer"""
        buffer = self.get_buffer(name)
        if buffer:
            buffer.clear()
            return True
        return False

    def add_callback(self, name: str, callback: Callable[[str, np.ndarray], None]):
        """Add callback for buffer events"""
        with self.lock:
            if name not in self.callbacks:
                self.callbacks[name] = []
            self.callbacks[name].append(callback)

    def remove_callback(self, name: str, callback: Callable[[str, np.ndarray], None]):
        """Remove callback for buffer events"""
        with self.lock:
            if name in self.callbacks:
                try:
                    self.callbacks[name].remove(callback)
                except ValueError:
                    pass

    def notify_callbacks(self, name: str, audio_data: np.ndarray):
        """Notify all callbacks for a buffer"""
        with self.lock:
            if name in self.callbacks:
                for callback in self.callbacks[name]:
                    try:
                        callback(name, audio_data)
                    except Exception as e:
                        self.logger.error(f"Buffer callback error: {e}")

    def get_all_statistics(self) -> Dict[str, Dict[str, Any]]:
        """Get statistics for all buffers"""
        with self.lock:
            return {
                name: buffer.get_statistics() for name, buffer in self.buffers.items()
            }

    def list_buffers(self) -> List[str]:
        """List all buffer names"""
        with self.lock:
            return list(self.buffers.keys())

    def delete_buffer(self, name: str) -> bool:
        """Delete a buffer"""
        with self.lock:
            if name in self.buffers:
                del self.buffers[name]
                if name in self.callbacks:
                    del self.callbacks[name]
                self.logger.info(f"Deleted audio buffer '{name}'")
                return True
            return False


class AudioLevelMeter:
    """Audio level monitoring and visualization"""

    def __init__(self, window_size: int = 1024, sample_rate: int = 16000):
        self.window_size = window_size
        self.sample_rate = sample_rate

        # Level calculation
        self.levels = deque(maxlen=100)  # Store last 100 measurements
        self.peak_level = 0.0
        self.current_level = 0.0

        self.lock = threading.Lock()
        self.logger = logging.getLogger(__name__)

    def process_audio(self, audio_data: np.ndarray) -> float:
        """Process audio and return current level"""
        if not isinstance(audio_data, np.ndarray) or len(audio_data) == 0:
            return 0.0

        # Calculate RMS level
        rms = np.sqrt(np.mean(audio_data**2))

        # Convert to dB
        if rms > 0:
            level_db = float(20 * np.log10(rms))
        else:
            level_db = float(-np.inf)

        # Normalize to 0-1 range (approximately -60dB to 0dB)
        if level_db > 0:
            normalized_level = max(0.0, min(1.0, (level_db + 60) / 60))
        else:
            normalized_level = 0.0

        with self.lock:
            self.current_level = normalized_level
            self.peak_level = max(self.peak_level, normalized_level)
            self.levels.append(normalized_level)

        return normalized_level

    def get_current_level(self) -> float:
        """Get current audio level"""
        with self.lock:
            return self.current_level

    def get_peak_level(self) -> float:
        """Get peak audio level"""
        with self.lock:
            return self.peak_level

    def get_average_level(self, count: int = 10) -> float:
        """Get average level over recent measurements"""
        with self.lock:
            if len(self.levels) == 0:
                return 0.0

            recent_levels = list(self.levels)[-count:]
            return float(np.mean(recent_levels)) if recent_levels else 0.0

    def reset_peak(self):
        """Reset peak level"""
        with self.lock:
            self.peak_level = self.current_level

    def get_level_category(self) -> str:
        """Get level category for UI display"""
        level = self.get_current_level()

        if level > 0.8:
            return "high"
        if level > 0.5:
            return "medium"
        if level > 0.1:
            return "low"
        return "silent"

    def get_statistics(self) -> Dict[str, Any]:
        """Get level meter statistics"""
        with self.lock:
            if not self.levels:
                return {
                    "current_level": 0.0,
                    "peak_level": 0.0,
                    "average_level": 0.0,
                    "level_category": "silent",
                    "measurements_count": 0,
                }

            return {
                "current_level": self.current_level,
                "peak_level": self.peak_level,
                "average_level": self.get_average_level(),
                "level_category": self.get_level_category(),
                "measurements_count": len(self.levels),
                "recent_levels": list(self.levels)[-20:],  # Last 20 measurements
            }
