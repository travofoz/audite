# Audite - Advanced Audio Transcription

Audite is a comprehensive real-time audio transcription system powered by OpenAI's Whisper model, featuring web interface and multiple output formats.

## Features

- **Real-time Streaming Transcription** with < 2 second latency
- **Voice Activity Detection** to reduce processing of silence
- **Web Interface** with real-time updates via WebSocket

- **Multiple Output Formats** (JSON, SRT, VTT, CSV, Plain Text)
- **Performance Monitoring** with memory and latency tracking
- **Model Optimization** with caching and warmup
- **Batch Processing** for improved GPU utilization

## Quick Start

### Installation

```bash
# Clone and navigate to project
cd audite

# Install uv (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create virtual environment and install dependencies
uv venv --python 3.12
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
uv sync --dev

# Copy environment file and configure
cp .env.example .env
# Edit .env with your Hugging Face token and other settings
```

### Basic Usage

```bash
# Web interface (recommended)
uv run python -m audite.web.app

# Command line interface
uv run python -m audite.cli.listen --help
uv run python -m audite.cli.realtime --help
uv run python -m audite.cli.streaming --help

# Quick examples
uv run python -m audite.cli.listen --list-devices
uv run python -m audite.cli.listen --device 2 --duration 30
uv run python -m audite.cli.realtime --model small --diarization
uv run python -m audite.cli.streaming audio.wav --format json
```

### Web Interface

1. Start the web server: `python -m audite.web.app`
2. Open browser to `http://localhost:5000`
3. Select audio device and configure settings
4. Click "Start Transcription"

## Architecture

```
audite/
├── src/
│   ├── core/           # Core transcription functionality
│   ├── utils/          # Utilities and helpers
│   ├── models/         # Model management and optimization
│   ├── web/           # Web interface and API

│   ├── output/         # Export formatters
│   └── ui/            # UI components and indicators
├── config/            # Configuration files
├── static/            # Static web assets
├── templates/         # HTML templates
├── tests/             # Test suite
├── docs/              # Documentation
└── exports/           # Exported transcriptions
```

## Configuration

Audite uses YAML configuration files located in `config/`:

- `config.yaml` - Main configuration
- `devices.yaml` - Audio device settings
- `models.yaml` - Model configurations

## Performance

- **Latency**: < 2 seconds for real-time transcription
- **Memory**: < 1GB for base model operation
- **Accuracy**: > 95% with clear audio
- **GPU Utilization**: > 70% with batch processing

## Output Formats

- **JSON** - Structured data with metadata
- **SRT** - SubRip subtitle format
- **VTT** - WebVTT subtitle format
- **CSV** - Spreadsheet-compatible format
- **Plain Text** - Simple text output

## Development

### Running Tests

```bash
python -m pytest tests/
```

### Code Style

Follow the patterns in `AGENTS.md` for consistent code style and architecture.

### Documentation

See `docs/DOCUMENTATION.md` for comprehensive documentation:
- Installation and setup instructions
- CLI reference with examples
- Core component API
- Configuration guide
- Development and troubleshooting
- Performance optimization tips

## License

This project uses open-source components. See individual package licenses for usage terms.

## Support

For issues and questions:
1. Check the troubleshooting guide
2. Review the documentation
3. Check existing issues
4. Create new issue with detailed information