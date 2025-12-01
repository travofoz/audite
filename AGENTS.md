# Audite - Agent Guidelines

## Commands
- **Run web interface**: `uv run python -m audite.web.app`
- **Run CLI applications**: `uv run python -m audite.cli.listen`, `uv run python -m audite.cli.realtime`, `uv run python -m audite.cli.streaming`
- **Environment setup**: `uv venv --python 3.12` (if .venv doesn't exist), `uv pip install -r requirements.txt`, `uv pip install -e .`
- **Run tests**: `uv run python -m pytest tests/`
- **Lint**: `uv run ruff check src/`
- **Type check**: `uv run python -m mypy src/`
- **Format code**: `uv run ruff format src/`

## Code Style Guidelines

### Imports
- Group standard library, then third-party imports
- Preferred order: `os`, `sys`, `threading`, `queue`, `tempfile`, `warnings`, `logging`, `time`, `json`, `yaml`
- Third-party: `pyaudio`, `whisper`, `torch`, `numpy`, `scipy`, `flask`
- Local imports: `from audite.core import ...`, `from audite.utils import ...`

### Naming Conventions
- **Classes**: PascalCase (`AudioProcessor`, `TranscriptionService`)
- **Functions/Variables**: snake_case (`process_audio`, `transcription_result`)
- **Constants**: UPPER_SNAKE_CASE (`SAMPLE_RATE`, `CHUNK_SIZE`)
- **Private**: underscore prefix (`_internal_method`, `_private_var`)

### Audio Parameters
- **Sample Rate**: 16000 Hz (Whisper optimal)
- **Channels**: 1 (mono)
- **Format**: 16-bit PCM (`pyaudio.paInt16`)
- **Chunk Size**: 1024 samples (default, configurable)
- **Frame Duration**: 30ms for VAD (configurable)

### Error Handling
- Use structured logging with `logging.getLogger(__name__)`
- Implement retry mechanisms with exponential backoff
- Handle GPU memory errors with CPU fallback
- Use try/except for I/O operations and device access
- Graceful degradation when resources constrained

### Threading & Concurrency
- Use `threading.Event()` for stop signals
- Use `queue.Queue()` for thread-safe data exchange
- Use `threading.Lock()` for shared resource protection
- Daemon threads for background services
- Proper thread cleanup in shutdown procedures

### Configuration Management
- Use YAML configuration files in `config/` directory
- Environment variable overrides with `.env` file
- Configuration validation with JSON schemas
- Hot-reload support for runtime changes
- Separate configs for different environments

### Voice Activity Detection (VAD)
- Use WebRTC VAD for speech detection (webrtcvad)
- Configurable aggressiveness (0-3, higher = more aggressive)
- Frame duration: 30ms (configurable: 10, 20, 30ms)
- Speech threshold: 3 consecutive speech frames
- Silence threshold: 5 consecutive silence frames
- Fallback to energy-based VAD when webrtcvad unavailable
- Performance metrics: silence reduction, speech detection rate

### Audio Buffer Management
- Use circular buffers for efficient memory management
- Configurable buffer size (default: 30 seconds)
- Thread-safe operations with locks
- Audio level monitoring with RMS calculation
- Buffer statistics: utilization, overruns, underruns
- Support for multiple named buffers
- Automatic buffer resizing and cleanup

### Streaming Transcription
- Overlap handling to avoid missing speech at chunk boundaries
- Configurable chunk duration (default: 1.5s)
- Configurable overlap duration (default: 0.3s)
- Batch processing for improved GPU utilization
- Performance tracking: latency, throughput, real-time factor
- Graceful dependency handling (torch, whisper, numpy)
- Result callbacks and queue management

### Model Management
- Use `ModelManager` for model loading and caching
- Implement model warmup for better performance
- Support dynamic model switching
- GPU/CPU automatic detection and fallback
- Memory optimization with quantization

### Web Interface Patterns
- Use Flask with SocketIO for real-time communication
- Bootstrap for responsive UI components
- WebSocket events for live updates
- RESTful API endpoints for configuration
- Template inheritance with Jinja2

### File Structure
```
audite/
├── src/
│   ├── audite/          # Main package
│   │   ├── __init__.py
│   │   ├── core/        # Core transcription logic
│   │   ├── utils/       # Utilities and helpers
│   │   ├── models/      # Model management
│   │   ├── web/         # Web interface

│   │   ├── output/      # Export formatters
│   │   ├── ui/          # UI components
│   │   └── cli/         # Command line interfaces
│   └── tests/           # Test suite
├── config/              # Configuration files
├── static/              # Web assets
├── templates/           # HTML templates
├── docs/                # Documentation
└── exports/             # Exported files
```

### Testing Patterns
- Unit tests for individual modules
- Integration tests for end-to-end workflows
- Mock audio devices for CI/CD
- Performance benchmarks
- Error injection testing

### Performance Considerations
- Circular buffers for audio data
- Batch processing for GPU efficiency
- Memory monitoring and cleanup
- Streaming transcription for low latency
- Model caching and warmup

### Security Practices
- Input validation for all user inputs
- File path sanitization
- Rate limiting for API endpoints
- Secure WebSocket connections
- Environment variable usage for secrets

### Documentation Standards
- Docstrings for all public functions/classes
- Type hints for function signatures
- Usage examples in docstrings
- API documentation with OpenAPI/Swagger
- README with quick start guide

### Development Workflow
1. Create feature branch from main
2. Implement with test coverage
3. Run linting and type checking
4. Update documentation
5. Submit pull request with description

### Common Patterns

#### Audio Processing
```python
class AudioProcessor:
    def __init__(self, config: Dict[str, Any]):
        self.sample_rate = config.get('sample_rate', 16000)
        self.chunk_size = config.get('chunk_size', 1024)
        self.logger = logging.getLogger(__name__)
    
    def process_chunk(self, audio_data: np.ndarray) -> Dict[str, Any]:
        """Process audio chunk and return results"""
        try:
            # Processing logic here
            return {"success": True, "data": processed_data}
        except Exception as e:
            self.logger.error(f"Audio processing error: {e}")
            return {"success": False, "error": str(e)}
```

#### Configuration Loading
```python
def load_config(config_path: str = "config/config.yaml") -> Dict[str, Any]:
    """Load and validate configuration"""
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        validate_config(config)
        return config
    except Exception as e:
        logger.error(f"Config loading error: {e}")
        return get_default_config()
```

#### WebSocket Events
```python
@socketio.on('start_transcription')
def handle_start_transcription(data):
    """Handle transcription start request"""
    try:
        device_id = data.get('device_id')
        success = transcription_service.start(device_id)
        emit('transcription_started' if success else 'error', 
              {'message': 'Started' if success else 'Failed'})
    except Exception as e:
        emit('error', {'message': str(e)})
```

These patterns ensure consistency, maintainability, and reliability across the Audite codebase.