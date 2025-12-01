# Audite Web Interface Documentation

## Overview

The Audite web interface provides a user-friendly, browser-based way to access real-time audio transcription capabilities. Built with Flask and Socket.IO, it offers real-time transcription streaming, device management, and live performance monitoring.

## Quick Start

### 1. Start the Web Server

```bash
# Using uv (recommended)
uv run python -m audite.web.app

# Or with custom host/port
uv run python -m audite.web.app --host 0.0.0.0 --port 8080

# Enable debug mode
uv run python -m audite.web.app --debug
```

### 2. Access the Interface

Open your web browser and navigate to:
- Default: `http://127.0.0.1:5000`
- Custom: `http://<host>:<port>`

## Features

### Real-time Transcription
- Live audio transcription streaming
- Confidence scores for each segment
- Timestamp tracking
- Automatic language detection

### Device Management
- Automatic audio device detection
- Support for multiple input devices
- Device testing capabilities
- Real-time audio level monitoring

### Model Management
- Multiple Whisper model support (tiny, base, small, medium, large)
- Dynamic model switching
- GPU/CPU automatic detection
- Model performance monitoring

### Configuration
- Web-based configuration management
- Real-time parameter adjustment
- VAD (Voice Activity Detection) controls
- Language selection

### Performance Monitoring
- Real-time latency tracking
- Memory usage monitoring
- Audio level visualization
- Performance graphs

## API Reference

### REST Endpoints

#### Get Audio Devices
```http
GET /api/devices
```

Response:
```json
{
  "success": true,
  "devices": [
    {
      "id": 0,
      "name": "Default Device",
      "channels": 2,
      "sample_rate": 44100
    }
  ]
}
```

#### Get Configuration
```http
GET /api/config
```

Response:
```json
{
  "success": true,
  "config": {
    "audio": {
      "sample_rate": 16000,
      "channels": 1,
      "chunk_size": 1024
    },
    "model": {
      "name": "base",
      "device": "auto"
    }
  }
}
```

#### Update Configuration
```http
POST /api/config
Content-Type: application/json

{
  "audio": {
    "sample_rate": 48000
  },
  "model": {
    "name": "small"
  }
}
```

#### Get Available Models
```http
GET /api/models
```

Response:
```json
{
  "success": true,
  "models": {
    "available": ["tiny", "base", "small", "medium", "large"],
    "loaded": ["base"],
    "current": "base",
    "device_info": {
      "device": "cpu",
      "memory": "500MB"
    }
  }
}
```

#### Switch Model
```http
POST /api/models/<model_name>
```

#### Get System Status
```http
GET /api/status
```

Response:
```json
{
  "success": true,
  "status": {
    "is_transcribing": false,
    "current_device": null,
    "connected_clients": 1,
    "performance": {
      "avg_latency": 0.5,
      "memory_usage": 300.0
    }
  }
}
```

### WebSocket Events

#### Connection Events

**Connect:**
```javascript
socket.on('connect', function() {
    console.log('Connected to Audite');
});

socket.on('connected', function(data) {
    console.log('Welcome message:', data.message);
    console.log('Initial status:', data.status);
});
```

**Disconnect:**
```javascript
socket.on('disconnect', function() {
    console.log('Disconnected from Audite');
});
```

#### Transcription Events

**Start Transcription:**
```javascript
socket.emit('start_transcription', {
    device_id: 1,
    config: {
        model: 'base',
        language: 'en',
        vad_enabled: true
    }
});

socket.on('transcription_started', function(data) {
    console.log('Transcription started:', data.message);
});
```

**Stop Transcription:**
```javascript
socket.emit('stop_transcription');

socket.on('transcription_stopped', function(data) {
    console.log('Transcription stopped:', data.message);
});
```

**Live Transcription:**
```javascript
socket.on('transcription', function(data) {
    console.log('Transcription result:', data.text);
    console.log('Confidence:', data.confidence);
    console.log('Timestamp:', data.timestamp);
});
```

**Status Updates:**
```javascript
socket.on('status_update', function(status) {
    console.log('Transcription status:', status.is_transcribing);
    console.log('Audio level:', status.audio_level);
    console.log('Performance:', status.performance);
});
```

**Error Handling:**
```javascript
socket.on('error', function(data) {
    console.error('Error:', data.message);
});
```

## Configuration Options

### Audio Settings
- `sample_rate`: Audio sample rate (default: 16000)
- `channels`: Number of audio channels (default: 1)
- `chunk_size`: Audio buffer size (default: 1024)

### Model Settings
- `name`: Whisper model name (tiny, base, small, medium, large)
- `device`: Processing device (auto, cpu, cuda)
- `language`: Transcription language (auto, en, es, fr, de, zh, etc.)

### VAD Settings
- `enabled`: Enable/disable Voice Activity Detection
- `aggressiveness`: VAD sensitivity (0-3, higher = more aggressive)
- `frame_duration_ms`: Frame duration for VAD (10, 20, 30ms)

### Web Settings
- `host`: Server bind address (default: 127.0.0.1)
- `port`: Server port (default: 5000)
- `debug`: Enable debug mode (default: false)
- `cors_origins`: Allowed CORS origins

## Usage Examples

### Basic Transcription

1. Open the web interface
2. Select your audio device from the dropdown
3. Choose your preferred model (base is good for most cases)
4. Click "Start" to begin transcription
5. Speak into your microphone
6. Watch real-time transcription appear
7. Click "Stop" when finished

### Advanced Configuration

1. Click the settings button (⚙️) in the transcription panel
2. Adjust model size for accuracy/speed tradeoff
3. Enable/disable VAD for automatic speech detection
4. Set specific language if needed
5. Configure audio parameters for your setup

### Export Transcription

1. Complete your transcription session
2. Click the export button (⬇️) in the transcription panel
3. Choose format (currently supports plain text)
4. Save the exported file

## Troubleshooting

### Common Issues

**No Audio Devices Found**
- Check microphone permissions
- Ensure audio drivers are installed
- Try different USB ports for external mics

**Transcription Not Starting**
- Verify device is not in use by another application
- Check audio permissions in browser settings
- Try refreshing the page

**Poor Transcription Quality**
- Ensure clear audio input
- Reduce background noise
- Try larger model (small, medium)
- Speak clearly and at moderate pace

**High Latency**
- Use smaller model (tiny, base)
- Ensure GPU is available and working
- Check network connection if using cloud models

**WebSocket Connection Issues**
- Check browser WebSocket support
- Verify firewall settings
- Try different browser (Chrome, Firefox recommended)

### Performance Optimization

**For Low Latency:**
- Use tiny or base model
- Enable GPU acceleration
- Reduce audio chunk size
- Disable unnecessary features

**For High Accuracy:**
- Use medium or large model
- Enable VAD to filter silence
- Use high-quality microphone
- Speak in optimal conditions

**For Resource Efficiency:**
- Use CPU if GPU memory is limited
- Enable VAD to reduce processing
- Adjust chunk size appropriately
- Monitor memory usage

## Development

### Running in Development Mode

```bash
# Enable debug mode for hot reloading
uv run python -m audite.web.app --debug

# Or set in config.yaml
web:
  debug: true
```

### Custom Configuration

Create a custom `config.yaml`:

```yaml
web:
  host: "0.0.0.0"
  port: 8080
  debug: true
  cors_origins: ["http://localhost:3000"]

audio:
  sample_rate: 16000
  channels: 1
  chunk_size: 512

model:
  name: "small"
  device: "auto"
  cache_dir: "custom_models"

vad:
  enabled: true
  aggressiveness: 2
  frame_duration_ms: 30
```

### Integration with Other Applications

The web interface provides REST APIs and WebSocket events that can be integrated with other applications:

**REST API Integration:**
- Use `/api/devices` to get available audio inputs
- Use `/api/config` to configure transcription settings
- Use `/api/models` to manage Whisper models

**WebSocket Integration:**
- Connect to WebSocket for real-time events
- Listen for `transcription` events for live results
- Send `start_transcription`/`stop_transcription` commands

## Security Considerations

### Network Security
- Web interface binds to localhost by default
- Configure firewall for remote access
- Use HTTPS in production environments

### Data Privacy
- Audio processing happens locally
- No data sent to external servers
- Transcription history stored locally

### Access Control
- Consider authentication for production use
- Implement rate limiting for API endpoints
- Secure WebSocket connections with WSS

## Performance Benchmarks

### Expected Performance

**Latency:**
- Tiny model: < 1 second
- Base model: < 2 seconds
- Small model: < 3 seconds
- Medium model: < 5 seconds
- Large model: < 10 seconds

**Memory Usage:**
- Tiny model: ~100MB
- Base model: ~300MB
- Small model: ~500MB
- Medium model: ~1GB
- Large model: ~2GB

**CPU/GPU Usage:**
- CPU: 30-70% during transcription
- GPU: 50-90% during transcription
- Idle: < 5% when not transcribing

## Support

For issues, questions, or feature requests:
1. Check the troubleshooting section above
2. Review logs for error messages
3. Test with different browsers/devices
4. Report issues with system information

## Future Enhancements

Planned features for future releases:
- Multiple export formats (SRT, VTT, JSON)
- User authentication and profiles
- Cloud model integration
- Batch transcription from files
- Advanced audio preprocessing
- Custom vocabulary support
- Real-time translation
- Speaker diarization