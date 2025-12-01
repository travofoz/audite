"""
Audite - Advanced Audio Transcription System

A comprehensive real-time audio transcription system powered by WhisperX,
featuring web interface, live transcription, and speaker diarization.
"""

__version__ = "1.0.0"
__author__ = "Audite Team"
__email__ = "contact@audite.ai"

from .config.config_manager import ConfigManager
from .core.audio_processor import AudioProcessor
from .core.live_transcription import LiveTranscriptionService
from .core.whisperx_transcriber import WhisperXTranscriber

__all__ = [
    "AudioProcessor",
    "ConfigManager",
    "LiveTranscriptionService",
    "WhisperXTranscriber",
]
