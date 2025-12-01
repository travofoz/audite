"""
Test Voice Activity Detection functionality
"""

import pytest
import numpy as np
from unittest.mock import Mock, patch

from audite.core.vad import VoiceActivityDetector, SimpleVAD


class TestVoiceActivityDetector:
    """Test VoiceActivityDetector functionality"""

    def test_init_default(self):
        """Test VAD initialization with defaults"""
        vad = VoiceActivityDetector()

        assert vad.aggressiveness == 3
        assert vad.sample_rate == 16000
        assert vad.frame_duration == 30
        assert vad.speech_threshold == 3
        assert vad.silence_threshold == 5

    def test_init_custom(self):
        """Test VAD initialization with custom parameters"""
        vad = VoiceActivityDetector(
            aggressiveness=2, sample_rate=48000, frame_duration=20
        )

        assert vad.aggressiveness == 2
        assert vad.sample_rate == 48000
        assert vad.frame_duration == 20

    def test_get_speech_ratio_empty(self):
        """Test speech ratio with empty buffer"""
        vad = VoiceActivityDetector()

        ratio = vad.get_speech_ratio()
        assert ratio == 0.0

    def test_has_continuous_speech_empty(self):
        """Test continuous speech detection with empty buffer"""
        vad = VoiceActivityDetector()

        result = vad.has_continuous_speech()
        assert result is False

    def test_update_aggressiveness_invalid(self):
        """Test updating with invalid aggressiveness"""
        vad = VoiceActivityDetector()

        # Should not update with invalid value
        vad.update_aggressiveness(5)  # Invalid (0-3 range)
        assert vad.aggressiveness == 3  # Should remain unchanged

    def test_update_aggressiveness_valid(self):
        """Test updating with valid aggressiveness"""
        vad = VoiceActivityDetector()

        vad.update_aggressiveness(1)
        assert vad.aggressiveness == 1

    def test_reset_statistics(self):
        """Test statistics reset"""
        vad = VoiceActivityDetector()

        # Simulate some activity
        vad.total_frames = 100
        vad.speech_frames = 30

        vad.reset_statistics()

        assert vad.total_frames == 0
        assert vad.speech_frames == 0
        assert vad.current_speech_duration == 0.0

    def test_get_status(self):
        """Test status information"""
        vad = VoiceActivityDetector()

        status = vad.get_status()

        assert "aggressiveness" in status
        assert "sample_rate" in status
        assert "frame_duration" in status
        assert "vad_available" in status
        assert "speech_ratio" in status
        assert "total_frames_processed" in status
        assert "speech_frames_detected" in status

    def test_get_performance_metrics(self):
        """Test performance metrics"""
        vad = VoiceActivityDetector()

        metrics = vad.get_performance_metrics()

        assert "silence_reduction" in metrics
        assert "speech_detection_rate" in metrics
        assert "processing_efficiency" in metrics


class TestSimpleVAD:
    """Test SimpleVAD fallback functionality"""

    def test_init_default(self):
        """Test SimpleVAD initialization"""
        vad = SimpleVAD()

        assert vad.threshold == 0.01
        assert vad.sample_rate == 16000
        assert vad.frame_size == 480  # 16000 * 0.03

    def test_init_custom(self):
        """Test SimpleVAD with custom parameters"""
        vad = SimpleVAD(threshold=0.05, sample_rate=48000)

        assert vad.threshold == 0.05
        assert vad.sample_rate == 48000
        assert vad.frame_size == 1440  # 48000 * 0.03

    def test_process_audio_empty_array(self):
        """Test audio processing with empty array"""
        vad = SimpleVAD()

        empty_audio = np.array([])
        result = vad.process_audio(empty_audio)
        assert result is False


class TestVADIntegration:
    """Test VAD integration scenarios"""

    def test_performance_metrics_calculation(self):
        """Test performance metrics calculation"""
        vad = VoiceActivityDetector()

        # Simulate some activity
        vad.total_frames = 1000
        vad.speech_frames = 300

        metrics = vad.get_performance_metrics()

        assert metrics["speech_detection_rate"] == 30.0  # 300/1000 * 100
        assert metrics["silence_reduction"] == 70.0  # 700/1000 * 100
