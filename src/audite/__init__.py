"""
Audite - Advanced Audio Transcription System

A comprehensive real-time audio transcription system powered by WhisperX,
featuring web interface, live transcription, and speaker diarization.
"""

__version__ = "1.0.0"
__author__ = "Audite Team"
__email__ = "contact@audite.ai"

from .core.audio_processor import AudioProcessor
from .core.whisperx_transcriber import WhisperXTranscriber
from .core.live_transcription import LiveTranscriptionService
from .config.config_manager import ConfigManager

__all__ = [
    "AudioProcessor",
    "WhisperXTranscriber",
    "LiveTranscriptionService",
    "ConfigManager",
]
