# Phase 3: User Experience & Interface Guide

## Session 3 Implementation Checklist

### Overview
**Focus**: Usability, accessibility, and user interface improvements
**Prerequisites**: Phase 2 completion with streaming and performance optimizations
**Target**: Intuitive web interface with real-time capabilities

---

## 1. Web Interface Development

**Priority**: High | **Complexity**: High | **Time**: 25 minutes

**Dependencies**: `flask`, `flask-socketio`, `flask-cors`, `jinja2`

**Create files**:
- `src/web/app.py`
- `src/web/socketio_events.py`
- `templates/index.html`
- `templates/device_selection.html`
- `static/css/style.css`
- `static/js/app.js`

**Implementation**:
```python
# src/web/app.py
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
import json
import threading
import time
from typing import Dict, List, Any
import logging

class TranscriptionWebApp:
    def __init__(self, transcription_service, config_manager):
        self.app = Flask(__name__)
        self.app.config['SECRET_KEY'] = 'transcription-secret-key'
        
        # Initialize SocketIO for real-time communication
        self.socketio = SocketIO(self.app, cors_allowed_origins="*")
        
        self.transcription_service = transcription_service
        self.config_manager = config_manager
        self.logger = logging.getLogger(__name__)
        
        # Connected clients
        self.connected_clients = set()
        
        # Setup routes and socket events
        self._setup_routes()
        self._setup_socket_events()
    
    def _setup_routes(self):
        """Setup Flask routes"""
        
        @self.app.route('/')
        def index():
            """Main transcription interface"""
            return render_template('index.html')
        
        @self.app.route('/devices')
        def device_selection():
            """Device selection page"""
            return render_template('device_selection.html')
        
        @self.app.route('/api/devices')
        def get_devices():
            """Get available audio devices"""
            try:
                devices = self.transcription_service.get_audio_devices()
                return jsonify({'success': True, 'devices': devices})
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)})
        
        @self.app.route('/api/config')
        def get_config():
            """Get current configuration"""
            try:
                config = self.config_manager.get_config()
                return jsonify({'success': True, 'config': config})
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)})
        
        @self.app.route('/api/config', methods=['POST'])
        def update_config():
            """Update configuration"""
            try:
                new_config = request.json
                success = self.config_manager.update_config(new_config)
                return jsonify({'success': success})
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)})
        
        @self.app.route('/api/start', methods=['POST'])
        def start_transcription():
            """Start transcription session"""
            try:
                data = request.json
                device_id = data.get('device_id')
                config = data.get('config', {})
                
                success = self.transcription_service.start_session(device_id, config)
                return jsonify({'success': success})
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)})
        
        @self.app.route('/api/stop', methods=['POST'])
        def stop_transcription():
            """Stop transcription session"""
            try:
                success = self.transcription_service.stop_session()
                return jsonify({'success': success})
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)})
        
        @self.app.route('/api/status')
        def get_status():
            """Get current transcription status"""
            try:
                status = self.transcription_service.get_status()
                return jsonify({'success': True, 'status': status})
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)})
    
    def _setup_socket_events(self):
        """Setup SocketIO event handlers"""
        
        @self.socketio.on('connect')
        def handle_connect():
            """Handle client connection"""
            self.connected_clients.add(request.sid)
            self.logger.info(f"Client connected: {request.sid}")
            emit('connected', {'message': 'Connected to transcription service'})
        
        @self.socketio.on('disconnect')
        def handle_disconnect():
            """Handle client disconnection"""
            self.connected_clients.discard(request.sid)
            self.logger.info(f"Client disconnected: {request.sid}")
        
        @self.socketio.on('get_devices')
        def handle_get_devices():
            """Handle device list request"""
            try:
                devices = self.transcription_service.get_audio_devices()
                emit('devices_list', {'devices': devices})
            except Exception as e:
                emit('error', {'message': str(e)})
        
        @self.socketio.on('start_transcription')
        def handle_start_transcription(data):
            """Handle transcription start request"""
            try:
                device_id = data.get('device_id')
                config = data.get('config', {})
                
                success = self.transcription_service.start_session(device_id, config)
                if success:
                    emit('transcription_started', {'message': 'Transcription started'})
                else:
                    emit('error', {'message': 'Failed to start transcription'})
            except Exception as e:
                emit('error', {'message': str(e)})
        
        @self.socketio.on('stop_transcription')
        def handle_stop_transcription():
            """Handle transcription stop request"""
            try:
                success = self.transcription_service.stop_session()
                if success:
                    emit('transcription_stopped', {'message': 'Transcription stopped'})
                else:
                    emit('error', {'message': 'Failed to stop transcription'})
            except Exception as e:
                emit('error', {'message': str(e)})
    
    def broadcast_transcription(self, transcription_data: Dict[str, Any]):
        """Broadcast transcription to all connected clients"""
        self.socketio.emit('transcription', transcription_data)
    
    def broadcast_status(self, status_data: Dict[str, Any]):
        """Broadcast status update to all connected clients"""
        self.socketio.emit('status_update', status_data)
    
    def broadcast_error(self, error_message: str):
        """Broadcast error to all connected clients"""
        self.socketio.emit('error', {'message': error_message})
    
    def run(self, host='127.0.0.1', port=5000, debug=False):
        """Run the web application"""
        self.logger.info(f"Starting web server on {host}:{port}")
        self.socketio.run(self.app, host=host, port=port, debug=debug)

# src/web/socketio_events.py
from flask_socketio import emit
import time
import logging

class SocketIOEventHandler:
    def __init__(self, transcription_service, socketio):
        self.transcription_service = transcription_service
        self.socketio = socketio
        self.logger = logging.getLogger(__name__)
        
        # Register transcription callbacks
        self.transcription_service.add_transcription_callback(self._on_transcription)
        self.transcription_service.add_status_callback(self._on_status_update)
        self.transcription_service.add_error_callback(self._on_error)
    
    def _on_transcription(self, transcription_data: Dict):
        """Handle transcription callback"""
        try:
            # Add timestamp
            transcription_data['timestamp'] = time.time()
            
            # Broadcast to all clients
            self.socketio.emit('transcription', transcription_data)
            
        except Exception as e:
            self.logger.error(f"Error broadcasting transcription: {e}")
    
    def _on_status_update(self, status_data: Dict):
        """Handle status update callback"""
        try:
            self.socketio.emit('status_update', status_data)
        except Exception as e:
            self.logger.error(f"Error broadcasting status: {e}")
    
    def _on_error(self, error_message: str):
        """Handle error callback"""
        try:
            self.socketio.emit('error', {'message': error_message})
        except Exception as e:
            self.logger.error(f"Error broadcasting error: {e}")
```

**HTML Templates**:
```html
<!-- templates/index.html -->
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Audio Transcription</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="{{ url_for('static', filename='css/style.css') }}" rel="stylesheet">
</head>
<body>
    <div class="container-fluid">
        <div class="row">
            <!-- Control Panel -->
            <div class="col-md-3 bg-light p-3">
                <h4>Controls</h4>
                
                <div class="mb-3">
                    <label for="deviceSelect" class="form-label">Audio Device</label>
                    <select class="form-select" id="deviceSelect">
                        <option value="">Loading devices...</option>
                    </select>
                </div>
                
                <div class="mb-3">
                    <label for="modelSelect" class="form-label">Model</label>
                    <select class="form-select" id="modelSelect">
                        <option value="tiny">Tiny</option>
                        <option value="base" selected>Base</option>
                        <option value="small">Small</option>
                        <option value="medium">Medium</option>
                        <option value="large">Large</option>
                    </select>
                </div>
                
                <div class="mb-3">
                    <label for="languageSelect" class="form-label">Language</label>
                    <select class="form-select" id="languageSelect">
                        <option value="auto">Auto-detect</option>
                        <option value="en">English</option>
                        <option value="es">Spanish</option>
                        <option value="fr">French</option>
                        <option value="de">German</option>
                        <option value="zh">Chinese</option>
                    </select>
                </div>
                
                <div class="mb-3">
                    <div class="form-check">
                        <input class="form-check-input" type="checkbox" id="vadEnabled" checked>
                        <label class="form-check-label" for="vadEnabled">
                            Enable Voice Activity Detection
                        </label>
                    </div>
                </div>
                
                <div class="d-grid gap-2">
                    <button class="btn btn-success" id="startBtn">Start Transcription</button>
                    <button class="btn btn-danger" id="stopBtn" disabled>Stop Transcription</button>
                    <button class="btn btn-secondary" id="clearBtn">Clear Transcription</button>
                </div>
                
                <!-- Status Indicators -->
                <div class="mt-4">
                    <h6>Status</h6>
                    <div class="mb-2">
                        <small class="text-muted">Connection:</small>
                        <span class="badge bg-secondary" id="connectionStatus">Disconnected</span>
                    </div>
                    <div class="mb-2">
                        <small class="text-muted">Transcription:</small>
                        <span class="badge bg-secondary" id="transcriptionStatus">Stopped</span>
                    </div>
                    <div class="mb-2">
                        <small class="text-muted">Audio Level:</small>
                        <div class="progress" style="height: 10px;">
                            <div class="progress-bar" id="audioLevel" role="progressbar" style="width: 0%"></div>
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- Main Content -->
            <div class="col-md-9 p-3">
                <div class="row">
                    <div class="col-12">
                        <h4>Transcription</h4>
                        <div id="transcriptionContainer" class="transcription-container">
                            <div id="transcriptionText" class="transcription-text"></div>
                        </div>
                    </div>
                </div>
                
                <div class="row mt-4">
                    <div class="col-md-6">
                        <h6>Performance Metrics</h6>
                        <div class="metrics-container">
                            <div class="metric-item">
                                <small class="text-muted">Latency:</small>
                                <span id="latencyMetric">-- ms</span>
                            </div>
                            <div class="metric-item">
                                <small class="text-muted">Confidence:</small>
                                <span id="confidenceMetric">-- %</span>
                            </div>
                            <div class="metric-item">
                                <small class="text-muted">Memory:</small>
                                <span id="memoryMetric">-- MB</span>
                            </div>
                        </div>
                    </div>
                    
                    <div class="col-md-6">
                        <h6>Recent Transcriptions</h6>
                        <div id="recentTranscriptions" class="recent-transcriptions">
                            <div class="text-muted">No transcriptions yet</div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script src="https://cdn.socket.io/4.5.0/socket.io.min.js"></script>
    <script src="{{ url_for('static', filename='js/app.js') }}"></script>
</body>
</html>

<!-- static/css/style.css -->
.transcription-container {
    border: 1px solid #dee2e6;
    border-radius: 0.375rem;
    min-height: 400px;
    max-height: 600px;
    overflow-y: auto;
    padding: 1rem;
    background-color: #f8f9fa;
}

.transcription-text {
    font-family: 'Courier New', monospace;
    font-size: 14px;
    line-height: 1.6;
    white-space: pre-wrap;
    word-wrap: break-word;
}

.transcription-segment {
    margin-bottom: 0.5rem;
    padding: 0.25rem 0.5rem;
    border-radius: 0.25rem;
    background-color: white;
    border-left: 3px solid #007bff;
}

.transcription-segment:hover {
    background-color: #f0f6ff;
}

.metrics-container {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
}

.metric-item {
    display: flex;
    justify-content: space-between;
    padding: 0.25rem 0.5rem;
    background-color: #f8f9fa;
    border-radius: 0.25rem;
}

.recent-transcriptions {
    max-height: 200px;
    overflow-y: auto;
    border: 1px solid #dee2e6;
    border-radius: 0.375rem;
    padding: 0.5rem;
}

.recent-item {
    padding: 0.25rem 0;
    border-bottom: 1px solid #e9ecef;
    font-size: 0.875rem;
}

.recent-item:last-child {
    border-bottom: none;
}

.audio-level-high {
    background-color: #dc3545 !important;
}

.audio-level-medium {
    background-color: #ffc107 !important;
}

.audio-level-low {
    background-color: #198754 !important;
}

.status-indicator {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    display: inline-block;
    margin-right: 0.5rem;
}

.status-connected {
    background-color: #198754;
}

.status-disconnected {
    background-color: #dc3545;
}

.status-processing {
    background-color: #ffc107;
    animation: pulse 1.5s infinite;
}

@keyframes pulse {
    0% { opacity: 1; }
    50% { opacity: 0.5; }
    100% { opacity: 1; }
}
```

**JavaScript Client**:
```javascript
// static/js/app.js
class TranscriptionApp {
    constructor() {
        this.socket = null;
        this.isConnected = false;
        this.isTranscribing = false;
        this.transcriptionHistory = [];
        
        this.initializeSocket();
        this.initializeEventListeners();
        this.loadDevices();
    }
    
    initializeSocket() {
        this.socket = io();
        
        this.socket.on('connect', () => {
            this.isConnected = true;
            this.updateConnectionStatus('Connected');
            console.log('Connected to server');
        });
        
        this.socket.on('disconnect', () => {
            this.isConnected = false;
            this.updateConnectionStatus('Disconnected');
            console.log('Disconnected from server');
        });
        
        this.socket.on('devices_list', (data) => {
            this.populateDeviceSelect(data.devices);
        });
        
        this.socket.on('transcription', (data) => {
            this.handleTranscription(data);
        });
        
        this.socket.on('status_update', (data) => {
            this.handleStatusUpdate(data);
        });
        
        this.socket.on('error', (data) => {
            this.handleError(data.message);
        });
        
        this.socket.on('transcription_started', () => {
            this.onTranscriptionStarted();
        });
        
        this.socket.on('transcription_stopped', () => {
            this.onTranscriptionStopped();
        });
    }
    
    initializeEventListeners() {
        document.getElementById('startBtn').addEventListener('click', () => {
            this.startTranscription();
        });
        
        document.getElementById('stopBtn').addEventListener('click', () => {
            this.stopTranscription();
        });
        
        document.getElementById('clearBtn').addEventListener('click', () => {
            this.clearTranscription();
        });
        
        document.getElementById('deviceSelect').addEventListener('change', () => {
            this.onDeviceChange();
        });
    }
    
    loadDevices() {
        if (this.isConnected) {
            this.socket.emit('get_devices');
        }
    }
    
    populateDeviceSelect(devices) {
        const select = document.getElementById('deviceSelect');
        select.innerHTML = '';
        
        devices.forEach(device => {
            const option = document.createElement('option');
            option.value = device.id;
            option.textContent = device.name;
            select.appendChild(option);
        });
    }
    
    startTranscription() {
        if (!this.isConnected) {
            this.showError('Not connected to server');
            return;
        }
        
        const deviceId = document.getElementById('deviceSelect').value;
        if (!deviceId) {
            this.showError('Please select an audio device');
            return;
        }
        
        const config = {
            model: document.getElementById('modelSelect').value,
            language: document.getElementById('languageSelect').value,
            vad_enabled: document.getElementById('vadEnabled').checked
        };
        
        this.socket.emit('start_transcription', {
            device_id: parseInt(deviceId),
            config: config
        });
    }
    
    stopTranscription() {
        if (this.isConnected) {
            this.socket.emit('stop_transcription');
        }
    }
    
    clearTranscription() {
        document.getElementById('transcriptionText').innerHTML = '';
        this.transcriptionHistory = [];
        this.updateRecentTranscriptions();
    }
    
    handleTranscription(data) {
        const text = data.text;
        const confidence = data.confidence || 0;
        const timestamp = data.timestamp || Date.now();
        
        if (!text.trim()) return;
        
        // Add to transcription display
        this.addTranscriptionSegment(text, confidence, timestamp);
        
        // Add to history
        this.transcriptionHistory.unshift({
            text: text,
            confidence: confidence,
            timestamp: timestamp
        });
        
        // Keep only last 10 items
        if (this.transcriptionHistory.length > 10) {
            this.transcriptionHistory.pop();
        }
        
        this.updateRecentTranscriptions();
        this.updateMetrics(data);
    }
    
    addTranscriptionSegment(text, confidence, timestamp) {
        const container = document.getElementById('transcriptionText');
        const segment = document.createElement('div');
        segment.className = 'transcription-segment';
        
        const time = new Date(timestamp).toLocaleTimeString();
        const confidencePercent = Math.round(confidence * 100);
        
        segment.innerHTML = `
            <small class="text-muted">[${time}] (${confidencePercent}%)</small><br>
            ${text}
        `;
        
        container.appendChild(segment);
        container.scrollTop = container.scrollHeight;
    }
    
    updateRecentTranscriptions() {
        const container = document.getElementById('recentTranscriptions');
        
        if (this.transcriptionHistory.length === 0) {
            container.innerHTML = '<div class="text-muted">No transcriptions yet</div>';
            return;
        }
        
        container.innerHTML = '';
        this.transcriptionHistory.forEach(item => {
            const div = document.createElement('div');
            div.className = 'recent-item';
            
            const time = new Date(item.timestamp).toLocaleTimeString();
            const confidencePercent = Math.round(item.confidence * 100);
            
            div.innerHTML = `
                <small class="text-muted">[${time}] (${confidencePercent}%)</small><br>
                ${item.text.substring(0, 100)}${item.text.length > 100 ? '...' : ''}
            `;
            
            container.appendChild(div);
        });
    }
    
    updateMetrics(data) {
        if (data.latency) {
            document.getElementById('latencyMetric').textContent = 
                `${Math.round(data.latency * 1000)} ms`;
        }
        
        if (data.confidence) {
            document.getElementById('confidenceMetric').textContent = 
                `${Math.round(data.confidence * 100)} %`;
        }
        
        if (data.memory_usage) {
            document.getElementById('memoryMetric').textContent = 
                `${Math.round(data.memory_usage)} MB`;
        }
    }
    
    handleStatusUpdate(data) {
        if (data.audio_level !== undefined) {
            this.updateAudioLevel(data.audio_level);
        }
        
        if (data.memory_usage !== undefined) {
            document.getElementById('memoryMetric').textContent = 
                `${Math.round(data.memory_usage)} MB`;
        }
    }
    
    updateAudioLevel(level) {
        const progressBar = document.getElementById('audioLevel');
        const percentage = Math.round(level * 100);
        progressBar.style.width = `${percentage}%`;
        
        // Update color based on level
        progressBar.className = 'progress-bar';
        if (percentage > 80) {
            progressBar.classList.add('audio-level-high');
        } else if (percentage > 50) {
            progressBar.classList.add('audio-level-medium');
        } else {
            progressBar.classList.add('audio-level-low');
        }
    }
    
    updateConnectionStatus(status) {
        const element = document.getElementById('connectionStatus');
        element.textContent = status;
        
        element.className = 'badge';
        if (status === 'Connected') {
            element.classList.add('bg-success');
        } else {
            element.classList.add('bg-danger');
        }
    }
    
    updateTranscriptionStatus(status) {
        const element = document.getElementById('transcriptionStatus');
        element.textContent = status;
        
        element.className = 'badge';
        if (status === 'Transcribing') {
            element.classList.add('bg-success', 'status-processing');
        } else if (status === 'Stopped') {
            element.classList.add('bg-secondary');
        } else {
            element.classList.add('bg-warning');
        }
    }
    
    onTranscriptionStarted() {
        this.isTranscribing = true;
        document.getElementById('startBtn').disabled = true;
        document.getElementById('stopBtn').disabled = false;
        this.updateTranscriptionStatus('Transcribing');
    }
    
    onTranscriptionStopped() {
        this.isTranscribing = false;
        document.getElementById('startBtn').disabled = false;
        document.getElementById('stopBtn').disabled = true;
        this.updateTranscriptionStatus('Stopped');
    }
    
    onDeviceChange() {
        // Could trigger device-specific configuration
        console.log('Device changed');
    }
    
    handleError(message) {
        this.showError(message);
    }
    
    showError(message) {
        // Create toast notification
        const toast = document.createElement('div');
        toast.className = 'toast align-items-center text-white bg-danger border-0';
        toast.setAttribute('role', 'alert');
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">
                    ${message}
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        `;
        
        document.body.appendChild(toast);
        const bsToast = new bootstrap.Toast(toast);
        bsToast.show();
        
        // Remove after hidden
        toast.addEventListener('hidden.bs.toast', () => {
            document.body.removeChild(toast);
        });
    }
}

// Initialize app when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.transcriptionApp = new TranscriptionApp();
});
```

---

## 2. Progress Indicators

**Priority**: Medium | **Complexity**: Low | **Time**: 10 minutes

**Create files**:
- `src/ui/progress_indicators.py`
- `src/ui/audio_level_meter.py`

**Implementation**:
```python
# src/ui/progress_indicators.py
import time
import threading
import logging
from typing import Dict, Any, Callable, Optional
from dataclasses import dataclass
from enum import Enum

class IndicatorType(Enum):
    AUDIO_LEVEL = "audio_level"
    TRANSCRIPTION_CONFIDENCE = "transcription_confidence"
    PROCESSING_STATUS = "processing_status"
    MEMORY_USAGE = "memory_usage"
    LATENCY = "latency"

@dataclass
class IndicatorValue:
    value: float
    timestamp: float
    metadata: Optional[Dict[str, Any]] = None

class ProgressIndicator:
    def __init__(self, indicator_type: IndicatorType, min_value: float = 0.0, max_value: float = 100.0):
        self.type = indicator_type
        self.min_value = min_value
        self.max_value = max_value
        self.current_value = IndicatorValue(0.0, time.time())
        self.history = []
        self.max_history = 100
        self.callbacks = []
        self.lock = threading.Lock()
        
    def update_value(self, value: float, metadata: Optional[Dict] = None):
        """Update indicator value"""
        with self.lock:
            # Normalize value
            normalized_value = max(self.min_value, min(self.max_value, value))
            
            self.current_value = IndicatorValue(
                value=normalized_value,
                timestamp=time.time(),
                metadata=metadata or {}
            )
            
            # Add to history
            self.history.append(self.current_value)
            if len(self.history) > self.max_history:
                self.history.pop(0)
            
            # Notify callbacks
            for callback in self.callbacks:
                try:
                    callback(self.current_value)
                except Exception as e:
                    logging.error(f"Indicator callback error: {e}")
    
    def add_callback(self, callback: Callable[[IndicatorValue], None]):
        """Add value change callback"""
        self.callbacks.append(callback)
    
    def get_current_value(self) -> IndicatorValue:
        """Get current indicator value"""
        with self.lock:
            return self.current_value
    
    def get_history(self, count: int = 10) -> list:
        """Get recent history"""
        with self.lock:
            return self.history[-count:] if count > 0 else self.history.copy()
    
    def get_average(self, duration_seconds: float = 10.0) -> float:
        """Get average value over duration"""
        with self.lock:
            cutoff_time = time.time() - duration_seconds
            recent_values = [
                v.value for v in self.history 
                if v.timestamp >= cutoff_time
            ]
            
            return sum(recent_values) / len(recent_values) if recent_values else 0.0

class ProgressIndicatorManager:
    def __init__(self):
        self.indicators = {}
        self.lock = threading.Lock()
        self.logger = logging.getLogger(__name__)
        
        # Initialize default indicators
        self._initialize_default_indicators()
    
    def _initialize_default_indicators(self):
        """Initialize default progress indicators"""
        self.add_indicator(IndicatorType.AUDIO_LEVEL, 0.0, 1.0)
        self.add_indicator(IndicatorType.TRANSCRIPTION_CONFIDENCE, 0.0, 1.0)
        self.add_indicator(IndicatorType.PROCESSING_STATUS, 0.0, 1.0)
        self.add_indicator(IndicatorType.MEMORY_USAGE, 0.0, 2048.0)  # MB
        self.add_indicator(IndicatorType.LATENCY, 0.0, 10.0)  # seconds
    
    def add_indicator(self, indicator_type: IndicatorType, min_value: float = 0.0, max_value: float = 100.0):
        """Add new indicator"""
        with self.lock:
            self.indicators[indicator_type] = ProgressIndicator(indicator_type, min_value, max_value)
    
    def update_indicator(self, indicator_type: IndicatorType, value: float, metadata: Optional[Dict] = None):
        """Update indicator value"""
        with self.lock:
            if indicator_type in self.indicators:
                self.indicators[indicator_type].update_value(value, metadata)
            else:
                self.logger.warning(f"Unknown indicator type: {indicator_type}")
    
    def get_indicator(self, indicator_type: IndicatorType) -> Optional[ProgressIndicator]:
        """Get indicator by type"""
        with self.lock:
            return self.indicators.get(indicator_type)
    
    def get_all_values(self) -> Dict[str, IndicatorValue]:
        """Get all current indicator values"""
        with self.lock:
            return {
                indicator_type.value: indicator.get_current_value()
                for indicator_type, indicator in self.indicators.items()
            }
    
    def get_status_summary(self) -> Dict[str, Any]:
        """Get status summary for UI"""
        values = self.get_all_values()
        
        summary = {}
        
        # Audio level status
        if IndicatorType.AUDIO_LEVEL.value in values:
            audio_level = values[IndicatorType.AUDIO_LEVEL.value].value
            summary['audio_status'] = self._get_audio_status(audio_level)
        
        # Processing status
        if IndicatorType.PROCESSING_STATUS.value in values:
            processing = values[IndicatorType.PROCESSING_STATUS.value].value
            summary['processing_status'] = self._get_processing_status(processing)
        
        # Memory status
        if IndicatorType.MEMORY_USAGE.value in values:
            memory = values[IndicatorType.MEMORY_USAGE.value].value
            summary['memory_status'] = self._get_memory_status(memory)
        
        # Latency status
        if IndicatorType.LATENCY.value in values:
            latency = values[IndicatorType.LATENCY.value].value
            summary['latency_status'] = self._get_latency_status(latency)
        
        return summary
    
    def _get_audio_status(self, level: float) -> str:
        """Get audio level status"""
        if level > 0.8:
            return "high"
        elif level > 0.5:
            return "medium"
        elif level > 0.1:
            return "low"
        else:
            return "silent"
    
    def _get_processing_status(self, status: float) -> str:
        """Get processing status"""
        if status > 0.8:
            return "active"
        elif status > 0.3:
            return "idle"
        else:
            return "stopped"
    
    def _get_memory_status(self, memory_mb: float) -> str:
        """Get memory usage status"""
        if memory_mb > 1500:
            return "critical"
        elif memory_mb > 1000:
            return "high"
        elif memory_mb > 500:
            return "medium"
        else:
            return "normal"
    
    def _get_latency_status(self, latency: float) -> str:
        """Get latency status"""
        if latency > 5.0:
            return "poor"
        elif latency > 2.0:
            return "fair"
        elif latency > 1.0:
            return "good"
        else:
            return "excellent"

# src/ui/audio_level_meter.py
import numpy as np
import threading
import time
import logging
from typing import Callable, Optional

class AudioLevelMeter:
    def __init__(self, sample_rate: int = 16000, window_size: int = 1024, update_interval: float = 0.1):
        self.sample_rate = sample_rate
        self.window_size = window_size
        self.update_interval = update_interval
        
        self.audio_buffer = np.zeros(window_size * 10)  # 10 windows buffer
        self.write_pos = 0
        self.current_level = 0.0
        self.peak_level = 0.0
        
        self.callbacks = []
        self.is_monitoring = False
        self.monitor_thread = None
        self.lock = threading.Lock()
        
        self.logger = logging.getLogger(__name__)
    
    def add_audio_data(self, audio_data: np.ndarray):
        """Add audio data to buffer"""
        with self.lock:
            data_len = len(audio_data)
            end_pos = self.write_pos + data_len
            
            # Handle wrap-around
            if end_pos <= len(self.audio_buffer):
                self.audio_buffer[self.write_pos:end_pos] = audio_data
            else:
                split_pos = len(self.audio_buffer) - self.write_pos
                self.audio_buffer[self.write_pos:] = audio_data[:split_pos]
                self.audio_buffer[:end_pos - len(self.audio_buffer)] = audio_data[split_pos:]
            
            self.write_pos = end_pos % len(self.audio_buffer)
    
    def start_monitoring(self):
        """Start audio level monitoring"""
        if self.is_monitoring:
            return
        
        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self.monitor_thread.start()
        self.logger.info("Audio level monitoring started")
    
    def stop_monitoring(self):
        """Stop audio level monitoring"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=1.0)
        self.logger.info("Audio level monitoring stopped")
    
    def _monitoring_loop(self):
        """Main monitoring loop"""
        while self.is_monitoring:
            try:
                level = self._calculate_audio_level()
                self._update_level(level)
                time.sleep(self.update_interval)
            except Exception as e:
                self.logger.error(f"Audio level monitoring error: {e}")
                time.sleep(0.5)
    
    def _calculate_audio_level(self) -> float:
        """Calculate current audio level"""
        with self.lock:
            # Get recent audio data
            recent_data = self._get_recent_audio(self.window_size)
        
        if len(recent_data) == 0:
            return 0.0
        
        # Calculate RMS (Root Mean Square)
        rms = np.sqrt(np.mean(recent_data ** 2))
        
        # Convert to dB and normalize to 0-1
        if rms > 0:
            db = 20 * np.log10(rms)
            # Normalize dB range (-60 to 0) to 0-1
            normalized = max(0, (db + 60) / 60)
        else:
            normalized = 0.0
        
        return min(1.0, normalized)
    
    def _get_recent_audio(self, num_samples: int) -> np.ndarray:
        """Get recent audio samples"""
        buffer_len = len(self.audio_buffer)
        start_pos = (self.write_pos - num_samples) % buffer_len
        
        if start_pos + num_samples <= buffer_len:
            return self.audio_buffer[start_pos:start_pos + num_samples]
        else:
            split_pos = buffer_len - start_pos
            return np.concatenate([
                self.audio_buffer[start_pos:],
                self.audio_buffer[:num_samples - split_pos]
            ])
    
    def _update_level(self, level: float):
        """Update current level and notify callbacks"""
        self.current_level = level
        self.peak_level = max(self.peak_level, level)
        
        # Notify callbacks
        for callback in self.callbacks:
            try:
                callback(level, self.peak_level)
            except Exception as e:
                self.logger.error(f"Audio level callback error: {e}")
    
    def add_callback(self, callback: Callable[[float, float], None]):
        """Add level change callback"""
        self.callbacks.append(callback)
    
    def get_current_level(self) -> float:
        """Get current audio level"""
        return self.current_level
    
    def get_peak_level(self) -> float:
        """Get peak audio level"""
        return self.peak_level
    
    def reset_peak(self):
        """Reset peak level"""
        self.peak_level = self.current_level
    
    def get_level_category(self) -> str:
        """Get level category for UI"""
        level = self.current_level
        if level > 0.8:
            return "high"
        elif level > 0.5:
            return "medium"
        elif level > 0.1:
            return "low"
        else:
            return "silent"
```

---

## 3. Hotword Detection

**Priority**: Medium | **Complexity**: Medium | **Time**: 15 minutes

**Dependencies**: `pvporcupine` (requires Picovoice account)

**Create files**:
- `src/hotword/hotword_detector.py`
- `src/hotword/wake_word_manager.py`

**Implementation**:
```python
# src/hotword/hotword_detector.py
import pvporcupine
import struct
import numpy as np
import threading
import logging
from typing import List, Optional, Callable
from pathlib import Path

class HotwordDetector:
    def __init__(self, access_key: str, keywords: List[str], sensitivities: List[float] = None):
        self.access_key = access_key
        self.keywords = keywords
        self.sensitivities = sensitivities or [0.5] * len(keywords)
        
        self.porcupine = None
        self.is_initialized = False
        self.callbacks = []
        self.lock = threading.Lock()
        
        self.logger = logging.getLogger(__name__)
        
        # Audio format for Porcupine
        self.sample_rate = 16000
        self.frame_length = 512
        
        self._initialize()
    
    def _initialize(self):
        """Initialize Porcupine"""
        try:
            self.porcupine = pvporcupine.create(
                access_key=self.access_key,
                keywords=self.keywords,
                sensitivities=self.sensitivities
            )
            self.is_initialized = True
            self.logger.info(f"Hotword detector initialized with keywords: {self.keywords}")
        except Exception as e:
            self.logger.error(f"Failed to initialize hotword detector: {e}")
            self.is_initialized = False
    
    def process_audio_frame(self, audio_frame: np.ndarray) -> Optional[int]:
        """Process audio frame and return keyword index if detected"""
        if not self.is_initialized or self.porcupine is None:
            return None
        
        try:
            # Convert audio frame to Porcupine format
            if len(audio_frame) != self.frame_length:
                return None
            
            # Convert to 16-bit PCM
            pcm = struct.pack("h" * len(audio_frame), *audio_frame.astype(np.int16))
            
            # Process frame
            result = self.porcupine.process(pcm)
            
            if result >= 0:
                self.logger.info(f"Hotword detected: {self.keywords[result]}")
                self._notify_callbacks(result, self.keywords[result])
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error processing audio frame: {e}")
            return None
    
    def add_callback(self, callback: Callable[[int, str], None]):
        """Add hotword detection callback"""
        with self.lock:
            self.callbacks.append(callback)
    
    def _notify_callbacks(self, keyword_index: int, keyword: str):
        """Notify all callbacks of hotword detection"""
        with self.lock:
            for callback in self.callbacks:
                try:
                    callback(keyword_index, keyword)
                except Exception as e:
                    self.logger.error(f"Hotword callback error: {e}")
    
    def get_keywords(self) -> List[str]:
        """Get list of keywords"""
        return self.keywords.copy()
    
    def update_sensitivities(self, sensitivities: List[float]):
        """Update keyword sensitivities"""
        if len(sensitivities) != len(self.keywords):
            self.logger.error("Sensitivities length must match keywords length")
            return
        
        self.sensitivities = sensitivities
        self._reinitialize()
    
    def _reinitialize(self):
        """Reinitialize with new settings"""
        try:
            if self.porcupine:
                self.porcupine.delete()
            
            self.porcupine = pvporcupine.create(
                access_key=self.access_key,
                keywords=self.keywords,
                sensitivities=self.sensitivities
            )
            self.logger.info("Hotword detector reinitialized with new sensitivities")
        except Exception as e:
            self.logger.error(f"Failed to reinitialize hotword detector: {e}")
    
    def cleanup(self):
        """Cleanup resources"""
        if self.porcupine:
            self.porcupine.delete()
            self.porcupine = None
        self.is_initialized = False
        self.logger.info("Hotword detector cleaned up")

# src/hotword/wake_word_manager.py
import threading
import time
import logging
from typing import Dict, List, Optional, Callable
from enum import Enum

class WakeWordAction(Enum):
    START_TRANSCRIPTION = "start_transcription"
    STOP_TRANSCRIPTION = "stop_transcription"
    SAVE_TRANSCRIPTION = "save_transcription"
    CLEAR_TRANSCRIPTION = "clear_transcription"
    CUSTOM = "custom"

class WakeWordManager:
    def __init__(self, hotword_detector, transcription_service):
        self.detector = hotword_detector
        self.transcription_service = transcription_service
        
        self.action_mappings = {}
        self.custom_actions = {}
        self.is_active = False
        self.cooldown_period = 2.0  # seconds
        self.last_detection_time = 0
        
        self.logger = logging.getLogger(__name__)
        
        # Setup default mappings
        self._setup_default_mappings()
        
        # Register callback with detector
        self.detector.add_callback(self._on_hotword_detected)
    
    def _setup_default_mappings(self):
        """Setup default wake word to action mappings"""
        self.action_mappings = {
            "hey computer": WakeWordAction.START_TRANSCRIPTION,
            "stop listening": WakeWordAction.STOP_TRANSCRIPTION,
            "save that": WakeWordAction.SAVE_TRANSCRIPTION,
            "clear screen": WakeWordAction.CLEAR_TRANSCRIPTION
        }
    
    def add_wake_word(self, keyword: str, action: WakeWordAction, custom_handler: Optional[Callable] = None):
        """Add new wake word with action"""
        self.action_mappings[keyword] = action
        if action == WakeWordAction.CUSTOM and custom_handler:
            self.custom_actions[keyword] = custom_handler
        
        self.logger.info(f"Added wake word: '{keyword}' -> {action.value}")
    
    def remove_wake_word(self, keyword: str):
        """Remove wake word"""
        if keyword in self.action_mappings:
            del self.action_mappings[keyword]
        if keyword in self.custom_actions:
            del self.custom_actions[keyword]
        
        self.logger.info(f"Removed wake word: '{keyword}'")
    
    def start_listening(self):
        """Start wake word detection"""
        self.is_active = True
        self.logger.info("Wake word detection started")
    
    def stop_listening(self):
        """Stop wake word detection"""
        self.is_active = False
        self.logger.info("Wake word detection stopped")
    
    def _on_hotword_detected(self, keyword_index: int, keyword: str):
        """Handle hotword detection"""
        if not self.is_active:
            return
        
        current_time = time.time()
        
        # Check cooldown period
        if current_time - self.last_detection_time < self.cooldown_period:
            return
        
        self.last_detection_time = current_time
        
        # Get action for keyword
        action = self.action_mappings.get(keyword)
        if not action:
            self.logger.warning(f"No action mapped for keyword: '{keyword}'")
            return
        
        self.logger.info(f"Executing action: {action.value} for keyword: '{keyword}'")
        
        # Execute action
        try:
            self._execute_action(action, keyword)
        except Exception as e:
            self.logger.error(f"Error executing action {action.value}: {e}")
    
    def _execute_action(self, action: WakeWordAction, keyword: str):
        """Execute wake word action"""
        if action == WakeWordAction.START_TRANSCRIPTION:
            self.transcription_service.start_session()
        
        elif action == WakeWordAction.STOP_TRANSCRIPTION:
            self.transcription_service.stop_session()
        
        elif action == WakeWordAction.SAVE_TRANSCRIPTION:
            self.transcription_service.save_transcription()
        
        elif action == WakeWordAction.CLEAR_TRANSCRIPTION:
            self.transcription_service.clear_transcription()
        
        elif action == WakeWordAction.CUSTOM:
            custom_handler = self.custom_actions.get(keyword)
            if custom_handler:
                custom_handler(keyword)
    
    def get_active_keywords(self) -> List[str]:
        """Get list of active keywords"""
        return list(self.action_mappings.keys())
    
    def get_action_mappings(self) -> Dict[str, str]:
        """Get keyword to action mappings"""
        return {
            keyword: action.value 
            for keyword, action in self.action_mappings.items()
        }
    
    def set_cooldown_period(self, seconds: float):
        """Set cooldown period between detections"""
        self.cooldown_period = max(0.1, seconds)  # Minimum 100ms
        self.logger.info(f"Cooldown period set to {self.cooldown_period} seconds")
    
    def is_in_cooldown(self) -> bool:
        """Check if currently in cooldown period"""
        return time.time() - self.last_detection_time < self.cooldown_period
```

---

## 4. Multiple Output Formats

**Priority**: Medium | **Complexity**: Low | **Time**: 10 minutes

**Create files**:
- `src/output/formatters.py`
- `src/output/export_manager.py`

**Implementation**:
```python
# src/output/formatters.py
import json
import time
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict

@dataclass
class TranscriptionSegment:
    text: str
    start_time: float
    end_time: float
    confidence: float
    speaker_id: Optional[int] = None
    language: Optional[str] = None

class OutputFormatter:
    def __init__(self):
        self.segments = []
    
    def add_segment(self, segment: TranscriptionSegment):
        """Add transcription segment"""
        self.segments.append(segment)
    
    def clear_segments(self):
        """Clear all segments"""
        self.segments.clear()
    
    def get_segments(self) -> List[TranscriptionSegment]:
        """Get all segments"""
        return self.segments.copy()

class JSONFormatter(OutputFormatter):
    def format_output(self, include_metadata: bool = True) -> str:
        """Format as JSON"""
        data = {
            "transcriptions": [asdict(segment) for segment in self.segments]
        }
        
        if include_metadata:
            data.update({
                "metadata": {
                    "total_segments": len(self.segments),
                    "total_duration": self._calculate_total_duration(),
                    "average_confidence": self._calculate_average_confidence(),
                    "export_timestamp": datetime.now().isoformat(),
                    "format_version": "1.0"
                }
            })
        
        return json.dumps(data, indent=2)
    
    def _calculate_total_duration(self) -> float:
        """Calculate total duration of all segments"""
        if not self.segments:
            return 0.0
        
        return max(segment.end_time for segment in self.segments) - \
               min(segment.start_time for segment in self.segments)
    
    def _calculate_average_confidence(self) -> float:
        """Calculate average confidence"""
        if not self.segments:
            return 0.0
        
        return sum(segment.confidence for segment in self.segments) / len(self.segments)

class PlainTextFormatter(OutputFormatter):
    def format_output(self, include_timestamps: bool = False, include_confidence: bool = False) -> str:
        """Format as plain text"""
        lines = []
        
        for segment in self.segments:
            line_parts = []
            
            if include_timestamps:
                start_time = self._format_timestamp(segment.start_time)
                line_parts.append(f"[{start_time}]")
            
            line_parts.append(segment.text)
            
            if include_confidence:
                confidence_percent = int(segment.confidence * 100)
                line_parts.append(f"({confidence_percent}%)")
            
            lines.append(" ".join(line_parts))
        
        return "\n".join(lines)
    
    def _format_timestamp(self, seconds: float) -> str:
        """Format timestamp as HH:MM:SS"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

class SRTFormatter(OutputFormatter):
    def format_output(self) -> str:
        """Format as SRT subtitles"""
        srt_content = []
        
        for i, segment in enumerate(self.segments, 1):
            start_time = self._format_srt_time(segment.start_time)
            end_time = self._format_srt_time(segment.end_time)
            
            srt_content.append(f"{i}")
            srt_content.append(f"{start_time} --> {end_time}")
            srt_content.append(segment.text)
            srt_content.append("")  # Empty line between segments
        
        return "\n".join(srt_content)
    
    def _format_srt_time(self, seconds: float) -> str:
        """Format time as SRT timestamp (HH:MM:SS,mmm)"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        milliseconds = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"

class VTTFormatter(OutputFormatter):
    def format_output(self) -> str:
        """Format as WebVTT subtitles"""
        vtt_content = ["WEBVTT", ""]
        
        for segment in self.segments:
            start_time = self._format_vtt_time(segment.start_time)
            end_time = self._format_vtt_time(segment.end_time)
            
            vtt_content.append(f"{start_time} --> {end_time}")
            vtt_content.append(segment.text)
            vtt_content.append("")  # Empty line between segments
        
        return "\n".join(vtt_content)
    
    def _format_vtt_time(self, seconds: float) -> str:
        """Format time as VTT timestamp (HH:MM:SS.mmm)"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        milliseconds = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{milliseconds:03d}"

class CSVFormatter(OutputFormatter):
    def format_output(self) -> str:
        """Format as CSV"""
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Start Time', 'End Time', 'Text', 'Confidence', 'Speaker ID', 'Language'])
        
        # Write segments
        for segment in self.segments:
            writer.writerow([
                f"{segment.start_time:.3f}",
                f"{segment.end_time:.3f}",
                segment.text,
                f"{segment.confidence:.3f}",
                segment.speaker_id or '',
                segment.language or ''
            ])
        
        return output.getvalue()

# src/output/export_manager.py
import os
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
import logging

class ExportManager:
    def __init__(self, output_dir: str = "exports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        self.formatters = {
            'json': JSONFormatter(),
            'txt': PlainTextFormatter(),
            'srt': SRTFormatter(),
            'vtt': VTTFormatter(),
            'csv': CSVFormatter()
        }
        
        self.logger = logging.getLogger(__name__)
    
    def export_transcription(self, 
                          segments: List[TranscriptionSegment],
                          format_type: str,
                          filename: Optional[str] = None,
                          **format_options) -> str:
        """Export transcription to specified format"""
        if format_type not in self.formatters:
            raise ValueError(f"Unsupported format: {format_type}")
        
        # Generate filename if not provided
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"transcription_{timestamp}.{format_type}"
        
        # Ensure filename has correct extension
        if not filename.endswith(f".{format_type}"):
            filename = f"{filename}.{format_type}"
        
        # Get formatter and add segments
        formatter = self.formatters[format_type]
        formatter.clear_segments()
        for segment in segments:
            formatter.add_segment(segment)
        
        # Format output
        try:
            if format_type == 'json':
                content = formatter.format_output(**format_options)
            elif format_type == 'txt':
                content = formatter.format_output(**format_options)
            else:
                content = formatter.format_output()
            
            # Write to file
            output_path = self.output_dir / filename
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            self.logger.info(f"Exported transcription to {output_path}")
            return str(output_path)
            
        except Exception as e:
            self.logger.error(f"Failed to export transcription: {e}")
            raise
    
    def export_multiple_formats(self,
                             segments: List[TranscriptionSegment],
                             formats: List[str],
                             base_filename: Optional[str] = None,
                             **format_options) -> Dict[str, str]:
        """Export transcription to multiple formats"""
        results = {}
        
        for format_type in formats:
            try:
                # Generate format-specific filename
                if base_filename:
                    filename = f"{base_filename}.{format_type}"
                else:
                    filename = None
                
                output_path = self.export_transcription(
                    segments, format_type, filename, **format_options
                )
                results[format_type] = output_path
                
            except Exception as e:
                self.logger.error(f"Failed to export {format_type}: {e}")
                results[format_type] = None
        
        return results
    
    def get_available_formats(self) -> List[str]:
        """Get list of available export formats"""
        return list(self.formatters.keys())
    
    def get_format_description(self, format_type: str) -> str:
        """Get description of export format"""
        descriptions = {
            'json': 'JSON format with metadata and timestamps',
            'txt': 'Plain text format with optional timestamps',
            'srt': 'SubRip subtitle format for video players',
            'vtt': 'WebVTT subtitle format for web browsers',
            'csv': 'CSV format for spreadsheet applications'
        }
        return descriptions.get(format_type, 'Unknown format')
    
    def list_exports(self) -> List[Dict[str, Any]]:
        """List all exported files"""
        exports = []
        
        for file_path in self.output_dir.glob("*"):
            if file_path.is_file():
                stat = file_path.stat()
                exports.append({
                    'filename': file_path.name,
                    'path': str(file_path),
                    'size': stat.st_size,
                    'created': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                    'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    'format': file_path.suffix[1:] if file_path.suffix else 'unknown'
                })
        
        return sorted(exports, key=lambda x: x['modified'], reverse=True)
    
    def delete_export(self, filename: str) -> bool:
        """Delete exported file"""
        try:
            file_path = self.output_dir / filename
            if file_path.exists() and file_path.is_file():
                file_path.unlink()
                self.logger.info(f"Deleted export: {filename}")
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to delete export {filename}: {e}")
            return False
    
    def cleanup_old_exports(self, days: int = 30) -> int:
        """Clean up exports older than specified days"""
        import time
        
        cutoff_time = time.time() - (days * 24 * 60 * 60)
        deleted_count = 0
        
        for file_path in self.output_dir.glob("*"):
            if file_path.is_file() and file_path.stat().st_mtime < cutoff_time:
                try:
                    file_path.unlink()
                    deleted_count += 1
                except Exception as e:
                    self.logger.error(f"Failed to delete old export {file_path.name}: {e}")
        
        self.logger.info(f"Cleaned up {deleted_count} old exports")
        return deleted_count
```

---

## Session Workflow

### Before Starting (15 minutes)
1. Review Phase 2 implementation and performance metrics
2. Install new dependencies: `pip install flask flask-socketio flask-cors pvporcupine`
3. Create web application directory structure
4. Set up Picovoice account for hotword detection

### Implementation (60 minutes)
1. **Web Interface** (25 mins)
   - Create Flask application with SocketIO
   - Build responsive HTML interface
   - Implement real-time communication
   - Add device selection and configuration

2. **Progress Indicators** (10 mins)
   - Implement progress indicator system
   - Create audio level meter
   - Add status monitoring
   - Integrate with web interface

3. **Hotword Detection** (15 mins)
   - Set up Porcupine integration
   - Implement wake word manager
   - Add custom action support
   - Test with different wake words

4. **Output Formats** (10 mins)
   - Create multiple formatters
   - Implement export manager
   - Add web interface for exports
   - Test all output formats

### Testing (30 minutes)
1. **Web Interface Testing** (10 mins)
   - Test device selection and configuration
   - Verify real-time transcription display
   - Test WebSocket connection stability
   - Check responsive design

2. **Progress Indicators** (10 mins)
   - Test audio level monitoring
   - Verify status updates
   - Test performance metrics display
   - Check indicator accuracy

3. **Hotword Detection** (5 mins)
   - Test wake word recognition
   - Verify action execution
   - Test cooldown periods
   - Check custom actions

4. **Output Formats** (5 mins)
   - Test all export formats
   - Verify file generation
   - Test multiple format export
   - Check export quality

### Documentation (15 minutes)
1. Update AGENTS.md with web development patterns
2. Document web interface usage
3. Update README with new features
4. Create hotword setup guide

---

## Success Criteria for Phase 3

- [ ] Web interface loads and functions correctly
- [ ] Real-time transcription displays via WebSocket
- [ ] Audio level monitoring works accurately
- [ ] Hotword detection triggers actions reliably
- [ ] All output formats generate correctly
- [ ] Interface is responsive and user-friendly
- [ ] WebSocket connections remain stable
- [ ] Export functionality works for all formats

---

## Integration Checklist

### With Previous Phases:
- [ ] Web interface uses Phase 2 streaming
- [ ] Progress indicators integrate with performance monitoring
- [ ] Configuration system supports web interface settings
- [ ] Error handling covers web interface scenarios

### Security Considerations:
- [ ] Input validation for web forms
- [ ] WebSocket connection security
- [ ] File upload/download restrictions
- [ ] Access control for sensitive features

This comprehensive Phase 3 implementation will provide a professional web interface with real-time capabilities, making the transcription system accessible and user-friendly.