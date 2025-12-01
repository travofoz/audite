"""
Basic transcription CLI for Audite
Simple command-line interface for audio transcription
"""

import argparse
import logging
import sys
import time
import uuid
import tempfile
from pathlib import Path
from typing import Optional

from audite.config.config_manager import ConfigManager
from audite.core.audio_processor import AudioProcessor
from audite.core.whisperx_transcriber import WhisperXTranscriber

logger = logging.getLogger(__name__)


class AudioDeviceError(Exception):
    """Audio device related errors"""


class TranscriptionError(Exception):
    """Transcription related errors"""


def create_parser() -> argparse.ArgumentParser:
    """Create command line argument parser"""
    parser = argparse.ArgumentParser(
        description="Basic audio transcription using Audite",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  audite-listen                          # Use default device and settings
  audite-listen --device 1               # Use specific audio device
  audite-listen --model small             # Use small model
  audite-listen --duration 30            # Record for 30 seconds
  audite-listen --output transcript.txt   # Save to file
        """,
    )

    # Device options
    parser.add_argument(
        "--device",
        "-d",
        type=int,
        help="Audio device ID (use --list-devices to see available devices)",
    )

    parser.add_argument(
        "--list-devices",
        "-l",
        action="store_true",
        help="List available audio devices and exit",
    )

    # Model options
    parser.add_argument(
        "--model",
        "-m",
        default="base",
        choices=["tiny", "base", "small", "medium", "large-v1", "large-v2", "large-v3"],
        help="WhisperX model size (default: base)",
    )

    parser.add_argument(
        "--language", default="auto", help="Language code (default: auto-detect)"
    )

    # Recording options
    parser.add_argument(
        "--duration",
        type=float,
        help="Recording duration in seconds (default: record until Ctrl+C)",
    )

    parser.add_argument(
        "--output", "-o", help="Output file path (default: print to stdout)"
    )

    # Transcription options
    parser.add_argument(
        "--diarization",
        action="store_true",
        help="Enable speaker diarization (requires HuggingFace token)",
    )

    parser.add_argument("--hf-token", help="HuggingFace token for speaker diarization")

    # Configuration
    parser.add_argument("--config", help="Path to configuration file")

    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Enable verbose logging"
    )

    return parser


def list_audio_devices(processor: AudioProcessor) -> None:
    """List available audio devices"""
    print("Available Audio Devices:")
    print("=" * 50)

    devices = processor.list_audio_devices()
    if not devices:
        print("No audio devices found.")
        return

    for device in devices:
        default_marker = " (DEFAULT)" if device.get("is_default") else ""
        print(f"ID: {device['id']:2d} - {device['name']}{default_marker}")
        print(
            f"    Channels: {device['channels']}, Sample Rate: {device['sample_rate']} Hz"
        )

    print()


def transcribe_audio_file(
    processor: AudioProcessor,
    transcriber: WhisperXTranscriber,
    audio_path: str,
    output_path: Optional[str] = None,
) -> bool:
    """Transcribe an audio file"""
    logger.info("Transcribing audio file: %s", audio_path)

    import uuid

    call_uuid = str(uuid.uuid4())

    # Transcribe the audio
    result = transcriber.transcribe_audio(audio_path, call_uuid)

    if not result or result.get("status") != "success":
        error_msg = result.get("error", "Unknown error") if result else "Unknown error"
        logger.error("Transcription failed: %s", error_msg)
        return False

    # Output the transcription
    text = result.get("full_text", "").strip()
    if not text:
        logger.warning("No transcription text generated")
        return False

    if output_path:
        try:
            with Path(output_path).open("w", encoding="utf-8") as f:
                f.write(text)
            logger.info("Transcription saved to: %s", output_path)
        except Exception as e:
            logger.exception("Failed to save transcription: %s", e)
            return False

    else:
        print("\nTranscription:")
        print("-" * 40)
        print(text)
        print("-" * 40)

    # Print statistics
    duration = result.get("duration", 0)
    word_count = len(text.split())
    speakers = result.get("total_speakers", 1)

    logger.info("Transcription completed: %d words in %.1fs", word_count, duration)
    if result.get("speaker_diarization_enabled"):
        logger.info("Speakers detected: %d", speakers)

    return True


def record_and_transcribe(
    processor: AudioProcessor,
    transcriber: WhisperXTranscriber,
    device_id: Optional[int],
    duration: Optional[float],
    output_path: Optional[str] = None,
) -> bool:
    """Record audio and transcribe it"""
    # Start recording
    logger.info("Starting audio recording...")
    if duration:
        logger.info("Recording for %d seconds...", duration)
    else:
        logger.info("Recording... Press Ctrl+C to stop and transcribe")

    if not processor.start_recording(device_id):
        logger.error("Failed to start recording")
        return False

    try:
        if duration:
            # Record for specified duration
            time.sleep(duration)
            audio_buffer = processor.get_audio_buffer(
                max_chunks=int(duration * processor.sample_rate / 1024)
            )
        else:
            # Record until interrupted
            try:
                while True:
                    time.sleep(0.1)
            except KeyboardInterrupt:
                logger.info("Recording stopped by user")
                audio_buffer = processor.get_audio_buffer(max_chunks=1000)

        # Stop recording
        processor.stop_recording()
        logger.info("Audio recording stopped")

        if not audio_buffer:
            logger.error("No audio data recorded")
            return False

        # Save to temporary file and transcribe

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
            temp_path = temp_file.name

            if not processor.save_audio_buffer(audio_buffer, temp_path, duration):
                logger.error("Failed to save audio buffer")
                return False

            # Transcribe the audio
            return transcribe_audio_file(processor, transcriber, temp_path, output_path)

    except KeyboardInterrupt:
        logger.info("Recording interrupted by user")
        processor.stop_recording()
        return False
    except Exception as e:
        logger.exception("Recording failed: %s", e)
        processor.stop_recording()
        return False


def main() -> int:
    """Main entry point for listen CLI"""
    parser = create_parser()
    args = parser.parse_args()

    # Setup logging
    if args.verbose:
        logging.basicConfig(
            level=logging.DEBUG,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%H:%M:%S",
        )

    # Load configuration
    config_manager = ConfigManager(args.config) if args.config else ConfigManager()

    # Initialize audio processor
    processor = AudioProcessor()

    # List devices if requested
    if args.list_devices:
        list_audio_devices(processor)
        return 0

    # Get device ID
    device_id = args.device
    if device_id is None:
        default_device = processor.get_default_device()
        if default_device:
            device_id = default_device["id"]
            logger.info("Using default device: %s", default_device["name"])
        else:
            logger.error(
                "No default audio device found. Use --list-devices to see available devices."
            )
            return 1

    # Initialize transcriber
    transcriber = WhisperXTranscriber(
        model_name=args.model,
        enable_diarization=args.diarization,
        hf_token=args.hf_token or config_manager.get("huggingface.token"),
    )

    # Check if transcriber is available
    if not transcriber.whisperx_available and not hasattr(
        transcriber, "fallback_model"
    ):
        logger.error("No transcription service available. Install whisperx or whisper")
        return 1

    # Record and transcribe
    success = record_and_transcribe(
        processor=processor,
        transcriber=transcriber,
        device_id=device_id,
        duration=args.duration,
        output_path=args.output,
    )

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
