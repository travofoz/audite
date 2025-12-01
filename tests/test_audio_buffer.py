"""
Test audio buffer functionality
"""

import pytest
import numpy as np
from unittest.mock import Mock

from audite.core.audio_buffer import (
    CircularAudioBuffer,
    AudioBufferManager,
    AudioLevelMeter,
)


class TestCircularAudioBuffer:
    """Test CircularAudioBuffer functionality"""

    def test_init_default(self):
        """Test buffer initialization with defaults"""
        buffer = CircularAudioBuffer()

        assert buffer.max_size_seconds == 30.0
        assert buffer.sample_rate == 16000
        assert buffer.channels == 1
        assert buffer.max_samples == 480000  # 30 * 16000
        assert buffer.current_size == 0
        assert buffer.write_pos == 0
        assert buffer.read_pos == 0

    def test_init_custom(self):
        """Test buffer initialization with custom parameters"""
        buffer = CircularAudioBuffer(
            max_size_seconds=60.0, sample_rate=48000, channels=2
        )

        assert buffer.max_size_seconds == 60.0
        assert buffer.sample_rate == 48000
        assert buffer.channels == 2
        assert buffer.max_samples == 5760000  # 60 * 48000 * 2

    def test_write_single_chunk(self):
        """Test writing single audio chunk"""
        buffer = CircularAudioBuffer(max_size_seconds=1.0, sample_rate=16000)

        audio_data = np.random.randn(1600).astype(np.float32)  # 0.1 seconds
        result = buffer.write(audio_data)

        assert result is True
        assert buffer.current_size == 1600

    def test_write_multiple_chunks(self):
        """Test writing multiple audio chunks"""
        buffer = CircularAudioBuffer(max_size_seconds=2.0, sample_rate=16000)

        # Write first chunk
        audio_data1 = np.random.randn(1600).astype(np.float32)
        buffer.write(audio_data1)

        # Write second chunk
        audio_data2 = np.random.randn(1600).astype(np.float32)
        buffer.write(audio_data2)

        assert buffer.current_size == 3200

    def test_write_overflow(self):
        """Test buffer overflow behavior"""
        buffer = CircularAudioBuffer(max_size_seconds=1.0, sample_rate=16000)

        # Fill buffer to capacity
        large_audio = np.random.randn(16000).astype(np.float32)  # 1 second
        buffer.write(large_audio)

        # Write more data (should overwrite)
        extra_audio = np.random.randn(1600).astype(np.float32)
        buffer.write(extra_audio)

        # Buffer should be at capacity
        assert buffer.current_size == buffer.max_samples
        assert buffer.overruns >= 1

    def test_read_empty(self):
        """Test reading from empty buffer"""
        buffer = CircularAudioBuffer()

        result = buffer.read(1600)
        assert result is None

    def test_read_single_chunk(self):
        """Test reading single audio chunk"""
        buffer = CircularAudioBuffer(max_size_seconds=2.0, sample_rate=16000)

        # Write some data
        audio_data = np.random.randn(3200).astype(np.float32)
        buffer.write(audio_data)

        # Read data
        result = buffer.read(1600)

        assert result is not None
        assert len(result) == 1600
        assert buffer.current_size == 1600

    def test_read_underrun(self):
        """Test buffer underrun behavior"""
        buffer = CircularAudioBuffer(max_size_seconds=1.0, sample_rate=16000)

        # Write small amount
        audio_data = np.random.randn(800).astype(np.float32)
        buffer.write(audio_data)

        # Try to read more than available
        result = buffer.read(1600)
        assert result is None
        assert buffer.underruns >= 1

    def test_peek_empty(self):
        """Test peeking from empty buffer"""
        buffer = CircularAudioBuffer()

        result = buffer.peek(1600)
        assert result is None

    def test_peek_with_data(self):
        """Test peeking with data"""
        buffer = CircularAudioBuffer(max_size_seconds=2.0, sample_rate=16000)

        # Write some data
        audio_data = np.random.randn(3200).astype(np.float32)
        buffer.write(audio_data)

        # Peek data (should not advance read position)
        result = buffer.peek(1600)
        peek_again = buffer.peek(1600)

        assert result is not None
        assert len(result) == 1600
        assert (
            result is not None
            and peek_again is not None
            and np.array_equal(result, peek_again)
        )  # Should be same data
        assert buffer.current_size == 3200  # Unchanged

    def test_get_duration_seconds(self):
        """Test duration calculation"""
        buffer = CircularAudioBuffer(sample_rate=16000)

        # Write 0.5 seconds of audio
        audio_data = np.random.randn(8000).astype(np.float32)
        buffer.write(audio_data)

        duration = buffer.get_duration_seconds()
        assert duration == 0.5

    def test_clear(self):
        """Test buffer clearing"""
        buffer = CircularAudioBuffer()

        # Add some data
        audio_data = np.random.randn(1600).astype(np.float32)
        buffer.write(audio_data)

        assert buffer.current_size > 0

        # Clear buffer
        buffer.clear()

        assert buffer.current_size == 0
        assert buffer.write_pos == 0
        assert buffer.read_pos == 0

    def test_resize_larger(self):
        """Test resizing buffer to larger size"""
        buffer = CircularAudioBuffer(max_size_seconds=1.0, sample_rate=16000)

        # Write some data
        audio_data = np.random.randn(1600).astype(np.float32)
        buffer.write(audio_data)

        # Resize to larger
        buffer.resize(2.0)

        assert buffer.max_size_seconds == 2.0
        assert buffer.max_samples == 32000
        assert buffer.current_size == 1600  # Data preserved

    def test_resize_smaller(self):
        """Test resizing buffer to smaller size"""
        buffer = CircularAudioBuffer(max_size_seconds=2.0, sample_rate=16000)

        # Write some data
        audio_data = np.random.randn(3200).astype(np.float32)
        buffer.write(audio_data)

        # Resize to smaller
        buffer.resize(1.0)

        assert buffer.max_size_seconds == 1.0
        assert buffer.max_samples == 16000
        # Current size should be limited by new max
        assert buffer.current_size <= 16000

    def test_get_statistics(self):
        """Test statistics retrieval"""
        buffer = CircularAudioBuffer(max_size_seconds=2.0, sample_rate=16000)

        # Write some data
        audio_data = np.random.randn(1600).astype(np.float32)
        buffer.write(audio_data)

        stats = buffer.get_statistics()

        assert "max_size_seconds" in stats
        assert "max_samples" in stats
        assert "current_size_samples" in stats
        assert "current_size_seconds" in stats
        assert "available_samples" in stats
        assert "available_seconds" in stats
        assert "write_position" in stats
        assert "read_position" in stats
        assert "total_samples_written" in stats
        assert "total_samples_read" in stats
        assert "overruns" in stats
        assert "underruns" in stats
        assert "buffer_utilization" in stats


class TestAudioBufferManager:
    """Test AudioBufferManager functionality"""

    def test_init_default(self):
        """Test manager initialization"""
        manager = AudioBufferManager()

        assert manager.sample_rate == 16000
        assert manager.channels == 1
        assert len(manager.list_buffers()) == 0

    def test_create_buffer(self):
        """Test buffer creation"""
        manager = AudioBufferManager()

        # Create buffer
        result = manager.create_buffer("test", max_size_seconds=10.0)
        assert result is True

        # Check buffer exists
        buffer = manager.get_buffer("test")
        assert buffer is not None
        assert buffer.max_size_seconds == 10.0

        # Check buffer list
        buffers = manager.list_buffers()
        assert "test" in buffers

    def test_create_duplicate_buffer(self):
        """Test creating duplicate buffer"""
        manager = AudioBufferManager()

        # Create first buffer
        result1 = manager.create_buffer("test")
        assert result1 is True

        # Create duplicate buffer
        result2 = manager.create_buffer("test")
        assert result2 is False

    def test_write_to_buffer(self):
        """Test writing to named buffer"""
        manager = AudioBufferManager()
        manager.create_buffer("test")

        audio_data = np.random.randn(1600).astype(np.float32)
        result = manager.write_to_buffer("test", audio_data)

        assert result is True

        buffer = manager.get_buffer("test")
        assert buffer is not None
        assert buffer.current_size == 1600

    def test_read_from_buffer(self):
        """Test reading from named buffer"""
        manager = AudioBufferManager()
        manager.create_buffer("test")

        # Write some data first
        audio_data = np.random.randn(1600).astype(np.float32)
        manager.write_to_buffer("test", audio_data)

        # Read data
        result = manager.read_from_buffer("test", 800)

        assert result is not None
        assert len(result) == 800

    def test_clear_buffer(self):
        """Test clearing named buffer"""
        manager = AudioBufferManager()
        manager.create_buffer("test")

        # Write some data
        audio_data = np.random.randn(1600).astype(np.float32)
        manager.write_to_buffer("test", audio_data)

        # Clear buffer
        result = manager.clear_buffer("test")
        assert result is True

        buffer = manager.get_buffer("test")
        assert buffer is not None
        assert buffer.current_size == 0

    def test_delete_buffer(self):
        """Test deleting buffer"""
        manager = AudioBufferManager()
        manager.create_buffer("test")

        # Delete buffer
        result = manager.delete_buffer("test")
        assert result is True

        # Check buffer is gone
        buffer = manager.get_buffer("test")
        assert buffer is None

        buffers = manager.list_buffers()
        assert "test" not in buffers

    def test_get_all_statistics(self):
        """Test getting all buffer statistics"""
        manager = AudioBufferManager()

        # Create multiple buffers
        manager.create_buffer("buffer1", max_size_seconds=5.0)
        manager.create_buffer("buffer2", max_size_seconds=10.0)

        # Write some data
        audio_data = np.random.randn(800).astype(np.float32)
        manager.write_to_buffer("buffer1", audio_data)
        manager.write_to_buffer("buffer2", audio_data)

        # Get all statistics
        all_stats = manager.get_all_statistics()

        assert "buffer1" in all_stats
        assert "buffer2" in all_stats
        assert all_stats["buffer1"]["max_size_seconds"] == 5.0
        assert all_stats["buffer2"]["max_size_seconds"] == 10.0


class TestAudioLevelMeter:
    """Test AudioLevelMeter functionality"""

    def test_init_default(self):
        """Test level meter initialization"""
        meter = AudioLevelMeter()

        assert meter.window_size == 1024
        assert meter.sample_rate == 16000
        assert meter.peak_level == 0.0
        assert meter.current_level == 0.0
        assert len(meter.levels) == 0

    def test_init_custom(self):
        """Test level meter with custom parameters"""
        meter = AudioLevelMeter(window_size=2048, sample_rate=48000)

        assert meter.window_size == 2048
        assert meter.sample_rate == 48000

    def test_process_audio_sine_wave(self):
        """Test processing sine wave audio"""
        meter = AudioLevelMeter()

        # Generate sine wave
        sample_rate = 16000
        duration = 1.0
        frequency = 440  # A4 note

        t = np.linspace(0, duration, int(sample_rate * duration))
        audio_data = 0.5 * np.sin(2 * np.pi * frequency * t)

        level = meter.process_audio(audio_data)

        assert 0.0 <= level <= 1.0
        assert meter.current_level == level
        assert len(meter.levels) > 0

    def test_process_audio_silence(self):
        """Test processing silence"""
        meter = AudioLevelMeter()

        # Generate silence
        silence = np.zeros(1600).astype(np.float32)
        level = meter.process_audio(silence)

        assert level == 0.0
        assert meter.current_level == 0.0

    def test_process_audio_loud(self):
        """Test processing loud audio"""
        meter = AudioLevelMeter()

        # Generate loud audio (close to max)
        loud_audio = np.full(1600, 0.9).astype(np.float32)
        level = meter.process_audio(loud_audio)

        assert level > 0.8  # Should be high
        assert meter.current_level == level

    def test_get_current_level(self):
        """Test getting current level"""
        meter = AudioLevelMeter()

        # Process some audio
        audio_data = np.random.randn(1600).astype(np.float32) * 0.5
        meter.process_audio(audio_data)

        level = meter.get_current_level()
        assert 0.0 <= level <= 1.0

    def test_get_peak_level(self):
        """Test getting peak level"""
        meter = AudioLevelMeter()

        # Process audio with different levels
        quiet_audio = np.random.randn(1600).astype(np.float32) * 0.1
        loud_audio = np.random.randn(1600).astype(np.float32) * 0.8

        meter.process_audio(quiet_audio)
        peak1 = meter.get_peak_level()

        meter.process_audio(loud_audio)
        peak2 = meter.get_peak_level()

        assert peak2 >= peak1  # Peak should increase

    def test_reset_peak(self):
        """Test resetting peak level"""
        meter = AudioLevelMeter()

        # Process some loud audio
        loud_audio = np.random.randn(1600).astype(np.float32) * 0.8
        meter.process_audio(loud_audio)

        peak_before = meter.get_peak_level()

        # Reset peak
        meter.reset_peak()
        peak_after = meter.get_peak_level()

        assert peak_after == meter.current_level
        assert peak_after < peak_before

    def test_get_average_level(self):
        """Test getting average level"""
        meter = AudioLevelMeter()

        # Process multiple audio chunks
        for i in range(5):
            audio_data = np.random.randn(1600).astype(np.float32) * (0.1 + i * 0.1)
            meter.process_audio(audio_data)

        avg_level = meter.get_average_level(count=3)

        assert 0.0 <= avg_level <= 1.0

    def test_get_level_category(self):
        """Test level category determination"""
        meter = AudioLevelMeter()

        # Test different levels
        test_cases = [
            (np.zeros(1600).astype(np.float32), "silent"),
            (np.random.randn(1600).astype(np.float32) * 0.05, "low"),
            (np.random.randn(1600).astype(np.float32) * 0.3, "medium"),
            (np.random.randn(1600).astype(np.float32) * 0.9, "high"),
        ]

        for audio_data, expected_category in test_cases:
            meter.process_audio(audio_data)
            category = meter.get_level_category()
            assert category == expected_category

    def test_get_statistics(self):
        """Test statistics retrieval"""
        meter = AudioLevelMeter()

        # Process some audio
        for i in range(10):
            audio_data = np.random.randn(1600).astype(np.float32) * 0.5
            meter.process_audio(audio_data)

        stats = meter.get_statistics()

        assert "current_level" in stats
        assert "peak_level" in stats
        assert "average_level" in stats
        assert "level_category" in stats
        assert "measurements_count" in stats
        assert "recent_levels" in stats

        assert stats["measurements_count"] == 10
        assert len(stats["recent_levels"]) == 10
