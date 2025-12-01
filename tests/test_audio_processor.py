"""
Test audio processing functionality
"""

import pytest
from unittest.mock import Mock, patch

from audite.core.audio_processor import AudioProcessor


class TestAudioProcessor:
    """Test AudioProcessor functionality"""

    def test_init_default(self):
        """Test AudioProcessor initialization with defaults"""
        processor = AudioProcessor()

        assert processor.sample_rate == 16000
        assert processor.channels == 1
        assert processor.chunk_size == 1024
        assert not processor.is_recording
        assert processor.audio_queue.empty()

    def test_init_custom(self):
        """Test AudioProcessor initialization with custom parameters"""
        processor = AudioProcessor(sample_rate=48000, channels=2, chunk_size=2048)

        assert processor.sample_rate == 48000
        assert processor.channels == 2
        assert processor.chunk_size == 2048

    def test_get_audio_chunk_timeout(self):
        """Test getting audio chunk with timeout"""
        processor = AudioProcessor()

        # Should return None when queue is empty
        chunk = processor.get_audio_chunk(timeout=0.1)
        assert chunk is None

    def test_get_audio_buffer_empty(self):
        """Test getting audio buffer when empty"""
        processor = AudioProcessor()

        buffer = processor.get_audio_buffer(max_chunks=5)
        assert buffer == []

    def test_cleanup(self):
        """Test cleanup method"""
        processor = AudioProcessor()

        # Simulate some state
        processor.is_recording = True
        processor.audio_queue.put(b"test data")

        # Cleanup
        processor.cleanup()

        assert not processor.is_recording
        assert processor.audio_queue.empty()


class TestAudioProcessorIntegration:
    """Test AudioProcessor integration scenarios"""

    def test_error_handling(self):
        """Test error handling in audio operations"""
        processor = AudioProcessor()

        # Test invalid device ID
        with patch("audite.core.audio_processor.pyaudio.PyAudio") as mock_pyaudio:
            mock_instance = Mock()
            mock_pyaudio.return_value = mock_instance
            mock_instance.open.side_effect = Exception("Device not found")

            # Should handle error gracefully
            result = processor.start_recording(device_id=999)
            assert result is False
