"""
Real-time transcription CLI for Audite
Continuous transcription with live display
"""

import argparse
import logging
import sys
import threading
import time
from pathlib import Path

from audite.config.config_manager import ConfigManager
from audite.core.audio_processor import AudioProcessor
from audite.core.live_transcription import LiveTranscriptionService
from audite.core.whisperx_transcriber import WhisperXTranscriber

logger = logging.getLogger(__name__)


def create_parser() -> argparse.ArgumentParser:
    """Create command line argument parser"""
    parser = argparse.ArgumentParser(
        description="Real-time audio transcription using Audite",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  audite-realtime                     # Use default device and settings
  audite-realtime --device 1          # Use specific audio device
  audite-realtime --model small        # Use small model
  audite-realtime --chunk 5           # 5-second chunks
  audite-realtime --diarization       # Enable speaker diarization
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

    # Real-time options
    parser.add_argument(
        "--chunk-duration",
        type=float,
        default=10.0,
        help="Audio chunk duration in seconds (default: 10.0)",
    )

    parser.add_argument(
        "--overlap-duration",
        type=float,
        default=2.0,
        help="Overlap between chunks in seconds (default: 2.0)",
    )

    # Transcription options
    parser.add_argument(
        "--diarization",
        action="store_true",
        help="Enable speaker diarization (requires HuggingFace token)",
    )

    parser.add_argument("--hf-token", help="HuggingFace token for speaker diarization")

    # Output options
    parser.add_argument(
        "--output", "-o", help="Output file path for saving transcription"
    )

    parser.add_argument(
        "--save-session",
        action="store_true",
        help="Save complete session to file on exit",
    )

    # Display options
    parser.add_argument(
        "--quiet", "-q", action="store_true", help="Reduce output verbosity"
    )

    parser.add_argument(
        "--stats-interval",
        type=int,
        default=30,
        help="Statistics display interval in seconds (default: 30)",
    )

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


def setup_logging(verbose: bool) -> None:
    """Setup logging configuration"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%H:%M:%S",
    )


def display_transcription_result(result: dict, quiet: bool = False) -> None:
    """Display transcription result"""
    if not result or not isinstance(result, dict):
        return

    text = result.get("full_text", "").strip()
    if not text:
        return

    timestamp = result.get("timestamp", time.time())
    time_str = time.strftime("%H:%M:%S", time.localtime(timestamp))

    # Speaker information if available
    speaker_info = ""
    if result.get("speaker_diarization_enabled"):
        speakers = result.get("total_speakers", 1)
        speaker_info = f" [{speakers} speaker{'s' if speakers != 1 else ''}]"

    processing_time = result.get("processing_time", 0)

    if not quiet:
        print(f"\n[{time_str}]{speaker_info} ({processing_time:.1f}s)")
        print("-" * 40)
        print(text)
        print("-" * 40)
    else:
        # Quiet mode - just show the text
        print(f"[{time_str}] {text}")


def display_statistics(stats: dict, quiet: bool = False) -> None:
    """Display transcription statistics"""
    if not stats or not isinstance(stats, dict):
        return

    runtime = stats.get("runtime_seconds", 0)
    chunks = stats.get("chunks_processed", 0)
    avg_time = stats.get("average_transcription_time", 0)
    chunks_per_min = stats.get("chunks_per_minute", 0)
    rtf = stats.get("real_time_factor", 0)

    if not quiet:
        print(f"\n{'=' * 50}")
        print("TRANSCRIPTION STATISTICS")
        print(f"{'=' * 50}")
        print(f"Runtime:           {runtime:.1f} seconds")
        print(f"Chunks processed:  {chunks}")
        print(f"Avg processing:    {avg_time:.2f} seconds per chunk")
        print(f"Chunks per minute: {chunks_per_min:.1f}")
        print(f"Real-time factor:  {rtf:.2f}")

        if rtf < 1.0:
            print("✓ Real-time transcription achieved")
        else:
            print("⚠ Processing slower than real-time")
        print(f"{'=' * 50}\n")
    else:
        print(f"[STATS] Runtime: {runtime:.1f}s, Chunks: {chunks}, RTF: {rtf:.2f}")


def on_transcription_callback(
    result: dict, quiet: bool = False, output_file=None
) -> None:
    """Callback for transcription results"""
    display_transcription_result(result, quiet)

    # Save to file if specified
    if output_file:
        try:
            timestamp = result.get("timestamp", time.time())
            time_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(timestamp))
            text = result.get("full_text", "").strip()

            with open(output_file, "a", encoding="utf-8") as f:
                f.write(f"[{time_str}] {text}\n")
        except Exception as e:
            logger.error(f"Failed to write to output file: {e}")


def on_error_callback(error: str, quiet: bool = False) -> None:
    """Callback for errors"""
    if not quiet:
        print(f"\n❌ Error: {error}")
    else:
        logger.error(f"Transcription error: {error}")


def main() -> int:
    """Main entry point for realtime CLI"""
    parser = create_parser()
    args = parser.parse_args()

    # Setup logging
    setup_logging(args.verbose)

    # Load configuration
    if args.config:
        config_manager = ConfigManager(args.config)
    else:
        config_manager = ConfigManager()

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
            logger.info(f"Using default device: {default_device['name']}")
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
    if not transcriber.whisperx_available:
        logger.error("WhisperX not available. Install with: pip install whisperx")
        return 1

    # Initialize live transcription service
    live_service = LiveTranscriptionService(
        audio_processor=processor,
        transcriber=transcriber,
        chunk_duration=args.chunk_duration,
        overlap_duration=args.overlap_duration,
    )

    # Setup callbacks
    output_file = None
    if args.output:
        output_file = args.output
        # Create/clear output file
        with open(output_file, "w", encoding="utf-8") as f:
            f.write("# Real-time Transcription Session\n")
            f.write(f"# Started: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"# Model: {args.model}\n")
            f.write(f"# Device: {device_id}\n\n")

    live_service.set_callbacks(
        on_transcription=lambda result: on_transcription_callback(
            result, args.quiet, output_file
        ),
        on_error=lambda error: on_error_callback(error, args.quiet),
    )

    # Statistics display thread
    stats_thread = None
    stop_stats = threading.Event()

    def display_stats_periodically():
        """Display statistics periodically"""
        while not stop_stats.wait(args.stats_interval):
            stats = live_service.get_statistics()
            display_statistics(stats, args.quiet)

    try:
        print("🎤 Starting real-time transcription...")
        print(f"   Model: {args.model}")
        print(f"   Device: {device_id}")
        print(f"   Chunk duration: {args.chunk_duration}s")
        print(f"   Overlap: {args.overlap_duration}s")
        if args.diarization:
            print("   Speaker diarization: enabled")
        print("   Press Ctrl+C to stop\n")

        # Start transcription
        if not live_service.start_live_transcription(device_id):
            logger.error("Failed to start live transcription")
            return 1

        # Start statistics display
        if not args.quiet:
            stats_thread = threading.Thread(
                target=display_stats_periodically, daemon=True
            )
            stats_thread.start()

        # Main loop - keep running until interrupted
        try:
            while True:
                time.sleep(0.1)
        except KeyboardInterrupt:
            print("\n\n⏹️  Stopping transcription...")
            # break out of try block to finally clause

    except Exception as e:
        logger.error(f"Real-time transcription failed: {e}")
        return 1

    finally:
        # Stop statistics thread
        if stats_thread:
            stop_stats.set()
            stats_thread.join(timeout=2.0)

        # Stop live transcription
        live_service.stop_live_transcription()

        # Display final statistics
        final_stats = live_service.get_statistics()
        display_statistics(final_stats, args.quiet)

        # Save session if requested
        if args.save_session:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            session_file = f"realtime_session_{timestamp}.txt"
            if live_service.save_session(session_file):
                print(f"📄 Session saved to: {session_file}")
            else:
                print("❌ Failed to save session")

        # Close output file
        if output_file:
            with open(output_file, "a", encoding="utf-8") as f:
                f.write(f"\n# Session ended: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                final_stats_str = (
                    f"# Final stats: {final_stats.get('chunks_processed', 0)} chunks, "
                )
                final_stats_str += (
                    f"{final_stats.get('runtime_seconds', 0):.1f}s runtime\n"
                )
                f.write(final_stats_str)

    print("👋 Transcription stopped. Goodbye!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
