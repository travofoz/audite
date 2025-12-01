# Audite Usage Examples

This document provides practical examples for using Audite in various scenarios.

## Table of Contents

1. [Basic Usage](#basic-usage)
2. [Advanced CLI Examples](#advanced-cli-examples)
3. [Python API Examples](#python-api-examples)
4. [Configuration Examples](#configuration-examples)
5. [Performance Optimization](#performance-optimization)
6. [Integration Examples](#integration-examples)

---

## Basic Usage

### Quick Start

```bash
# List available audio devices
uv run audite-listen --list-devices

# Record and transcribe 30 seconds from default device
uv run audite-listen --duration 30

# Start real-time transcription
uv run audite-realtime

# Transcribe an audio file
uv run audite-streaming meeting.wav
```

### Device Selection

```bash
# List all available devices
uv run audite-listen --list-devices

# Use specific device (e.g., USB microphone)
uv run audite-listen --device 3 --duration 60

# Real-time with specific device
uv run audite-realtime --device 2
```

---

## Advanced CLI Examples

### Model Selection

```bash
# Use tiny model for fastest transcription
uv run audite-listen --model tiny --duration 30

# Use large model for highest accuracy
uv run audite-listen --model large-v3 --duration 60

# Real-time with medium model
uv run audite-realtime --model medium
```

### Speaker Diarization

```bash
# Enable speaker diarization (requires HF token)
export HF_TOKEN="your_huggingface_token"
uv run audite-listen --diarization --duration 120

# Real-time with diarization
uv run audite-realtime --diarization --save-session

# Streaming with diarization
uv run audite-streaming interview.wav --diarization --format json
```

### Output Formats

```bash
# Save transcription to text file
uv run audite-listen --output meeting_notes.txt --duration 1800

# Export to JSON with metadata
uv run audite-streaming speech.wav --format json --output transcript.json

# Export to SRT subtitles
uv run audite-streaming video_audio.wav --format srt --output subtitles.srt

# Export to WebVTT for web
uv run audite-streaming podcast.wav --format vtt --output podcast.vtt
```

### Batch Processing

```bash
# Process multiple audio files
uv run audite-streaming *.wav --batch --output ./transcripts/

# Process with custom chunk size
uv run audite-streaming long_recording.wav --chunks 20 --chunk-duration 60

# Parallel processing
uv run audite-streaming *.wav --parallel 4 --batch
```

---

## Python API Examples

### Basic Audio Processing

```python
from audite.core.audio_processor import AudioProcessor

# Initialize audio processor
processor = AudioProcessor()

# List available devices
devices = processor.list_audio_devices()
for device in devices:
    print(f"Device {device['id']}: {device['name']}")

# Get default device
default_device = processor.get_default_device()
print(f"Default device: {default_device['name']}")

# Start recording
if processor.start_recording(device_id=default_device['id']):
    print("Recording started...")
    
    # Record for 5 seconds
    import time
    time.sleep(5)
    
    # Get some audio data
    audio_chunk = processor.get_audio_chunk(timeout=1.0)
    if audio_chunk:
        print(f"Got {len(audio_chunk)} bytes of audio")
    
    # Stop recording
    processor.stop_recording()
    print("Recording stopped")
```

### Voice Activity Detection

```python
from audite.core.vad import VoiceActivityDetector
import numpy as np

# Initialize VAD
vad = VoiceActivityDetector(aggressiveness=3, sample_rate=16000)

# Generate some test audio (sine wave)
sample_rate = 16000
duration = 2.0
frequency = 440  # A4 note
t = np.linspace(0, duration, int(sample_rate * duration))
audio_data = 0.3 * np.sin(2 * np.pi * frequency * t)

# Process audio through VAD
is_speech = vad.process_audio(audio_data)
print(f"Speech detected: {is_speech}")

# Get VAD status
status = vad.get_status()
print(f"Speech ratio: {status['speech_ratio']:.2f}")
print(f"VAD available: {status['vad_available']}")

# Get performance metrics
metrics = vad.get_performance_metrics()
print(f"Silence reduction: {metrics['silence_reduction']:.1f}%")
```

### Audio Buffer Management

```python
from audite.core.audio_buffer import CircularAudioBuffer, AudioBufferManager
import numpy as np

# Create circular buffer
buffer = CircularAudioBuffer(max_size_seconds=30.0, sample_rate=16000)

# Write audio data
audio_data = np.random.randn(16000).astype(np.float32)  # 1 second of noise
buffer.write(audio_data)

# Read audio data
read_data = buffer.read(8000)  # Read 0.5 seconds
print(f"Read {len(read_data)} samples")

# Get buffer statistics
stats = buffer.get_statistics()
print(f"Buffer utilization: {stats['buffer_utilization']:.1f}%")
print(f"Overruns: {stats['overruns']}")

# Use buffer manager
manager = AudioBufferManager()
manager.create_buffer("input", max_size_seconds=60.0)
manager.create_buffer("output", max_size_seconds=30.0)

# Write to named buffer
manager.write_to_buffer("input", audio_data)

# Read from named buffer
output_data = manager.read_from_buffer("output", 8000)
```

### Streaming Transcription

```python
from audite.core.streaming_transcriber import StreamingTranscriber
from audite.models.model_manager import ModelManager
import numpy as np

# Initialize components
model_manager = ModelManager()
config = {
    'chunk_duration': 2.0,
    'overlap_duration': 0.5,
    'sample_rate': 16000
}

transcriber = StreamingTranscriber(model_manager, config)

# Add result callback
def on_transcription(result):
    print(f"Transcription: {result.text}")
    print(f"Confidence: {result.confidence:.2f}")
    print(f"Processing time: {result.processing_time:.2f}s")

transcriber.add_result_callback(on_transcription)

# Start transcription
if transcriber.start_transcription(model_name="base"):
    print("Streaming transcription started")
    
    # Simulate adding audio data
    for i in range(10):
        # Generate 2 seconds of test audio
        audio_data = np.random.randn(32000).astype(np.float32) * 0.1
        transcriber.add_audio_data(audio_data)
        
        # Get results
        results = transcriber.get_results()
        for result in results:
            print(f"Live result: {result.text}")
        
        import time
        time.sleep(2.0)
    
    # Stop transcription
    transcriber.stop_transcription()
    print("Streaming transcription stopped")

# Get performance statistics
stats = transcriber.get_performance_stats()
print(f"Average latency: {stats['avg_latency']:.2f}s")
print(f"95th percentile latency: {stats['p95_latency']:.2f}s")
```

### WhisperX Transcription

```python
from audite.core.whisperx_transcriber import WhisperXTranscriber

# Initialize transcriber with diarization
transcriber = WhisperXTranscriber(
    model_name="base",
    enable_diarization=True,
    hf_token="your_huggingface_token"
)

# Transcribe audio file
result = transcriber.transcribe_audio("meeting.wav", "meeting_001")

if result and result.get("status") == "success":
    print(f"Transcription: {result['full_text']}")
    print(f"Language: {result['language']}")
    print(f"Duration: {result['duration']:.1f}s")
    print(f"Speakers: {result['total_speakers']}")
    
    # Process segments
    for segment in result['segments']:
        speaker = segment.get('speaker', 'unknown')
        role = segment.get('speaker_role', 'unknown')
        text = segment.get('text', '')
        start = segment.get('start', 0)
        end = segment.get('end', 0)
        
        print(f"[{start:.1f}-{end:.1f}] {speaker} ({role}): {text}")
else:
    print(f"Transcription failed: {result.get('error', 'Unknown error')}")

# Validate transcription
if transcriber.validate_transcription(result):
    print("Transcription quality is acceptable")
else:
    print("Transcription quality is poor")
```

---

## Configuration Examples

### Basic Configuration

```yaml
# config/config.yaml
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

### Advanced Configuration

```yaml
# config/config.yaml - Advanced setup
audio:
  sample_rate: 16000
  channels: 1
  chunk_size: 1024
  format: "int16"
  device_buffer_size: 8192

whisper:
  model_name: "small"
  enable_diarization: true
  device: "cuda"  # Use GPU if available
  compute_type: "float16"  # Better GPU performance
  language: "auto"  # Auto-detect language

live:
  chunk_duration: 5.0  # Shorter chunks for lower latency
  overlap_duration: 1.0
  max_buffer_size: 60.0  # 1 minute buffer
  vad_enabled: true

vad:
  aggressiveness: 3  # Most aggressive
  frame_duration: 30  # milliseconds
  speech_threshold: 3  # consecutive frames
  silence_threshold: 5  # consecutive frames

huggingface:
  token: "${HF_TOKEN}"  # Environment variable
  cache_dir: "./models_cache"

web:
  host: "0.0.0.0"  # Allow external connections
  port: 5000
  debug: false
  cors_enabled: true
  max_upload_size: "100MB"

performance:
  enable_monitoring: true
  log_interval: 30  # seconds
  memory_limit_mb: 1024
  cpu_limit_percent: 80
```

### Environment Configuration

```bash
# .env file
HF_TOKEN=your_huggingface_token_here
AUDITE_CONFIG_DIR=/path/to/custom/config
AUDITE_LOG_LEVEL=INFO
AUDITE_MODEL_CACHE_DIR=/path/to/model/cache
AUDITE_WEB_HOST=0.0.0.0
AUDITE_WEB_PORT=8080
```

---

## Performance Optimization

### Memory Optimization

```python
# Use smaller model for memory-constrained environments
transcriber = WhisperXTranscriber(model_name="tiny")

# Reduce buffer sizes
config = {
    'chunk_duration': 1.0,  # Shorter chunks
    'overlap_duration': 0.2,  # Less overlap
    'sample_rate': 16000
}

# Use circular buffers with limited size
buffer = CircularAudioBuffer(max_size_seconds=10.0)  # 10 seconds max
```

### CPU Optimization

```python
# Use int8 quantization
transcriber = WhisperXTranscriber(
    model_name="base",
    compute_type="int8"  # Reduced memory usage
)

# Enable VAD to reduce processing
vad = VoiceActivityDetector(aggressiveness=3)  # Filter silence

# Batch processing for efficiency
batch_transcriber = BatchTranscriber(batch_size=4)
```

### GPU Optimization

```python
# Use GPU with float16
transcriber = WhisperXTranscriber(
    model_name="medium",
    device="cuda",
    compute_type="float16"  # Better GPU performance
)

# Larger batches for GPU utilization
config = {
    'chunk_duration': 10.0,  # Larger chunks
    'batch_size': 8,  # More parallel processing
}
```

### Latency Optimization

```python
# Minimize latency for real-time applications
config = {
    'chunk_duration': 1.0,  # Short chunks
    'overlap_duration': 0.2,  # Minimal overlap
    'vad_enabled': True,  # Skip silence
}

# Use tiny model for speed
transcriber = WhisperXTranscriber(model_name="tiny")

# Disable diarization for speed
transcriber = WhisperXTranscriber(enable_diarization=False)
```

---

## Integration Examples

### Flask Web Integration

```python
from flask import Flask, request, jsonify
from audite.core.streaming_transcriber import StreamingTranscriber
from audite.models.model_manager import ModelManager
import threading

app = Flask(__name__)

# Initialize transcription components
model_manager = ModelManager()
transcriber = StreamingTranscriber(model_manager, {
    'chunk_duration': 2.0,
    'overlap_duration': 0.5
})

# Store results
transcription_results = []

def on_transcription(result):
    transcription_results.append({
        'text': result.text,
        'timestamp': result.timestamp,
        'confidence': result.confidence
    })

transcriber.add_result_callback(on_transcription)

@app.route('/api/start', methods=['POST'])
def start_transcription():
    data = request.json
    model_name = data.get('model', 'base')
    
    if transcriber.start_transcription(model_name):
        return jsonify({'status': 'started'})
    else:
        return jsonify({'status': 'error', 'message': 'Failed to start'}), 500

@app.route('/api/stop', methods=['POST'])
def stop_transcription():
    transcriber.stop_transcription()
    return jsonify({'status': 'stopped'})

@app.route('/api/results', methods=['GET'])
def get_results():
    return jsonify({
        'results': transcription_results[-10:],  # Last 10 results
        'total': len(transcription_results)
    })

@app.route('/api/audio', methods=['POST'])
def upload_audio():
    if 'audio' not in request.files:
        return jsonify({'error': 'No audio file'}), 400
    
    audio_file = request.files['audio']
    audio_data = process_audio_file(audio_file)  # Your audio processing
    transcriber.add_audio_data(audio_data)
    
    return jsonify({'status': 'received'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
```

### WebSocket Integration

```python
from flask_socketio import SocketIO, emit
from audite.core.streaming_transcriber import StreamingTranscriber
from audite.models.model_manager import ModelManager

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")

# Initialize transcription
model_manager = ModelManager()
transcriber = StreamingTranscriber(model_manager, {
    'chunk_duration': 2.0,
    'overlap_duration': 0.5
})

def on_transcription(result):
    socketio.emit('transcription', {
        'text': result.text,
        'timestamp': result.timestamp,
        'confidence': result.confidence
    })

transcriber.add_result_callback(on_transcription)

@socketio.on('start_transcription')
def handle_start(data):
    model_name = data.get('model', 'base')
    if transcriber.start_transcription(model_name):
        emit('status', {'message': 'Transcription started'})
    else:
        emit('error', {'message': 'Failed to start transcription'})

@socketio.on('stop_transcription')
def handle_stop():
    transcriber.stop_transcription()
    emit('status', {'message': 'Transcription stopped'})

@socketio.on('audio_data')
def handle_audio(data):
    import numpy as np
    audio_data = np.array(data['audio'], dtype=np.float32)
    transcriber.add_audio_data(audio_data)

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000)
```

### CLI Integration

```python
# Custom CLI script using Audite components
import argparse
from audite.core.audio_processor import AudioProcessor
from audite.core.streaming_transcriber import StreamingTranscriber
from audite.models.model_manager import ModelManager

def main():
    parser = argparse.ArgumentParser(description='Custom transcription tool')
    parser.add_argument('--device', type=int, help='Audio device ID')
    parser.add_argument('--model', default='base', help='Model name')
    parser.add_argument('--duration', type=int, help='Duration in seconds')
    args = parser.parse_args()
    
    # Initialize components
    processor = AudioProcessor()
    model_manager = ModelManager()
    transcriber = StreamingTranscriber(model_manager, {
        'chunk_duration': 2.0,
        'overlap_duration': 0.5
    })
    
    # Start transcription
    if transcriber.start_transcription(args.model):
        print(f"Started transcription with model {args.model}")
        
        # Start recording
        if processor.start_recording(args.device):
            print(f"Recording from device {args.device}")
            
            # Record for specified duration
            import time
            time.sleep(args.duration)
            
            # Stop recording
            processor.stop_recording()
            transcriber.stop_transcription()
            
            # Get results
            results = transcriber.get_results()
            for result in results:
                print(f"Transcription: {result.text}")
        else:
            print("Failed to start recording")
    else:
        print("Failed to start transcription")

if __name__ == '__main__':
    main()
```

---

## Troubleshooting Examples

### Debug Audio Issues

```python
from audite.core.audio_processor import AudioProcessor

# Debug audio device issues
processor = AudioProcessor()
devices = processor.list_audio_devices()

for device in devices:
    print(f"Device {device['id']}: {device['name']}")
    print(f"  Channels: {device['channels']}")
    print(f"  Sample Rate: {device['sample_rate']}")
    print(f"  Default: {device['is_default']}")
    
    # Test device
    if processor.test_device(device['id'], test_duration=1.0):
        print(f"  ✅ Device test passed")
    else:
        print(f"  ❌ Device test failed")
```

### Debug Transcription Issues

```python
from audite.core.whisperx_transcriber import WhisperXTranscriber

# Test with different models
models = ['tiny', 'base', 'small']
for model in models:
    print(f"Testing model: {model}")
    transcriber = WhisperXTranscriber(model_name=model)
    
    result = transcriber.transcribe_audio("test.wav", "test")
    if result and result.get("status") == "success":
        print(f"  ✅ {model}: {result['full_text'][:50]}...")
    else:
        print(f"  ❌ {model}: {result.get('error', 'Unknown error')}")
```

### Performance Monitoring

```python
from audite.core.streaming_transcriber import StreamingTranscriber
from audite.models.model_manager import ModelManager
import time

# Monitor performance during transcription
model_manager = ModelManager()
transcriber = StreamingTranscriber(model_manager, {
    'chunk_duration': 2.0,
    'overlap_duration': 0.5
})

def monitor_performance():
    while True:
        stats = transcriber.get_performance_stats()
        status = transcriber.get_status()
        
        print(f"Latency: {stats['avg_latency']:.2f}s")
        print(f"Buffer size: {status['buffer_size']} samples")
        print(f"Queue size: {status['queue_size']}")
        
        time.sleep(10)  # Monitor every 10 seconds

# Start monitoring in background
import threading
monitor_thread = threading.Thread(target=monitor_performance, daemon=True)
monitor_thread.start()
```

These examples demonstrate common usage patterns and can be adapted for specific use cases.