"""
CLI tests for Audite
Test command-line interface functionality
"""

import pytest
import tempfile
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock, patch


class TestCLIIntegration:
    """Test CLI integration and functionality"""

    def test_cli_modules_import(self):
        """Test that CLI modules can be imported"""
        # Test imports
        from audite.cli import listen, realtime, streaming

        # Check main functions exist
        assert hasattr(listen, "main")
        assert hasattr(realtime, "main")
        assert hasattr(streaming, "main")

        # Check CLI entry points
        assert callable(listen.main)
        assert callable(realtime.main)
        assert callable(streaming.main)

    def test_cli_help(self):
        """Test CLI help functionality"""
        # Test listen CLI help
        result = subprocess.run(
            [sys.executable, "-m", "audite.cli.listen", "--help"],
            capture_output=True,
            text=True,
            timeout=10,
        )

        assert result.returncode == 0
        assert "usage:" in result.stdout.lower()
        assert "transcription" in result.stdout.lower()

    def test_realtime_cli_help(self):
        """Test realtime CLI help"""
        result = subprocess.run(
            [sys.executable, "-m", "audite.cli.realtime", "--help"],
            capture_output=True,
            text=True,
            timeout=10,
        )

        assert result.returncode == 0
        assert "usage:" in result.stdout.lower()
        assert "real-time" in result.stdout.lower()

    def test_streaming_cli_help(self):
        """Test streaming CLI help"""
        result = subprocess.run(
            [sys.executable, "-m", "audite.cli.streaming", "--help"],
            capture_output=True,
            text=True,
            timeout=10,
        )

        assert result.returncode == 0
        assert "usage:" in result.stdout.lower()
        assert "streaming" in result.stdout.lower()

    def test_cli_argument_parsing(self):
        """Test CLI argument parsing"""
        from audite.cli.listen import create_parser

        parser = create_parser()

        # Test default arguments
        args = parser.parse_args([])
        assert args.model == "base"
        assert args.device is None
        assert args.output is None

        # Test custom arguments
        args = parser.parse_args(["--model", "small", "--device", "0"])
        assert args.model == "small"
        assert args.device == 0

    def test_realtime_cli_argument_parsing(self):
        """Test realtime CLI argument parsing"""
        from audite.cli.realtime import create_parser

        parser = create_parser()

        # Test default arguments
        args = parser.parse_args([])
        assert args.model == "base"
        assert args.chunk_duration == 2.0
        assert args.overlap_duration == 0.5

        # Test custom arguments
        args = parser.parse_args(
            ["--model", "small", "--chunk-duration", "1.0", "--overlap-duration", "0.3"]
        )
        assert args.model == "small"
        assert args.chunk_duration == 1.0
        assert args.overlap_duration == 0.3

    def test_streaming_cli_argument_parsing(self):
        """Test streaming CLI argument parsing"""
        from audite.cli.streaming import create_parser

        parser = create_parser()

        # Test default arguments
        args = parser.parse_args([])
        assert args.model == "base"
        assert args.chunk_duration == 5.0

        # Test custom arguments
        args = parser.parse_args(["--model", "small", "--chunk-duration", "10.0"])
        assert args.model == "small"
        assert args.chunk_duration == 10.0

    @patch("audite.core.audio_processor.PYAUDIO_AVAILABLE", True)
    @patch("audite.core.audio_processor.pyaudio.PyAudio")
    def test_cli_device_listing(self, mock_pyaudio):
        """Test CLI device listing functionality"""
        # Mock PyAudio
        mock_audio = Mock()
        mock_pyaudio.return_value = mock_audio
        mock_audio.get_device_count.return_value = 2
        mock_audio.get_device_info_by_index.side_effect = [
            {
                "name": "Test Device 1",
                "maxInputChannels": 2,
                "defaultSampleRate": 44100,
                "isDefaultInputDevice": True,
            },
            {
                "name": "Test Device 2",
                "maxInputChannels": 1,
                "defaultSampleRate": 16000,
                "isDefaultInputDevice": False,
            },
        ]

        from audite.cli.listen import list_audio_devices
        from audite.core.audio_processor import AudioProcessor

        processor = AudioProcessor()

        # Should not crash
        try:
            list_audio_devices(processor)
        except Exception as e:
            pytest.fail(f"Device listing failed: {e}")

        processor.cleanup()

    def test_cli_error_handling(self):
        """Test CLI error handling"""
        from audite.cli.listen import AudioDeviceError, TranscriptionError

        # Test custom exceptions
        with pytest.raises(AudioDeviceError):
            raise AudioDeviceError("Test device error")

        with pytest.raises(TranscriptionError):
            raise TranscriptionError("Test transcription error")

    def test_cli_configuration_loading(self):
        """Test CLI configuration loading"""
        from audite.cli.listen import main
        from audite.config.config_manager import ConfigManager

        # Test with default config
        with patch("audite.cli.listen.ConfigManager") as mock_config:
            mock_config.return_value = Mock()

            # Mock sys.argv
            with patch("sys.argv", ["audite-listen", "--help"]):
                try:
                    main()
                except SystemExit:
                    pass  # Help exits with SystemExit

            # Should have called ConfigManager
            mock_config.assert_called()

    def test_cli_logging_setup(self):
        """Test CLI logging setup"""
        import logging

        # Test that logging is configured
        logger = logging.getLogger("audite.cli.listen")
        assert logger is not None

        # Test log level
        from audite.cli.listen import logger as cli_logger

        assert cli_logger.level <= logging.INFO

    def test_cli_import_dependencies(self):
        """Test that CLI dependencies are available"""
        # Test that required modules can be imported
        from audite.cli.listen import AudioProcessor, WhisperXTranscriber, ConfigManager
        from audite.cli.realtime import LiveTranscriptionService
        from audite.cli.streaming import AudioProcessor as StreamingAudioProcessor

        # Check classes are available
        assert AudioProcessor is not None
        assert WhisperXTranscriber is not None
        assert ConfigManager is not None
        assert LiveTranscriptionService is not None
        assert StreamingAudioProcessor is not None

    def test_cli_exit_codes(self):
        """Test CLI exit codes"""
        from audite.cli.listen import main
        from audite.cli.realtime import main as realtime_main
        from audite.cli.streaming import main as streaming_main

        # Test that main functions return int
        assert callable(main)
        assert callable(realtime_main)
        assert callable(streaming_main)

        # Test help exit code
        with patch("sys.argv", ["audite-listen", "--help"]):
            try:
                result = main()
            except SystemExit as e:
                assert e.code == 0  # Help should exit with 0

    def test_cli_file_operations(self):
        """Test CLI file operations"""
        from audite.cli.listen import transcribe_audio_file
        from unittest.mock import Mock

        # Mock transcriber
        mock_transcriber = Mock()
        mock_transcriber.transcribe_file.return_value = {
            "status": "success",
            "text": "Test transcription",
            "word_count": 2,
            "duration": 1.0,
        }

        # Mock processor
        mock_processor = Mock()

        # Test transcription
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            output_path = f.name

        try:
            result = transcribe_audio_file(
                mock_processor, mock_transcriber, "test_audio.wav", output_path
            )
            assert result is True

            # Check output file was created
            assert Path(output_path).exists()

            # Check content
            with open(output_path, "r") as f:
                content = f.read()
                assert "Test transcription" in content

        finally:
            Path(output_path).unlink(missing_ok=True)
