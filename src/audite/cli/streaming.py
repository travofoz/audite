"""
Streaming transcription CLI for Audite
File-based streaming transcription with progress tracking
"""

import argparse
import logging
import os
import sys
import time
from pathlib import Path
from typing import List, Optional

from audite.config.config_manager import ConfigManager
from audite.core.audio_processor import AudioProcessor
from audite.core.whisperx_transcriber import WhisperXTranscriber

logger = logging.getLogger(__name__)


def create_parser() -> argparse.ArgumentParser:
    """Create command line argument parser"""
    parser = argparse.ArgumentParser(
        description="Streaming audio transcription using Audite",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  audite-streaming audio.wav              # Transcribe audio file
  audite-streaming audio.wav --chunks 5   # Process in 5-second chunks
  audite-streaming --batch *.wav          # Process multiple files
  audite-streaming --watch ./audio/       # Watch directory for new files
        """,
    )

    # Input options
    parser.add_argument("input", nargs="*", help="Input audio file(s) or directory")

    parser.add_argument("--watch", "-w", help="Watch directory for new audio files")

    # Processing options
    parser.add_argument(
        "--chunk-duration",
        type=float,
        default=30.0,
        help="Audio chunk duration in seconds (default: 30.0)",
    )

    parser.add_argument(
        "--overlap",
        type=float,
        default=2.0,
        help="Overlap between chunks in seconds (default: 2.0)",
    )

    parser.add_argument(
        "--chunks", type=int, help="Maximum number of chunks to process"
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

    # Transcription options
    parser.add_argument(
        "--diarization",
        action="store_true",
        help="Enable speaker diarization (requires HuggingFace token)",
    )

    parser.add_argument("--hf-token", help="HuggingFace token for speaker diarization")

    # Output options
    parser.add_argument("--output", "-o", help="Output directory or file pattern")

    parser.add_argument(
        "--format",
        choices=["txt", "json", "srt", "vtt", "csv"],
        default="txt",
        help="Output format (default: txt)",
    )

    parser.add_argument(
        "--separate-files", action="store_true", help="Save each chunk to separate file"
    )

    parser.add_argument(
        "--combine", action="store_true", help="Combine all chunks into single output"
    )

    # Processing options
    parser.add_argument(
        "--batch", action="store_true", help="Process multiple files in batch"
    )

    parser.add_argument(
        "--parallel",
        type=int,
        default=1,
        help="Number of parallel processes (default: 1)",
    )

    parser.add_argument(
        "--resume", action="store_true", help="Resume interrupted processing"
    )

    # Display options
    parser.add_argument(
        "--quiet", "-q", action="store_true", help="Reduce output verbosity"
    )

    parser.add_argument(
        "--progress", action="store_true", default=True, help="Show progress bar"
    )

    parser.add_argument(
        "--no-progress", dest="progress", action="store_false", help="Hide progress bar"
    )

    # Configuration
    parser.add_argument("--config", help="Path to configuration file")

    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Enable verbose logging"
    )

    return parser


def setup_logging(verbose: bool) -> None:
    """Setup logging configuration"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%H:%M:%S",
    )


def find_audio_files(paths: List[str]) -> List[Path]:
    """Find audio files in given paths"""
    audio_extensions = {".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aac"}
    audio_files = []

    for path_str in paths:
        path = Path(path_str)

        if path.is_file():
            if path.suffix.lower() in audio_extensions:
                audio_files.append(path)
            else:
                logger.warning(f"Skipping non-audio file: {path}")

        elif path.is_dir():
            # Find all audio files in directory
            for ext in audio_extensions:
                audio_files.extend(path.glob(f"*{ext}"))
                audio_files.extend(path.glob(f"*{ext.upper()}"))

        else:
            logger.warning(f"Path not found: {path}")

    return sorted(audio_files)


def format_duration(seconds: float) -> str:
    """Format duration as human-readable string"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)

    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def display_progress(
    current: int, total: int, duration: float, start_time: float
) -> None:
    """Display progress bar"""
    if total <= 0:
        return

    percent = (current / total) * 100
    elapsed = time.time() - start_time

    # Estimate remaining time
    if current > 0:
        eta = (elapsed / current) * (total - current)
        eta_str = format_duration(eta)
    else:
        eta_str = "--:--"

    # Progress bar
    bar_width = 40
    filled = int((percent / 100) * bar_width)
    bar = "█" * filled + "░" * (bar_width - filled)

    print(
        f"\r[{bar}] {percent:5.1f}% | {current}/{total} chunks | "
        f"Duration: {format_duration(duration)} | ETA: {eta_str}",
        end="",
        flush=True,
    )


def transcribe_file_streaming(
    processor: AudioProcessor,
    transcriber: WhisperXTranscriber,
    file_path: Path,
    chunk_duration: float,
    overlap: float,
    max_chunks: Optional[int] = None,
    output_dir: Optional[Path] = None,
    output_format: str = "txt",
    separate_files: bool = False,
    show_progress: bool = True,
) -> bool:
    """Transcribe a single file in streaming chunks"""
    import tempfile
    import uuid

    logger.info(f"Processing file: {file_path}")

    try:
        # Load audio file info
        import soundfile as sf

        audio_data, sample_rate = sf.read(str(file_path))

        if sample_rate != 16000:
            logger.warning(f"Resampling from {sample_rate}Hz to 16000Hz")
            # Resampling logic would go here for now just warn
            return False

        total_duration = len(audio_data) / sample_rate
        chunk_samples = int(chunk_duration * sample_rate)
        overlap_samples = int(overlap * sample_rate)

        # Calculate number of chunks
        if max_chunks:
            num_chunks = min(
                max_chunks,
                int(
                    (len(audio_data) - overlap_samples)
                    / (chunk_samples - overlap_samples)
                ),
            )
        else:
            num_chunks = int(
                (len(audio_data) - overlap_samples) / (chunk_samples - overlap_samples)
            )

        if num_chunks <= 0:
            logger.error("File too short for chunked processing")
            return False

        logger.info(
            f"Total duration: {format_duration(total_duration)}, Chunks: {num_chunks}"
        )

        # Setup output
        if output_dir:
            output_dir.mkdir(parents=True, exist_ok=True)

        all_transcriptions = []
        start_time = time.time()

        # Process chunks
        for chunk_idx in range(num_chunks):
            # Calculate chunk boundaries
            start_sample = chunk_idx * (chunk_samples - overlap_samples)
            end_sample = min(start_sample + chunk_samples, len(audio_data))

            if start_sample >= len(audio_data):
                break

            # Extract chunk
            chunk_audio = audio_data[start_sample:end_sample]

            # Save chunk to temporary file
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_path = temp_file.name

            try:
                sf.write(temp_path, chunk_audio, sample_rate)

                # Transcribe chunk
                chunk_uuid = str(uuid.uuid4())
                result = transcriber.transcribe_audio(temp_path, chunk_uuid)

                if result and result.get("status") == "success":
                    chunk_text = result.get("full_text", "").strip()
                    if chunk_text:
                        chunk_start = start_sample / sample_rate
                        chunk_end = end_sample / sample_rate

                        transcription_data = {
                            "chunk_id": chunk_idx + 1,
                            "start_time": chunk_start,
                            "end_time": chunk_end,
                            "duration": chunk_end - chunk_start,
                            "text": chunk_text,
                            "speakers": result.get("total_speakers", 1),
                            "processing_time": result.get("processing_time", 0),
                        }

                        all_transcriptions.append(transcription_data)

                        # Save chunk to separate file if requested
                        if separate_files and output_dir:
                            chunk_file = (
                                output_dir
                                / f"{file_path.stem}_chunk_{chunk_idx + 1:03d}.{output_format}"
                            )
                            save_transcription_chunk(
                                chunk_file, transcription_data, output_format
                            )

                        # Display progress
                        if show_progress:
                            display_progress(
                                chunk_idx + 1,
                                num_chunks,
                                chunk_end - chunk_start,
                                start_time,
                            )
                    else:
                        logger.warning(f"Empty transcription for chunk {chunk_idx + 1}")
                else:
                    logger.error(f"Failed to transcribe chunk {chunk_idx + 1}")

            finally:
                # Clean up temporary file
                try:
                    os.unlink(temp_path)
                except:
                    pass

        # Final progress update
        if show_progress:
            print()  # New line after progress bar

        # Save combined output
        if output_dir and not separate_files:
            output_file = output_dir / f"{file_path.stem}_transcribed.{output_format}"
            save_combined_transcription(
                output_file, all_transcriptions, output_format, file_path.name
            )

        logger.info(f"Completed {len(all_transcriptions)} chunks for {file_path.name}")
        return True

    except Exception as e:
        logger.error(f"Failed to process {file_path}: {e}")
        return False


def save_transcription_chunk(file_path: Path, data: dict, format_type: str) -> None:
    """Save a single transcription chunk"""
    try:
        if format_type == "txt":
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(
                    f"Chunk {data['chunk_id']} ({format_duration(data['start_time'])} - {format_duration(data['end_time'])})\n"
                )
                f.write(f"{data['text']}\n")

        elif format_type == "json":
            import json

            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)

        elif format_type == "srt":
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(f"{data['chunk_id']}\n")
                f.write(
                    f"{format_srt_time(data['start_time'])} --> {format_srt_time(data['end_time'])}\n"
                )
                f.write(f"{data['text']}\n\n")

        elif format_type == "vtt":
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(
                    f"{format_vtt_time(data['start_time'])} --> {format_vtt_time(data['end_time'])}\n"
                )
                f.write(f"{data['text']}\n\n")

    except Exception as e:
        logger.error(f"Failed to save chunk {file_path}: {e}")


def save_combined_transcription(
    file_path: Path, transcriptions: List[dict], format_type: str, source_file: str
) -> None:
    """Save combined transcription from all chunks"""
    try:
        if format_type == "txt":
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(f"Transcription of: {source_file}\n")
                f.write(f"Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Total chunks: {len(transcriptions)}\n\n")

                for data in transcriptions:
                    f.write(
                        f"[{format_duration(data['start_time'])} - {format_duration(data['end_time'])}] "
                    )
                    f.write(f"(Chunk {data['chunk_id']})\n")
                    f.write(f"{data['text']}\n\n")

        elif format_type == "json":
            import json

            combined_data = {
                "source_file": source_file,
                "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
                "total_chunks": len(transcriptions),
                "transcriptions": transcriptions,
            }
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(combined_data, f, indent=2)

        elif format_type == "srt":
            with open(file_path, "w", encoding="utf-8") as f:
                for i, data in enumerate(transcriptions, 1):
                    f.write(f"{i}\n")
                    f.write(
                        f"{format_srt_time(data['start_time'])} --> {format_srt_time(data['end_time'])}\n"
                    )
                    f.write(f"{data['text']}\n\n")

        elif format_type == "vtt":
            with open(file_path, "w", encoding="utf-8") as f:
                f.write("WEBVTT\n\n")
                for data in transcriptions:
                    f.write(
                        f"{format_vtt_time(data['start_time'])} --> {format_vtt_time(data['end_time'])}\n"
                    )
                    f.write(f"{data['text']}\n\n")

        logger.info(f"Combined transcription saved to: {file_path}")

    except Exception as e:
        logger.error(f"Failed to save combined transcription: {e}")


def format_srt_time(seconds: float) -> str:
    """Format time for SRT format"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def format_vtt_time(seconds: float) -> str:
    """Format time for WebVTT format"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def main() -> int:
    """Main entry point for streaming CLI"""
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

    # Setup output directory
    output_dir = None
    if args.output:
        output_path = Path(args.output)
        if output_path.is_dir() or args.output.endswith("/"):
            output_dir = output_path
        else:
            # Single file output - use parent directory
            output_dir = output_path.parent

    # Process files
    if args.watch:
        logger.info(f"Directory watching not yet implemented: {args.watch}")
        return 1

    # Find input files
    input_files = []
    if args.input:
        input_files = find_audio_files(args.input)
    elif not args.watch:
        logger.error("No input files specified. Use --help for usage.")
        return 1

    if not input_files:
        logger.error("No valid audio files found.")
        return 1

    logger.info(f"Found {len(input_files)} audio files to process")

    # Process each file
    success_count = 0
    total_files = len(input_files)

    for i, file_path in enumerate(input_files, 1):
        if not args.quiet:
            print(f"\n{'=' * 60}")
            print(f"Processing file {i}/{total_files}: {file_path.name}")
            print(f"{'=' * 60}")

        success = transcribe_file_streaming(
            processor=processor,
            transcriber=transcriber,
            file_path=file_path,
            chunk_duration=args.chunk_duration,
            overlap=args.overlap,
            max_chunks=args.chunks,
            output_dir=output_dir,
            output_format=args.format,
            separate_files=args.separate_files,
            show_progress=args.progress and not args.quiet,
        )

        if success:
            success_count += 1
        else:
            logger.error(f"Failed to process: {file_path}")

    # Summary
    if not args.quiet:
        print(f"\n{'=' * 60}")
        print("PROCESSING SUMMARY")
        print(f"{'=' * 60}")
        print(f"Total files: {total_files}")
        print(f"Successful: {success_count}")
        print(f"Failed: {total_files - success_count}")
        print(f"Success rate: {(success_count / total_files) * 100:.1f}%")
        print(f"{'=' * 60}")

    return 0 if success_count == total_files else 1


if __name__ == "__main__":
    sys.exit(main())
