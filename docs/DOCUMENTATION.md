# Audite Documentation

## Table of Contents

1. [Installation](#installation)
2. [Quick Start](#quick-start)
3. [CLI Reference](#cli-reference)
4. [Core Components](#core-components)
5. [Configuration](#configuration)
6. [API Reference](#api-reference)
7. [Development](#development)
8. [Troubleshooting](#troubleshooting)

---

## Installation

### Prerequisites

- Python 3.8 or higher
- uv package manager (recommended)
- Audio input device (microphone)

### Install with uv (Recommended)

```bash
# Clone the repository
git clone https://github.com/audite/audite.git
cd audite

# Install uv (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create virtual environment and install dependencies
uv venv --python 3.12
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
uv sync --dev

# Install optional dependencies for full functionality
uv add pyaudio webrtcvad soundfile
uv add whisperx torch torchvision
```

### Install with pip (Alternative)

```bash
# Clone the repository
git clone https://github.com/audite/audite.git
cd audite

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
pip install -e .
```

### Optional Dependencies

For enhanced functionality, install these optional packages:

```bash
# Voice Activity Detection
pip install webrtcvad

# Advanced transcription with WhisperX
pip install whisperx

# Speaker diarization
pip install pyannote.audio

# Audio file processing
pip install soundfile

# Web interface
pip install flask flask-socketio flask-cors
```

---

## Quick Start

### Basic Usage

```bash
# List available audio devices
uv run audite-listen --list-devices

# Record and transcribe 30 seconds
uv run audite-listen --device 2 --duration 30

# Real-time transcription
uv run audite-realtime --model small --diarization

# Transcribe audio file
uv run audite-streaming audio.wav --format json
```

### Web Interface

```bash
# Start web server
uv run python -m audite.web.app

# Open browser to http://localhost:5000
```

---

## CLI Reference

### audite-listen

Basic transcription CLI for recording and transcribing audio.

```bash
audite-listen [OPTIONS]
```

**Options:**
- `--device, -d`: Audio device ID
- `--list-devices, -l`: List available devices
- `--model, -m`: WhisperX model size (tiny, base, small, medium, large-v1, large-v2, large-v3)
- `--duration`: Recording duration in seconds
- `--output, -o`: Output file path
- `--diarization`: Enable speaker diarization
- `--hf-token`: HuggingFace token for diarization
- `--verbose, -v`: Enable verbose logging

**Examples:**
```bash
# List devices
audite-listen --list-devices

# Record 30 seconds
audite-listen --device 2 --duration 30

# Save to file
audite-listen --output transcript.txt

# Use small model with diarization
audite-listen --model small --diarization --hf-token YOUR_TOKEN
```

### audite-realtime

Real-time transcription with live display.

```bash
audite-realtime [OPTIONS]
```

**Options:**
- `--device, -d`: Audio device ID
- `--model, -m`: WhisperX model size
- `--chunk-duration`: Audio chunk duration (default: 10.0s)
- `--overlap-duration`: Overlap between chunks (default: 2.0s)
- `--diarization`: Enable speaker diarization
- `--output, -o`: Output file path
- `--save-session`: Save complete session
- `--quiet, -q`: Reduce output verbosity
- `--stats-interval`: Statistics display interval (default: 30s)

**Examples:**
```bash
# Basic real-time transcription
audite-realtime

# Custom chunk settings
audite-realtime --chunk-duration 5 --overlap 1

# Save session
audite-realtime --save-session --output session.txt

# Quiet mode with statistics
audite-realtime --quiet --stats-interval 60
```

### audite-streaming

File-based streaming transcription.

```bash
audite-streaming [OPTIONS] [INPUT...]
```

**Options:**
- `--watch, -w`: Watch directory for new files
- `--chunk-duration`: Audio chunk duration (default: 30.0s)
- `--overlap`: Overlap between chunks (default: 2.0s)
- `--chunks`: Maximum number of chunks
- `--model, -m`: WhisperX model size
- `--format`: Output format (txt, json, srt, vtt, csv)
- `--separate-files`: Save each chunk separately
- `--combine`: Combine all chunks
- `--batch`: Process multiple files
- `--parallel`: Number of parallel processes

**Examples:**
```bash
# Transcribe single file
audite-streaming audio.wav

# Process multiple files
audite-streaming *.wav --batch

# Export to JSON
audite-streaming audio.wav --format json

# Process in chunks
audite-streaming long_audio.wav --chunks 10 --separate-files
```

---

## Core Components

### AudioProcessor

Handles audio device management and recording.

```python
from audite.core.audio_processor import AudioProcessor

processor = AudioProcessor()
devices = processor.list_audio_devices()
processor.start_recording(device_id=2)
```

### VoiceActivityDetector

Detects speech in audio streams to reduce processing of silence.

```python
from audite.core.vad import VoiceActivityDetector

vad = VoiceActivityDetector(aggressiveness=3)
is_speech = vad.process_audio(audio_data)
```

### StreamingTranscriber

Real-time streaming transcription with overlap handling.

```python
from audite.core.streaming_transcriber import StreamingTranscriber

transcriber = StreamingTranscriber(model_manager, config)
transcriber.start_transcription(model_name="base")
```

### WhisperXTranscriber

Advanced transcription with speaker diarization.

```python
from audite.core.whisperx_transcriber import WhisperXTranscriber

transcriber = WhisperXTranscriber(
    model_name="base",
    enable_diarization=True,
    hf_token="your_token"
)
result = transcriber.transcribe_audio("audio.wav", "call_uuid")
```

---

## Configuration

### Configuration Files

Audite uses YAML configuration files:

- `config/config.yaml` - Main configuration
- `config/devices.yaml` - Audio device settings
- `config/models.yaml` - Model configurations

### Main Configuration

```yaml
audio:
  sample_rate: 16000
  channels: 1
  chunk_size: 1024
  format: "int16"

whisper:
  model_name: "base"
  enable_diarization: false
  device: "cpu"
  compute_type: "int8"

live:
  chunk_duration: 10.0
  overlap_duration: 2.0

huggingface:
  token: ""  # Set your HF token here

web:
  host: "localhost"
  port: 5000
  debug: false
```

### Environment Variables

- `HF_TOKEN` - HuggingFace token for speaker diarization
- `AUDITE_CONFIG_DIR` - Custom configuration directory
- `AUDITE_LOG_LEVEL` - Logging level (DEBUG, INFO, WARNING, ERROR)

---

## API Reference

### AudioProcessor

#### Methods

- `list_audio_devices()` - List available input devices
- `get_default_device()` - Get default audio device
- `start_recording(device_id)` - Start recording
- `stop_recording()` - Stop recording
- `get_audio_chunk(timeout)` - Get audio data

### VoiceActivityDetector

#### Methods

- `process_audio(audio_data)` - Process audio and detect speech
- `has_continuous_speech()` - Check for continuous speech
- `get_speech_ratio()` - Get speech ratio in buffer
- `get_performance_metrics()` - Get VAD performance

### StreamingTranscriber

#### Methods

- `start_transcription(model_name)` - Start streaming
- `stop_transcription()` - Stop streaming
- `add_audio_data(audio_data)` - Add audio to buffer
- `get_results()` - Get transcription results
- `get_performance_stats()` - Get performance metrics

---

## Development

### Project Structure

```
audite/
├── src/
│   └── audite/
│       ├── cli/           # Command line interfaces
│       ├── core/          # Core transcription engine
│       ├── config/        # Configuration management
│       ├── models/        # Model management
│       └── utils/         # Utilities
├── config/               # Configuration files
├── tests/               # Test suite
├── docs/                # Documentation
└── rework/              # Development roadmap
```

### Running Tests

```bash
# Run all tests
uv run python -m pytest tests/

# Run with coverage
uv run python -m pytest tests/ --cov=src --cov-report=html

# Run specific test
uv run python -m pytest tests/test_audio_processor.py
```

### Code Style

```bash
# Format code
uv run ruff format src/

# Lint code
uv run ruff check src/

# Type check
uv run python -m mypy src/
```

### Contributing

1. Fork the repository
2. Create feature branch
3. Make changes with tests
4. Run linting and type checking
5. Submit pull request

---

## Troubleshooting

### Common Issues

#### Audio Device Not Found

```bash
# List available devices
audite-listen --list-devices

# Check device permissions
# On Linux: add user to audio group
sudo usermod -a -G audio $USER
```

#### WhisperX Not Available

```bash
# Install WhisperX
uv add whisperx

# Check installation
uv run python -c "import whisperx; print('WhisperX available')"
```

#### VAD Not Working

```bash
# Install webrtcvad
uv add webrtcvad

# Test VAD
uv run python -c "import webrtcvad; print('VAD available')"
```

#### NumPy Compatibility

If you encounter NumPy compatibility errors:

```bash
# Option 1: Downgrade NumPy
uv add "numpy<2"

# Option 2: Rebuild PyTorch (recommended)
uv remove torch torchvision
uv add torch torchvision --force-reinstall
```

#### Memory Issues

```bash
# Use smaller model
audite-listen --model tiny

# Reduce chunk duration
audite-realtime --chunk-duration 5

# Monitor memory usage
htop  # or Activity Monitor on macOS
```

### Performance Optimization

1. **Use appropriate model size**
   - `tiny`: Fastest, lowest accuracy
   - `base`: Good balance
   - `small`: Better accuracy
   - `medium`: High accuracy, slower

2. **Adjust chunk duration**
   - Shorter chunks: Lower latency
   - Longer chunks: Better accuracy

3. **Enable VAD**
   - Reduces processing of silence
   - Improves overall performance

4. **Use GPU if available**
   - Set `device: "cuda"` in config
   - Requires CUDA-compatible GPU

### Getting Help

- Check the [GitHub Issues](https://github.com/audite/audite/issues)
- Review [AGENTS.md](AGENTS.md) for development patterns
- See [rework/](rework/) directory for roadmap

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.