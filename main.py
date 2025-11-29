"""
Main application entry point for Audite
"""

import logging
import sys
import time
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from audite.core.audio_processor import AudioProcessor
from audite.core.whisperx_transcriber import WhisperXTranscriber
from audite.core.live_transcription import LiveTranscriptionService
from audite.config.config_manager import ConfigManager

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def main():
    """Main application entry point"""
    print("🎙️  Audite - Live Audio Transcription")
    print("=" * 50)

    # Load configuration
    config_manager = ConfigManager()
    config = config_manager.get_config()

    # Initialize components
    logger.info("Initializing audio processor...")
    audio_processor = AudioProcessor(
        sample_rate=config["audio"]["sample_rate"],
        channels=config["audio"]["channels"],
        chunk_size=config["audio"]["chunk_size"],
    )

    # List available devices
    devices = audio_processor.list_audio_devices()
    if not devices:
        logger.error("No audio devices found!")
        return 1

    print("\n📻 Available Audio Devices:")
    for device in devices:
        marker = "🔹" if device.get("is_default") else "  "
        print(f"{marker} [{device['id']}] {device['name']}")
        print(
            f"     Channels: {device['channels']}, Sample Rate: {device['sample_rate']}"
        )

    # Select device
    device_id = None
    if len(devices) > 1:
        try:
            device_input = input(
                f"\nSelect device ID (default: {devices[0]['id']}): "
            ).strip()
            device_id = int(device_input) if device_input else devices[0]["id"]
        except ValueError:
            device_id = devices[0]["id"]
    else:
        device_id = devices[0]["id"]

    # Test selected device
    print(f"\n🧪 Testing audio device {device_id}...")
    if not audio_processor.test_device(device_id):
        logger.error("Device test failed!")
        return 1

    # Initialize transcriber
    logger.info("Initializing WhisperX transcriber...")
    transcriber = WhisperXTranscriber(
        model_name=config["whisper"]["model_name"],
        enable_diarization=config["whisper"]["enable_diarization"],
        hf_token=config["huggingface"]["token"],
    )

    # Initialize live transcription service
    logger.info("Initializing live transcription service...")
    live_service = LiveTranscriptionService(
        audio_processor=audio_processor,
        transcriber=transcriber,
        chunk_duration=config["live"]["chunk_duration"],
        overlap_duration=config["live"]["overlap_duration"],
    )

    # Set up callbacks
    def on_transcription(result):
        timestamp = time.strftime("%H:%M:%S")
        text = result.get("full_text", "").strip()
        if text:
            print(f"[{timestamp}] {text}")

    def on_error(error):
        print(f"❌ Error: {error}")

    live_service.set_callbacks(on_transcription=on_transcription, on_error=on_error)

    # Start live transcription
    print(f"\n🎙️  Starting live transcription...")
    print("Press Ctrl+C to stop")
    print("-" * 50)

    if not live_service.start_live_transcription(device_id):
        logger.error("Failed to start live transcription!")
        return 1

    try:
        # Keep running until interrupted
        while live_service.is_running:
            time.sleep(1)

            # Print statistics every 30 seconds
            stats = live_service.get_statistics()
            if (
                stats.get("chunks_processed", 0) > 0
                and stats.get("chunks_processed", 0) % 3 == 0
            ):
                print(
                    f"\n📊 Stats: {stats['chunks_processed']} chunks, "
                    f"{stats['average_transcription_time']:.2f}s avg, "
                    f"{stats['chunks_per_minute']:.1f} chunks/min\n"
                )

    except KeyboardInterrupt:
        print("\n\n⏹️  Stopping transcription...")

    finally:
        # Stop transcription
        live_service.stop_live_transcription()

        # Print final statistics
        stats = live_service.get_statistics()
        print("\n📊 Final Statistics:")
        print(f"  Runtime: {stats['runtime_seconds']:.1f}s")
        print(f"  Chunks processed: {stats['chunks_processed']}")
        print(
            f"  Average transcription time: {stats['average_transcription_time']:.2f}s"
        )
        print(f"  Real-time factor: {stats['real_time_factor']:.2f}")

        # Save session
        if stats["chunks_processed"] > 0:
            session_file = f"transcription_{int(time.time())}.txt"
            if live_service.save_session(session_file):
                print(f"  Session saved: {session_file}")

        print("\n✅ Audite transcription complete!")

    return 0


if __name__ == "__main__":
    sys.exit(main())
