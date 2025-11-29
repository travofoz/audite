# Audite Phase 2: Web Interface & API

## Session 2 Implementation Guide

### Overview
**Focus**: User-friendly web interface with real-time capabilities
**Prerequisites**: Phase 1 core transcription engine completed
**Target**: Professional web interface with WebSocket communication

---

## 1. Web Application Framework

**Priority**: High | **Complexity**: High | **Time**: 25 minutes

**Dependencies**: `flask`, `flask-socketio`, `flask-cors`, `jinja2`

**Create files**:
- `src/audite/web/app.py`
- `src/audite/web/routes.py`
- `src/audite/web/socketio_events.py`
- `templates/base.html`
- `templates/index.html`
- `static/css/audite.css`
- `static/js/audite.js`

**Implementation**:
```python
# src/audite/web/app.py
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import logging
from typing import Dict, Any, Optional

from ..core.config import ConfigManager
from ..core.transcriber import TranscriptionService
from ..models.model_manager import ModelManager

class AuditeWebApp:
    def __init__(self, config_manager: ConfigManager):
        self.config_manager = config_manager
        self.app = Flask(__name__)
        self.app.config['SECRET_KEY'] = config_manager.get('web.secret_key', 'audite-secret')
        
        # Initialize SocketIO
        self.socketio = SocketIO(
            self.app, 
            cors_allowed_origins="*",
            async_mode='threading'
        )
        
        # Enable CORS
        CORS(self.app)
        
        # Initialize services
        self.model_manager = ModelManager()
        self.transcription_service = TranscriptionService(
            self.model_manager, 
            config_manager
        )
        
        self.logger = logging.getLogger(__name__)
        
        # Setup routes and events
        self._setup_routes()
        self._setup_socket_events()
        
        # Connected clients tracking
        self.connected_clients = set()
    
    def _setup_routes(self):
        """Setup Flask routes"""
        
        @self.app.route('/')
        def index():
            """Main transcription interface"""
            return render_template('index.html')
        
        @self.app.route('/api/devices')
        def get_devices():
            """Get available audio devices"""
            try:
                devices = self.transcription_service.get_audio_devices()
                return jsonify({'success': True, 'devices': devices})
            except Exception as e:
                self.logger.error(f"Failed to get devices: {e}")
                return jsonify({'success': False, 'error': str(e)})
        
        @self.app.route('/api/config')
        def get_config():
            """Get current configuration"""
            try:
                config = self.config_manager.config
                return jsonify({'success': True, 'config': config})
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)})
        
        @self.app.route('/api/config', methods=['POST'])
        def update_config():
            """Update configuration"""
            try:
                new_config = request.json
                self.config_manager.update(new_config)
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)})
        
        @self.app.route('/api/models')
        def get_models():
            """Get available models"""
            try:
                models = {
                    'available': self.model_manager.get_available_models(),
                    'loaded': self.model_manager.get_loaded_models(),
                    'current': self.model_manager.get_current_model(),
                    'device_info': self.model_manager.get_device_info()
                }
                return jsonify({'success': True, 'models': models})
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)})
        
        @self.app.route('/api/models/<model_name>', methods=['POST'])
        def switch_model(model_name: str):
            """Switch to different model"""
            try:
                success = self.model_manager.switch_model(model_name)
                return jsonify({'success': success})
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)})
    
    def _setup_socket_events(self):
        """Setup SocketIO event handlers"""
        
        @self.socketio.on('connect')
        def handle_connect():
            """Handle client connection"""
            self.connected_clients.add(request.sid)
            self.logger.info(f"Client connected: {request.sid}")
            
            # Send initial status
            emit('connected', {
                'message': 'Connected to Audite',
                'status': self.transcription_service.get_status()
            })
        
        @self.socketio.on('disconnect')
        def handle_disconnect():
            """Handle client disconnection"""
            self.connected_clients.discard(request.sid)
            self.logger.info(f"Client disconnected: {request.sid}")
        
        @self.socketio.on('start_transcription')
        def handle_start_transcription(data):
            """Handle transcription start request"""
            try:
                device_id = data.get('device_id')
                config = data.get('config', {})
                
                success = self.transcription_service.start_session(device_id, config)
                
                if success:
                    emit('transcription_started', {
                        'message': 'Transcription started successfully',
                        'timestamp': time.time()
                    })
                else:
                    emit('error', {'message': 'Failed to start transcription'})
                    
            except Exception as e:
                self.logger.error(f"Start transcription error: {e}")
                emit('error', {'message': str(e)})
        
        @self.socketio.on('stop_transcription')
        def handle_stop_transcription():
            """Handle transcription stop request"""
            try:
                success = self.transcription_service.stop_session()
                
                if success:
                    emit('transcription_stopped', {
                        'message': 'Transcription stopped',
                        'timestamp': time.time()
                    })
                else:
                    emit('error', {'message': 'Failed to stop transcription'})
                    
            except Exception as e:
                self.logger.error(f"Stop transcription error: {e}")
                emit('error', {'message': str(e)})
        
        @self.socketio.on('get_status')
        def handle_get_status():
            """Handle status request"""
            try:
                status = self.transcription_service.get_status()
                emit('status_update', status)
            except Exception as e:
                self.logger.error(f"Get status error: {e}")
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
    
    def run(self, host: Optional[str] = None, port: Optional[int] = None, debug: bool = False):
        """Run the web application"""
        host = host or self.config_manager.get('web.host', '127.0.0.1')
        port = port or self.config_manager.get('web.port', 5000)
        debug = debug or self.config_manager.get('web.debug', False)
        
        self.logger.info(f"Starting Audite web server on {host}:{port}")
        self.socketio.run(self.app, host=host, port=port, debug=debug)

# Main entry point
def main():
    """Main entry point for web application"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Audite Web Interface')
    parser.add_argument('--host', default=None, help='Host to bind to')
    parser.add_argument('--port', type=int, default=None, help='Port to bind to')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    args = parser.parse_args()
    
    # Initialize configuration
    config_manager = ConfigManager()
    
    # Create and run web app
    app = AuditeWebApp(config_manager)
    app.run(host=args.host, port=args.port, debug=args.debug)

if __name__ == '__main__':
    main()
```

---

## 2. User Interface Components

**Priority**: High | **Complexity**: Medium | **Time**: 20 minutes

**Create files**:
- `templates/base.html`
- `templates/index.html`
- `static/css/audite.css`
- `static/js/audite.js`

**Implementation**:
```html
<!-- templates/base.html -->
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Audite - Audio Transcription{% endblock %}</title>
    
    <!-- Bootstrap CSS -->
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <!-- Font Awesome -->
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <!-- Custom CSS -->
    <link href="{{ url_for('static', filename='css/audite.css') }}" rel="stylesheet">
    
    {% block head %}{% endblock %}
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-dark">
        <div class="container-fluid">
            <a class="navbar-brand" href="#">
                <i class="fas fa-microphone"></i> Audite
            </a>
            <div class="navbar-nav ms-auto">
                <span class="navbar-text">
                    <i class="fas fa-circle text-success" id="connectionStatus"></i>
                    <span id="statusText">Connected</span>
                </span>
            </div>
        </div>
    </nav>
    
    <div class="container-fluid mt-3">
        {% block content %}{% endblock %}
    </div>
    
    <!-- Bootstrap JS -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    <!-- Socket.IO -->
    <script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>
    <!-- Custom JS -->
    <script src="{{ url_for('static', filename='js/audite.js') }}"></script>
    
    {% block scripts %}{% endblock %}
</body>
</html>

<!-- templates/index.html -->
{% extends "base.html" %}

{% block title %}Audite - Transcription{% endblock %}

{% block content %}
<div class="row">
    <!-- Control Panel -->
    <div class="col-md-3">
        <div class="card">
            <div class="card-header">
                <h5><i class="fas fa-cog"></i> Controls</h5>
            </div>
            <div class="card-body">
                <!-- Device Selection -->
                <div class="mb-3">
                    <label for="deviceSelect" class="form-label">Audio Device</label>
                    <select class="form-select" id="deviceSelect">
                        <option value="">Loading devices...</option>
                    </select>
                </div>
                
                <!-- Model Selection -->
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
                
                <!-- Language Selection -->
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
                
                <!-- VAD Toggle -->
                <div class="mb-3">
                    <div class="form-check">
                        <input class="form-check-input" type="checkbox" id="vadEnabled" checked>
                        <label class="form-check-label" for="vadEnabled">
                            <i class="fas fa-volume-up"></i> Voice Activity Detection
                        </label>
                    </div>
                </div>
                
                <!-- Control Buttons -->
                <div class="d-grid gap-2">
                    <button class="btn btn-success" id="startBtn">
                        <i class="fas fa-play"></i> Start
                    </button>
                    <button class="btn btn-danger" id="stopBtn" disabled>
                        <i class="fas fa-stop"></i> Stop
                    </button>
                    <button class="btn btn-secondary" id="clearBtn">
                        <i class="fas fa-trash"></i> Clear
                    </button>
                </div>
            </div>
        </div>
        
        <!-- Status Panel -->
        <div class="card mt-3">
            <div class="card-header">
                <h6><i class="fas fa-info-circle"></i> Status</h6>
            </div>
            <div class="card-body">
                <!-- Audio Level -->
                <div class="mb-2">
                    <small class="text-muted">Audio Level</small>
                    <div class="progress" style="height: 8px;">
                        <div class="progress-bar" id="audioLevel" role="progressbar" style="width: 0%"></div>
                    </div>
                </div>
                
                <!-- Transcription Status -->
                <div class="mb-2">
                    <small class="text-muted">Transcription</small>
                    <span class="badge bg-secondary" id="transcriptionStatus">Stopped</span>
                </div>
                
                <!-- Performance Metrics -->
                <div class="mb-2">
                    <small class="text-muted">Latency</small>
                    <span id="latencyMetric">-- ms</span>
                </div>
                
                <div class="mb-2">
                    <small class="text-muted">Memory</small>
                    <span id="memoryMetric">-- MB</span>
                </div>
            </div>
        </div>
    </div>
    
    <!-- Main Content -->
    <div class="col-md-6">
        <div class="card">
            <div class="card-header">
                <h5><i class="fas fa-file-alt"></i> Transcription</h5>
                <div class="btn-group btn-group-sm float-end">
                    <button class="btn btn-outline-secondary" id="exportBtn" title="Export">
                        <i class="fas fa-download"></i>
                    </button>
                    <button class="btn btn-outline-secondary" id="settingsBtn" title="Settings">
                        <i class="fas fa-cog"></i>
                    </button>
                </div>
            </div>
            <div class="card-body p-0">
                <div id="transcriptionContainer" class="transcription-container">
                    <div id="transcriptionText" class="transcription-text"></div>
                </div>
            </div>
        </div>
    </div>
    
    <!-- Side Panel -->
    <div class="col-md-3">
        <!-- Recent Transcriptions -->
        <div class="card">
            <div class="card-header">
                <h6><i class="fas fa-history"></i> Recent</h6>
            </div>
            <div class="card-body">
                <div id="recentTranscriptions" class="recent-transcriptions">
                    <div class="text-muted text-center">No transcriptions yet</div>
                </div>
            </div>
        </div>
        
        <!-- Performance Graph -->
        <div class="card mt-3">
            <div class="card-header">
                <h6><i class="fas fa-chart-line"></i> Performance</h6>
            </div>
            <div class="card-body">
                <canvas id="performanceChart" width="200" height="100"></canvas>
            </div>
        </div>
    </div>
</div>
{% endblock %}

{% block scripts %}
<script>
// Initialize Audite web interface
document.addEventListener('DOMContentLoaded', function() {
    window.auditeApp = new AuditeApp();
});
</script>
{% endblock %}
```

---

## 3. Real-time Communication

**Priority**: High | **Complexity**: Medium | **Time**: 15 minutes

**Implementation**:
```javascript
// static/js/audite.js
class AuditeApp {
    constructor() {
        this.socket = null;
        this.isConnected = false;
        this.isTranscribing = false;
        this.transcriptionHistory = [];
        this.performanceData = {
            latency: [],
            memory: [],
            timestamps: []
        };
        
        this.initializeSocket();
        this.initializeEventListeners();
        this.loadDevices();
        this.initializePerformanceChart();
    }
    
    initializeSocket() {
        this.socket = io();
        
        this.socket.on('connect', () => {
            this.isConnected = true;
            this.updateConnectionStatus('Connected', 'success');
            console.log('Connected to Audite server');
        });
        
        this.socket.on('disconnect', () => {
            this.isConnected = false;
            this.updateConnectionStatus('Disconnected', 'danger');
            console.log('Disconnected from Audite server');
        });
        
        this.socket.on('connected', (data) => {
            this.updateStatus(data.status);
        });
        
        this.socket.on('transcription', (data) => {
            this.handleTranscription(data);
        });
        
        this.socket.on('transcription_started', (data) => {
            this.onTranscriptionStarted(data);
        });
        
        this.socket.on('transcription_stopped', (data) => {
            this.onTranscriptionStopped(data);
        });
        
        this.socket.on('status_update', (data) => {
            this.updateStatus(data);
        });
        
        this.socket.on('error', (data) => {
            this.showError(data.message);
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
        
        document.getElementById('exportBtn').addEventListener('click', () => {
            this.exportTranscription();
        });
        
        document.getElementById('deviceSelect').addEventListener('change', () => {
            this.onDeviceChange();
        });
        
        document.getElementById('modelSelect').addEventListener('change', () => {
            this.onModelChange();
        });
    }
    
    loadDevices() {
        if (this.isConnected) {
            this.socket.emit('get_devices');
        }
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
        
        // Keep only last 20 items
        if (this.transcriptionHistory.length > 20) {
            this.transcriptionHistory.pop();
        }
        
        this.updateRecentTranscriptions();
        this.updatePerformanceData(data);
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
    
    updateStatus(status) {
        // Update transcription status
        if (status.is_transcribing !== undefined) {
            this.updateTranscriptionStatus(status.is_transcribing);
        }
        
        // Update audio level
        if (status.audio_level !== undefined) {
            this.updateAudioLevel(status.audio_level);
        }
        
        // Update performance metrics
        if (status.latency !== undefined) {
            document.getElementById('latencyMetric').textContent = 
                `${Math.round(status.latency * 1000)} ms`;
        }
        
        if (status.memory_usage !== undefined) {
            document.getElementById('memoryMetric').textContent = 
                `${Math.round(status.memory_usage)} MB`;
        }
    }
    
    updateConnectionStatus(status, type) {
        const element = document.getElementById('connectionStatus');
        const textElement = document.getElementById('statusText');
        
        element.className = `fas fa-circle text-${type}`;
        textElement.textContent = status;
    }
    
    updateTranscriptionStatus(isTranscribing) {
        this.isTranscribing = isTranscribing;
        
        const startBtn = document.getElementById('startBtn');
        const stopBtn = document.getElementById('stopBtn');
        const statusElement = document.getElementById('transcriptionStatus');
        
        if (isTranscribing) {
            startBtn.disabled = true;
            stopBtn.disabled = false;
            statusElement.className = 'badge bg-success';
            statusElement.textContent = 'Transcribing';
        } else {
            startBtn.disabled = false;
            stopBtn.disabled = true;
            statusElement.className = 'badge bg-secondary';
            statusElement.textContent = 'Stopped';
        }
    }
    
    updateAudioLevel(level) {
        const progressBar = document.getElementById('audioLevel');
        const percentage = Math.round(level * 100);
        progressBar.style.width = `${percentage}%`;
        
        // Update color based on level
        progressBar.className = 'progress-bar';
        if (percentage > 80) {
            progressBar.classList.add('bg-danger');
        } else if (percentage > 50) {
            progressBar.classList.add('bg-warning');
        } else {
            progressBar.classList.add('bg-success');
        }
    }
    
    showError(message) {
        // Create toast notification
        const toast = document.createElement('div');
        toast.className = 'toast align-items-center text-white bg-danger border-0';
        toast.setAttribute('role', 'alert');
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">
                    <i class="fas fa-exclamation-triangle"></i> ${message}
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
    
    clearTranscription() {
        document.getElementById('transcriptionText').innerHTML = '';
        this.transcriptionHistory = [];
        this.updateRecentTranscriptions();
    }
    
    exportTranscription() {
        const text = document.getElementById('transcriptionText').innerText;
        if (!text.trim()) {
            this.showError('No transcription to export');
            return;
        }
        
        // Create download link
        const blob = new Blob([text], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `transcription_${new Date().toISOString().slice(0, 19).replace(/:/g, '-')}.txt`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }
    
    updateRecentTranscriptions() {
        const container = document.getElementById('recentTranscriptions');
        
        if (this.transcriptionHistory.length === 0) {
            container.innerHTML = '<div class="text-muted text-center">No transcriptions yet</div>';
            return;
        }
        
        container.innerHTML = '';
        this.transcriptionHistory.slice(0, 10).forEach(item => {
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
    
    updatePerformanceData(data) {
        if (data.latency !== undefined) {
            this.performanceData.latency.push(data.latency * 1000); // Convert to ms
        }
        
        if (data.memory_usage !== undefined) {
            this.performanceData.memory.push(data.memory_usage);
        }
        
        this.performanceData.timestamps.push(Date.now());
        
        // Keep only last 50 data points
        if (this.performanceData.latency.length > 50) {
            this.performanceData.latency.shift();
            this.performanceData.memory.shift();
            this.performanceData.timestamps.shift();
        }
        
        this.updatePerformanceChart();
    }
    
    initializePerformanceChart() {
        const canvas = document.getElementById('performanceChart');
        if (!canvas) return;
        
        const ctx = canvas.getContext('2d');
        this.chart = {
            ctx: ctx,
            width: canvas.width,
            height: canvas.height
        };
    }
    
    updatePerformanceChart() {
        if (!this.chart) return;
        
        const { ctx, width, height } = this.chart;
        
        // Clear canvas
        ctx.clearRect(0, 0, width, height);
        
        if (this.performanceData.latency.length < 2) return;
        
        // Draw latency line
        ctx.strokeStyle = '#007bff';
        ctx.lineWidth = 2;
        ctx.beginPath();
        
        const maxLatency = Math.max(...this.performanceData.latency);
        const xStep = width / (this.performanceData.latency.length - 1);
        
        this.performanceData.latency.forEach((latency, i) => {
            const x = i * xStep;
            const y = height - (latency / maxLatency) * height * 0.8;
            
            if (i === 0) {
                ctx.moveTo(x, y);
            } else {
                ctx.lineTo(x, y);
            }
        });
        
        ctx.stroke();
    }
    
    onDeviceChange() {
        console.log('Device changed');
    }
    
    onModelChange() {
        const modelName = document.getElementById('modelSelect').value;
        if (this.isConnected) {
            this.socket.emit('switch_model', { model_name: modelName });
        }
    }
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

2. **Dependencies Check**
   ```bash
   uv run python -c "import flask, flask_socketio; print('Web dependencies OK')"
   ```

3. **Configuration Setup**
   ```bash
   # Verify web configuration in config.yaml
   uv run python -c "from audite.core.config import ConfigManager; print(ConfigManager().get_web_config())"
   ```

### Implementation (60 minutes)
1. **Web Application Framework** (25 mins)
   - Create Flask application with SocketIO
   - Setup REST API endpoints
   - Implement error handling and logging
   - Add configuration integration

2. **User Interface** (20 mins)
   - Create responsive HTML templates
   - Implement Bootstrap styling
   - Add interactive JavaScript components
   - Create status indicators and controls

3. **Real-time Communication** (15 mins)
   - Implement SocketIO event handlers
   - Add client-side WebSocket management
   - Create real-time status updates
   - Add transcription streaming

### Testing (30 minutes)
1. **Web Interface Testing** (15 mins)
   - Test device selection and configuration
   - Verify real-time transcription display
   - Test WebSocket connection stability
   - Check responsive design on different screen sizes

2. **API Testing** (10 mins)
   - Test all REST endpoints
   - Verify error handling
   - Test configuration updates
   - Check model switching functionality

3. **Integration Testing** (5 mins)
   - Test complete transcription workflow
   - Verify performance monitoring
   - Test error recovery
   - Check resource cleanup

### Documentation (15 minutes)
1. Update AGENTS.md with web development patterns
2. Document API endpoints
3. Create web interface usage guide
4. Update README with web features

---

## Success Criteria for Phase 2

- [ ] Web interface loads and functions correctly
- [ ] Real-time transcription displays via WebSocket
- [ ] Audio device selection works properly
- [ ] Model switching functions correctly
- [ ] Performance indicators update in real-time
- [ ] WebSocket connections remain stable
- [ ] REST API endpoints respond correctly
- [ ] Interface is responsive and user-friendly
- [ ] Error handling covers all web scenarios

---

## Integration Checklist

### With Phase 1 Components:
- [ ] Web interface uses Phase 1 streaming transcription
- [ ] Configuration system supports web interface settings
- [ ] Model management integrates with web controls
- [ ] Performance monitoring displays in web interface

### Security Considerations:
- [ ] Input validation for all web forms
- [ ] WebSocket connection security
- [ ] CORS configuration is appropriate
- [ ] Rate limiting for API endpoints
- [ ] Secure session management

This Phase 2 implementation provides a professional web interface that makes Audite accessible and user-friendly while maintaining the performance and reliability established in Phase 1.