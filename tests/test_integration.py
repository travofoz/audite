"""
Integration tests for Audite
Test component integration and end-to-end workflows
"""

import pytest
import tempfile
import time
from pathlib import Path
from unittest.mock import Mock, patch

from audite.config.config_manager import ConfigManager
from audite.core.audio_processor import AudioProcessor
from audite.core.vad import VoiceActivityDetector
from audite.core.audio_buffer import CircularAudioBuffer, AudioBufferManager


class TestComponentIntegration:
    """Test integration between components"""

    def test_audio_processor_with_vad(self, sample_audio_data):
        """Test AudioProcessor integration with VAD"""
        processor = AudioProcessor()
        vad = VoiceActivityDetector()

        # Test that VAD can process audio from processor format
        # Convert processor audio format to VAD format
        audio_bytes = (sample_audio_data * 32768).astype(np.int16).tobytes()

        # VAD should process without errors
        result = vad.process_audio(sample_audio_data)
        assert isinstance(result, bool)

        # Get status to verify integration
        status = vad.get_status()
        assert "is_speech_detected" in status
        assert "speech_ratio" in status

        processor.cleanup()

    def test_audio_buffer_manager_integration(self, sample_audio_data):
        """Test AudioBufferManager with multiple buffers"""
        manager = AudioBufferManager(sample_rate=16000)

        # Create multiple buffers
        manager.create_buffer("input", max_size_seconds=5.0)
        manager.create_buffer("output", max_size_seconds=10.0)
        manager.create_buffer("temp", max_size_seconds=2.0)

        # Write to input buffer
        success = manager.write_to_buffer("input", sample_audio_data)
        assert success

        # Read from input buffer
        read_data = manager.read_from_buffer("input", len(sample_audio_data))
        assert read_data is not None
        assert len(read_data) == len(sample_audio_data)

        # Test buffer statistics
        stats = manager.get_all_statistics()
        assert "input" in stats
        assert "output" in stats
        assert "temp" in stats

        # Verify buffer list
        buffers = manager.list_buffers()
        assert "input" in buffers
        assert "output" in buffers
        assert "temp" in buffers

    def test_config_manager_integration(self):
        """Test ConfigManager integration with components"""
        # Create temporary config
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("""
audio:
  sample_rate: 16000
  channels: 1
  chunk_size: 1024

vad:
  aggressiveness: 2
  frame_duration_ms: 30
  min_speech_frames: 3

streaming:
  chunk_duration: 1.5
  overlap_duration: 0.3
""")
            config_path = f.name

        try:
            # Load configuration
            config_manager = ConfigManager(config_path)

            # Test audio config
            audio_config = config_manager.get("audio", {})
            assert audio_config.get("sample_rate") == 16000
            assert audio_config.get("channels") == 1

            # Test VAD config
            vad_config = config_manager.get("vad", {})
            assert vad_config.get("aggressiveness") == 2

            # Test streaming config
            streaming_config = config_manager.get("streaming", {})
            assert streaming_config.get("chunk_duration") == 1.5

        finally:
            # Cleanup
            Path(config_path).unlink(missing_ok=True)

    def test_vad_with_buffer_integration(self, sample_audio_data):
        """Test VAD integration with circular buffer"""
        buffer = CircularAudioBuffer(max_size_seconds=5.0, sample_rate=16000)
        vad = VoiceActivityDetector()

        # Write audio to buffer
        buffer.write(sample_audio_data)

        # Read from buffer and process with VAD
        audio_chunk = buffer.read(len(sample_audio_data))
        assert audio_chunk is not None

        # Process with VAD
        is_speech = vad.process_audio(audio_chunk)
        assert isinstance(is_speech, bool)

        # Check VAD processed the audio
        status = vad.get_status()
        assert status["total_frames_processed"] > 0

        # Check buffer statistics
        stats = buffer.get_statistics()
        assert stats["total_samples_written"] > 0
        assert stats["total_samples_read"] > 0

    def test_error_handling_integration(self):
        """Test error handling across components"""
        processor = AudioProcessor()
        vad = VoiceActivityDetector()

        # Test invalid audio data
        invalid_audio = None
        result = vad.process_audio(invalid_audio)
        assert result is False

        # Test empty audio data
        empty_audio = []
        result = vad.process_audio(empty_audio)
        assert result is False

        # Test processor with invalid device
        result = processor.initialize_device(999999)  # Invalid device ID
        assert result is False

        processor.cleanup()


class TestEndToEndWorkflows:
    """Test complete workflows"""

    def test_audio_processing_workflow(self, sample_audio_data):
        """Test complete audio processing workflow"""
        # Setup components
        processor = AudioProcessor()
        buffer = CircularAudioBuffer(max_size_seconds=10.0, sample_rate=16000)
        vad = VoiceActivityDetector()

        try:
            # Simulate audio workflow
            # 1. Write audio to buffer
            buffer.write(sample_audio_data)

            # 2. Read audio from buffer
            audio_chunk = buffer.read(len(sample_audio_data))
            assert audio_chunk is not None

            # 3. Process with VAD
            is_speech = vad.process_audio(audio_chunk)
            assert isinstance(is_speech, bool)

            # 4. Get statistics
            buffer_stats = buffer.get_statistics()
            vad_stats = vad.get_status()

            # Verify workflow completed
            assert buffer_stats["total_samples_written"] > 0
            assert vad_stats["total_frames_processed"] > 0

        finally:
            processor.cleanup()

    def test_configuration_workflow(self):
        """Test configuration-driven workflow"""
        # Create test configuration
        test_config = {
            "audio": {"sample_rate": 16000, "channels": 1, "chunk_size": 1024},
            "vad": {
                "aggressiveness": 3,
                "frame_duration_ms": 30,
                "min_speech_frames": 3,
                "silence_threshold": 0.1,
            },
            "streaming": {
                "chunk_duration": 1.5,
                "overlap_duration": 0.3,
                "max_latency": 2.0,
            },
        }

        # Create temporary config file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            import yaml

            yaml.dump(test_config, f)
            config_path = f.name

        try:
            # Load configuration
            config_manager = ConfigManager(config_path)

            # Initialize components with config
            audio_config = config_manager.get("audio", {})
            processor = AudioProcessor(
                sample_rate=audio_config.get("sample_rate", 16000),
                channels=audio_config.get("channels", 1),
                chunk_size=audio_config.get("chunk_size", 1024),
            )

            vad_config = config_manager.get("vad", {})
            vad = VoiceActivityDetector(
                aggressiveness=vad_config.get("aggressiveness", 3),
                sample_rate=audio_config.get("sample_rate", 16000),
                frame_duration=vad_config.get("frame_duration_ms", 30),
            )

            # Verify components initialized with config values
            assert processor.sample_rate == 16000
            assert processor.channels == 1
            assert vad.aggressiveness == 3

            processor.cleanup()

        finally:
            Path(config_path).unlink(missing_ok=True)

    def test_performance_monitoring_workflow(self, sample_audio_data):
        """Test performance monitoring across workflow"""
        vad = VoiceActivityDetector()
        buffer = CircularAudioBuffer(max_size_seconds=5.0, sample_rate=16000)

        # Process multiple audio chunks
        for i in range(10):
            # Write to buffer
            buffer.write(sample_audio_data[:1600])  # 0.1 seconds

            # Read from buffer
            audio_chunk = buffer.read(1600)
            if audio_chunk is not None:
                # Process with VAD
                vad.process_audio(audio_chunk)

        # Get performance metrics
        vad_metrics = vad.get_performance_metrics()
        buffer_stats = buffer.get_statistics()

        # Verify metrics are collected
        assert "silence_reduction" in vad_metrics
        assert "speech_detection_rate" in vad_metrics
        assert "processing_efficiency" in vad_metrics

        assert "buffer_utilization" in buffer_stats
        assert "total_samples_written" in buffer_stats
        assert "total_samples_read" in buffer_stats

        # Verify reasonable values
        assert 0 <= vad_metrics["processing_efficiency"] <= 100
        assert 0 <= buffer_stats["buffer_utilization"] <= 100


class TestErrorRecovery:
    """Test error recovery and resilience"""

    def test_buffer_overflow_recovery(self, sample_audio_data):
        """Test recovery from buffer overflow"""
        # Create small buffer
        buffer = CircularAudioBuffer(max_size_seconds=1.0, sample_rate=16000)

        # Write more data than buffer can hold
        large_audio = sample_audio_data
        for _ in range(20):  # This should cause overflow
            buffer.write(large_audio)

        # Buffer should handle overflow gracefully
        stats = buffer.get_statistics()
        assert stats["overruns"] > 0
        assert stats["current_size_samples"] <= stats["max_samples"]

        # Should still be able to read data
        read_data = buffer.read(1600)
        assert read_data is not None

    def test_vad_error_recovery(self):
        """Test VAD error recovery"""
        vad = VoiceActivityDetector()

        # Test with various invalid inputs
        invalid_inputs = [
            None,
            [],
            "invalid",
            [1, 2, 3],  # Wrong type
        ]

        for invalid_input in invalid_inputs:
            # Should not crash
            result = vad.process_audio(invalid_input)
            assert result is False

        # Should still work with valid input
        import numpy as np

        valid_audio = np.random.randn(1600).astype(np.float32)
        result = vad.process_audio(valid_audio)
        assert isinstance(result, bool)

    def test_component_cleanup_recovery(self):
        """Test component cleanup and recovery"""
        processor = AudioProcessor()

        # Test multiple cleanup calls
        processor.cleanup()
        processor.cleanup()  # Should not crash

        # Test cleanup after failed initialization
        success = processor.initialize_device(999999)  # Invalid device
        assert success is False

        # Cleanup should still work
        processor.cleanup()
        assert not processor.is_recording
