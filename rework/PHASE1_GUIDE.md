# Audite Phase 1: Core Transcription Engine

## Session 1 Implementation Guide

### Overview
**Focus**: Audio processing, VAD, and streaming transcription
**Prerequisites**: Phase 0 foundation setup completed
**Target Latency**: < 2 seconds for real-time transcription

---

## 1. Audio Processing Core

**Priority**: High | **Complexity**: High | **Time**: 30 minutes

**Dependencies**: `pyaudio`, `numpy`, `scipy`, `webrtcvad`

**Create files**:
- `src/audite/core/audio_processor.py`
- `src/audite/core/vad.py`
- `src/audite/core/audio_buffer.py`

**Implementation**:
```python
# src/audite/core/audio_processor.py
import pyaudio
import numpy as np
import threading
import logging
from typing import Optional, Callable, Dict, Any
from dataclasses import dataclass

@dataclass
class AudioConfig:
    sample_rate: int = 16000
    channels: int = 1
    chunk_size: int = 1024
    format: int = pyaudio.paInt16

class AudioProcessor:
    def __init__(self, config: AudioConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # PyAudio instance
        self.pyaudio = None
        self.stream = None
        self.device_index = None
        
        # Audio buffer
        self.audio_buffer = np.array([], dtype=np.float32)
        self.buffer_lock = threading.Lock()
        
        # Callbacks
        self.audio_callbacks = []
        
        # State
        self.is_recording = False
        self.recording_thread = None
        
    def initialize_audio(self):
        """Initialize PyAudio and list devices"""
        try:
            self.pyaudio = pyaudio.PyAudio()
            self.logger.info("Audio system initialized")
            return True
        except Exception as e:
            self.logger.error(f"Failed to initialize audio: {e}")
            return False
    
    def get_audio_devices(self) -> list:
        """Get list of available input devices"""
        if not self.pyaudio:
            self.initialize_audio()
        
        devices = []
        info = self.pyaudio.get_host_api_info_by_index(0)
        num_devices = info.get('deviceCount')
        
        for i in range(num_devices):
            device_info = self.pyaudio.get_device_info_by_host_api_device_index(0, i)
            if device_info.get('maxInputChannels') > 0:
                devices.append({
                    'id': i,
                    'name': device_info.get('name'),
                    'channels': device_info.get('maxInputChannels'),
                    'sample_rate': int(device_info.get('defaultSampleRate', 0))
                })
        
        return devices
    
    def start_recording(self, device_index: int) -> bool:
        """Start recording from specified device"""
        try:
            self.device_index = device_index
            
            # Open audio stream
            self.stream = self.pyaudio.open(
                format=self.config.format,
                channels=self.config.channels,
                rate=self.config.sample_rate,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=self.config.chunk_size
            )
            
            self.is_recording = True
            
            # Start recording thread
            self.recording_thread = threading.Thread(target=self._recording_loop, daemon=True)
            self.recording_thread.start()
            
            self.logger.info(f"Started recording from device {device_index}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start recording: {e}")
            return False
    
    def stop_recording(self):
        """Stop recording and cleanup"""
        self.is_recording = False
        
        if self.recording_thread:
            self.recording_thread.join(timeout=2.0)
        
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
            self.stream = None
        
        self.logger.info("Recording stopped")
    
    def _recording_loop(self):
        """Main recording loop"""
        while self.is_recording:
            try:
                # Read audio data
                data = self.stream.read(self.config.chunk_size, exception_on_overflow=False)
                
                # Convert to numpy array
                audio_data = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
                
                # Add to buffer
                with self.buffer_lock:
                    self.audio_buffer = np.concatenate([self.audio_buffer, audio_data])
                    
                    # Keep buffer size manageable (last 30 seconds)
                    max_buffer_size = self.config.sample_rate * 30
                    if len(self.audio_buffer) > max_buffer_size:
                        self.audio_buffer = self.audio_buffer[-max_buffer_size:]
                
                # Notify callbacks
                for callback in self.audio_callbacks:
                    try:
                        callback(audio_data)
                    except Exception as e:
                        self.logger.error(f"Audio callback error: {e}")
                        
            except Exception as e:
                self.logger.error(f"Recording loop error: {e}")
                break
    
    def get_audio_chunk(self, duration_seconds: float) -> Optional[np.ndarray]:
        """Get audio chunk of specified duration"""
        chunk_size = int(self.config.sample_rate * duration_seconds)
        
        with self.buffer_lock:
            if len(self.audio_buffer) >= chunk_size:
                chunk = self.audio_buffer[:chunk_size].copy()
                self.audio_buffer = self.audio_buffer[chunk_size:]
                return chunk
        
        return None
    
    def add_audio_callback(self, callback: Callable[[np.ndarray], None]):
        """Add audio data callback"""
        self.audio_callbacks.append(callback)
    
    def get_audio_level(self) -> float:
        """Get current audio level"""
        with self.buffer_lock:
            if len(self.audio_buffer) == 0:
                return 0.0
            
            # Calculate RMS of recent audio
            recent_samples = min(len(self.audio_buffer), self.config.sample_rate)
            recent_audio = self.audio_buffer[-recent_samples:]
            
            rms = np.sqrt(np.mean(recent_audio ** 2))
            
            # Normalize to 0-1 range
            return min(1.0, rms * 10)  # Adjust sensitivity as needed
    
    def cleanup(self):
        """Cleanup audio resources"""
        self.stop_recording()
        
        if self.pyaudio:
            self.pyaudio.terminate()
            self.pyaudio = None
        
        self.logger.info("Audio processor cleaned up")

# src/audite/core/vad.py
import webrtcvad
import numpy as np
import logging
from typing import Optional, List
from collections import deque

class VoiceActivityDetector:
    def __init__(self, aggressiveness: int = 3, sample_rate: int = 16000, frame_duration: int = 30):
        self.aggressiveness = aggressiveness
        self.sample_rate = sample_rate
        self.frame_duration = frame_duration
        
        # Initialize VAD
        self.vad = webrtcvad.Vad(aggressiveness)
        
        # Frame size calculation
        self.frame_size = int(sample_rate * frame_duration / 1000)
        self.bytes_per_frame = self.frame_size * 2  # 16-bit audio
        
        # Speech detection state
        self.speech_buffer = deque(maxlen=10)
        self.speech_threshold = 3  # Minimum consecutive speech frames
        
        self.logger = logging.getLogger(__name__)
        
    def is_speech_frame(self, audio_frame: bytes) -> bool:
        """Check if single frame contains speech"""
        try:
            # Ensure frame is correct size
            if len(audio_frame) != self.bytes_per_frame:
                return False
            
            return self.vad.is_speech(audio_frame, self.sample_rate)
        except Exception as e:
            self.logger.error(f"VAD error: {e}")
            return False
    
    def process_audio(self, audio_data: np.ndarray) -> bool:
        """Process audio data and return if speech is detected"""
        # Convert to bytes for VAD
        audio_bytes = (audio_data * 32768).astype(np.int16).tobytes()
        
        # Process in frames
        speech_frames = 0
        total_frames = 0
        
        for i in range(0, len(audio_bytes) - self.bytes_per_frame + 1, self.bytes_per_frame):
            frame = audio_bytes[i:i + self.bytes_per_frame]
            
            if self.is_speech_frame(frame):
                speech_frames += 1
            
            total_frames += 1
        
        # Update speech buffer
        speech_ratio = speech_frames / total_frames if total_frames > 0 else 0
        is_speech = speech_ratio > 0.3  # 30% speech threshold
        
        self.speech_buffer.append(is_speech)
        
        return self.has_continuous_speech()
    
    def has_continuous_speech(self) -> bool:
        """Check if there's continuous speech above threshold"""
        return sum(self.speech_buffer) >= self.speech_threshold
    
    def get_speech_ratio(self) -> float:
        """Get ratio of speech frames in recent buffer"""
        if not self.speech_buffer:
            return 0.0
        return sum(self.speech_buffer) / len(self.speech_buffer)
    
    def filter_speech_segments(self, audio_data: np.ndarray) -> List[np.ndarray]:
        """Filter audio data to return only speech segments"""
        audio_bytes = (audio_data * 32768).astype(np.int16).tobytes()
        
        speech_segments = []
        current_segment = []
        in_speech = False
        
        for i in range(0, len(audio_bytes) - self.bytes_per_frame + 1, self.bytes_per_frame):
            frame = audio_bytes[i:i + self.bytes_per_frame]
            is_speech = self.is_speech_frame(frame)
            
            if is_speech and not in_speech:
                # Start of speech segment
                in_speech = True
                current_segment = []
            elif not is_speech and in_speech:
                # End of speech segment
                in_speech = False
                if current_segment:
                    segment_bytes = b''.join(current_segment)
                    segment_audio = np.frombuffer(segment_bytes, dtype=np.int16).astype(np.float32) / 32768.0
                    speech_segments.append(segment_audio)
                current_segment = []
            
            if in_speech:
                current_segment.append(frame)
        
        # Handle case where audio ends during speech
        if in_speech and current_segment:
            segment_bytes = b''.join(current_segment)
            segment_audio = np.frombuffer(segment_bytes, dtype=np.int16).astype(np.float32) / 32768.0
            speech_segments.append(segment_audio)
        
        return speech_segments
    
    def update_aggressiveness(self, aggressiveness: int):
        """Update VAD aggressiveness"""
        if 0 <= aggressiveness <= 3:
            self.aggressiveness = aggressiveness
            self.vad = webrtcvad.Vad(aggressiveness)
            self.logger.info(f"VAD aggressiveness updated to {aggressiveness}")
    
    def get_status(self) -> Dict[str, Any]:
        """Get VAD status information"""
        return {
            'aggressiveness': self.aggressiveness,
            'sample_rate': self.sample_rate,
            'frame_duration': self.frame_duration,
            'speech_ratio': self.get_speech_ratio(),
            'is_speech_detected': self.has_continuous_speech(),
            'buffer_size': len(self.speech_buffer)
        }
```

---

## 2. Streaming Transcription

**Priority**: High | **Complexity**: High | **Time**: 20 minutes

**Create files**:
- `src/audite/core/streaming_transcriber.py`
- `src/audite/core/transcriber.py`

**Implementation**:
```python
# src/audite/core/streaming_transcriber.py
import torch
import whisper
import numpy as np
import threading
import queue
import time
import logging
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass

@dataclass
class TranscriptionResult:
    text: str
    confidence: float
    timestamp: float
    language: Optional[str] = None
    processing_time: float = 0.0

class StreamingTranscriber:
    def __init__(self, model_manager, config: Dict[str, Any]):
        self.model_manager = model_manager
        self.config = config
        
        # Streaming parameters
        self.chunk_duration = config.get('chunk_duration', 1.5)
        self.overlap_duration = config.get('overlap_duration', 0.3)
        self.sample_rate = config.get('sample_rate', 16000)
        
        # Audio processing
        self.audio_buffer = np.array([], dtype=np.float32)
        self.buffer_lock = threading.Lock()
        
        # Transcription queue
        self.transcription_queue = queue.Queue()
        self.result_callbacks = []
        
        # State
        self.is_transcribing = False
        self.transcription_thread = None
        
        # Performance tracking
        self.latency_history = []
        self.last_transcription_time = 0
        
        self.logger = logging.getLogger(__name__)
    
    def start_transcription(self, model_name: str = "base") -> bool:
        """Start streaming transcription"""
        try:
            # Load model
            if not self.model_manager.load_model(model_name):
                return False
            
            self.is_transcribing = True
            
            # Start transcription thread
            self.transcription_thread = threading.Thread(target=self._transcription_loop, daemon=True)
            self.transcription_thread.start()
            
            self.logger.info(f"Started streaming transcription with model {model_name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start transcription: {e}")
            return False
    
    def stop_transcription(self):
        """Stop streaming transcription"""
        self.is_transcribing = False
        
        if self.transcription_thread:
            self.transcription_thread.join(timeout=2.0)
        
        self.logger.info("Streaming transcription stopped")
    
    def add_audio_data(self, audio_data: np.ndarray):
        """Add audio data to buffer"""
        with self.buffer_lock:
            self.audio_buffer = np.concatenate([self.audio_buffer, audio_data])
            
            # Keep buffer size manageable
            max_buffer_size = self.sample_rate * 10  # 10 seconds
            if len(self.audio_buffer) > max_buffer_size:
                self.audio_buffer = self.audio_buffer[-max_buffer_size:]
    
    def _transcription_loop(self):
        """Main transcription loop"""
        while self.is_transcribing:
            try:
                # Get audio chunk for transcription
                chunk = self._get_transcription_chunk()
                
                if chunk is not None:
                    # Transcribe chunk
                    result = self._transcribe_chunk(chunk)
                    
                    if result and result.text.strip():
                        self._handle_transcription_result(result)
                
                time.sleep(0.1)  # Brief pause to prevent busy waiting
                
            except Exception as e:
                self.logger.error(f"Transcription loop error: {e}")
                time.sleep(0.5)
    
    def _get_transcription_chunk(self) -> Optional[np.ndarray]:
        """Get audio chunk for transcription"""
        chunk_size = int(self.sample_rate * self.chunk_duration)
        
        with self.buffer_lock:
            if len(self.audio_buffer) >= chunk_size:
                chunk = self.audio_buffer[:chunk_size].copy()
                
                # Keep overlap for next chunk
                overlap_size = int(self.sample_rate * self.overlap_duration)
                if len(self.audio_buffer) > chunk_size:
                    self.audio_buffer = self.audio_buffer[chunk_size - overlap_size:]
                else:
                    self.audio_buffer = np.array([], dtype=np.float32)
                
                return chunk
        
        return None
    
    def _transcribe_chunk(self, audio_chunk: np.ndarray) -> Optional[TranscriptionResult]:
        """Transcribe audio chunk"""
        start_time = time.time()
        
        try:
            # Get current model
            model = self.model_manager.current_model
            if model is None:
                return None
            
            # Prepare audio for Whisper
            audio_tensor = torch.from_numpy(audio_chunk).float()
            
            # Move to device
            if self.model_manager.device == "cuda":
                audio_tensor = audio_tensor.cuda()
            
            # Transcribe
            with torch.no_grad():
                result = model.transcribe(audio_tensor, language=None)
            
            processing_time = time.time() - start_time
            
            # Create result
            transcription_result = TranscriptionResult(
                text=result["text"].strip(),
                confidence=result.get("avg_logprob", 0.0),
                timestamp=time.time(),
                language=result.get("language"),
                processing_time=processing_time
            )
            
            # Update performance tracking
            self.latency_history.append(processing_time)
            if len(self.latency_history) > 100:
                self.latency_history.pop(0)
            
            return transcription_result
            
        except Exception as e:
            self.logger.error(f"Transcription error: {e}")
            return None
    
    def _handle_transcription_result(self, result: TranscriptionResult):
        """Handle transcription result"""
        # Add to queue
        self.transcription_queue.put(result)
        
        # Notify callbacks
        for callback in self.result_callbacks:
            try:
                callback(result)
            except Exception as e:
                self.logger.error(f"Transcription callback error: {e}")
        
        self.last_transcription_time = result.timestamp
    
    def get_results(self) -> List[TranscriptionResult]:
        """Get all pending transcription results"""
        results = []
        while not self.transcription_queue.empty():
            try:
                results.append(self.transcription_queue.get_nowait())
            except queue.Empty:
                break
        return results
    
    def add_result_callback(self, callback: Callable[[TranscriptionResult], None]):
        """Add transcription result callback"""
        self.result_callbacks.append(callback)
    
    def get_performance_stats(self) -> Dict[str, float]:
        """Get performance statistics"""
        if not self.latency_history:
            return {
                'avg_latency': 0.0,
                'min_latency': 0.0,
                'max_latency': 0.0,
                'p95_latency': 0.0
            }
        
        return {
            'avg_latency': np.mean(self.latency_history),
            'min_latency': np.min(self.latency_history),
            'max_latency': np.max(self.latency_history),
            'p95_latency': np.percentile(self.latency_history, 95)
        }
    
    def get_status(self) -> Dict[str, Any]:
        """Get transcription status"""
        return {
            'is_transcribing': self.is_transcribing,
            'model_name': self.model_manager.get_current_model(),
            'buffer_size': len(self.audio_buffer),
            'queue_size': self.transcription_queue.qsize(),
            'last_transcription': self.last_transcription_time,
            'performance': self.get_performance_stats()
        }
```

---

## Session Workflow

### Before Starting (15 minutes)
1. **Environment Setup**
   ```bash
   cd audite
   source .venv/bin/activate
   uv sync --dev
   ```

2. **Configuration Setup**
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

3. **Dependencies Check**
   ```bash
   uv run python -c "import pyaudio, whisper, torch; print('Dependencies OK')"
   ```

### Implementation (60 minutes)
1. **Audio Processing Core** (30 mins)
   - Implement AudioProcessor with device management
   - Create VoiceActivityDetector with webrtcvad
   - Add circular audio buffer implementation
   - Test with different audio devices

2. **Streaming Transcription** (20 mins)
   - Implement StreamingTranscriber with overlap handling
   - Add performance tracking and statistics
   - Integrate with ModelManager
   - Test transcription quality and latency

3. **Integration & Testing** (10 mins)
   - Integrate audio processing with transcription
   - Add error handling and recovery
   - Test end-to-end workflow
   - Verify performance targets

### Testing (30 minutes)
1. **Audio Processing Tests** (10 mins)
   - Test device detection and selection
   - Verify VAD accuracy with different audio
   - Test audio buffer management
   - Check audio level monitoring

2. **Streaming Tests** (10 mins)
   - Test transcription latency (< 2 seconds)
   - Verify overlap handling works correctly
   - Test with different audio qualities
   - Check memory usage stays within limits

3. **Integration Tests** (10 mins)
   - Test complete transcription pipeline
   - Verify error handling and recovery
   - Test with long audio sessions
   - Check performance under load

### Documentation (15 minutes)
1. Update AGENTS.md with new patterns
2. Document audio processing API
3. Create usage examples
4. Update README with Phase 1 features

---

## Success Criteria for Phase 1

- [ ] Audio device detection and selection works
- [ ] VAD reduces processing of silence by >50%
- [ ] Streaming transcription latency < 2 seconds
- [ ] Memory usage stays < 1GB during operation
- [ ] Error handling covers all failure scenarios
- [ ] Performance monitoring provides actionable metrics
- [ ] Integration with ModelManager works correctly
- [ ] All tests pass with >80% coverage

---

## Integration Checklist

### With Existing Components:
- [ ] AudioProcessor integrates with ModelManager
- [ ] StreamingTranscriber uses configuration system
- [ ] VAD settings are configurable
- [ ] Error handling follows established patterns

### Performance Targets:
- [ ] End-to-end latency < 2 seconds
- [ ] Memory usage < 1GB for base model
- [ ] CPU usage < 50% during transcription
- [ ] Audio processing overhead < 10%

This Phase 1 implementation provides the core transcription engine that forms the foundation for all subsequent Audite features.