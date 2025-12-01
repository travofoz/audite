"""
Test configuration and fixtures for Audite
"""

import pytest
import tempfile
import numpy as np
from pathlib import Path


# Test fixtures
@pytest.fixture
def sample_audio_data():
    """Generate sample audio data for testing"""
    sample_rate = 16000
    duration = 1.0  # 1 second
    frequency = 440  # A4 note

    t = np.linspace(0, duration, int(sample_rate * duration))
    audio_data = 0.3 * np.sin(2 * np.pi * frequency * t)

    return audio_data.astype(np.float32)


@pytest.fixture
def sample_audio_file(sample_audio_data, tmp_path):
    """Create a temporary audio file"""
    import soundfile as sf

    audio_file = tmp_path / "test_audio.wav"
    sf.write(str(audio_file), sample_audio_data, 16000)

    return audio_file


@pytest.fixture
def mock_config():
    """Mock configuration for testing"""
    return {
        "audio": {
            "sample_rate": 16000,
            "channels": 1,
            "chunk_size": 1024,
            "format": "int16",
        },
        "whisper": {
            "model_name": "base",
            "enable_diarization": False,
            "device": "cpu",
            "compute_type": "int8",
        },
        "live": {"chunk_duration": 2.0, "overlap_duration": 0.5},
    }


@pytest.fixture
def temp_dir():
    """Create a temporary directory"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        yield Path(tmp_dir)
