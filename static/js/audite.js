/**
 * Audite Web Interface JavaScript
 * Handles real-time transcription via WebSocket
 */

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
        
        document.getElementById('languageSelect').addEventListener('change', () => {
            this.onLanguageChange();
        });
        
        document.getElementById('vadEnabled').addEventListener('change', () => {
            this.onVadToggle();
        });
    }
    
    async loadDevices() {
        try {
            const response = await fetch('/api/devices');
            const data = await response.json();
            
            if (data.success) {
                const select = document.getElementById('deviceSelect');
                select.innerHTML = '<option value="">Select a device...</option>';
                
                data.devices.forEach(device => {
                    const option = document.createElement('option');
                    option.value = device.id;
                    option.textContent = `${device.name} (${device.max_input_channels} channels)`;
                    select.appendChild(option);
                });
            } else {
                this.showError('Failed to load audio devices');
            }
        } catch (error) {
            console.error('Error loading devices:', error);
            this.showError('Error loading audio devices');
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
        if (status.performance) {
            if (status.performance.latency !== undefined) {
                document.getElementById('latencyMetric').textContent = 
                    `${Math.round(status.performance.latency * 1000)} ms`;
            }
            
            if (status.performance.memory_usage !== undefined) {
                document.getElementById('memoryMetric').textContent = 
                    `${Math.round(status.performance.memory_usage)} MB`;
            }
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
        progressBar.className = 'progress-bar audio-level';
        if (percentage > 80) {
            progressBar.classList.add('high');
        } else if (percentage > 50) {
            progressBar.classList.add('medium');
        } else {
            progressBar.classList.add('low');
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
        
        // Add toast container if it doesn't exist
        let toastContainer = document.querySelector('.toast-container');
        if (!toastContainer) {
            toastContainer = document.createElement('div');
            toastContainer.className = 'toast-container';
            document.body.appendChild(toastContainer);
        }
        
        toastContainer.appendChild(toast);
        const bsToast = new bootstrap.Toast(toast);
        bsToast.show();
        
        // Remove after hidden
        toast.addEventListener('hidden.bs.toast', () => {
            toastContainer.removeChild(toast);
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
    
    onTranscriptionStarted(data) {
        console.log('Transcription started:', data);
    }
    
    onTranscriptionStopped(data) {
        console.log('Transcription stopped:', data);
    }
    
    onDeviceChange() {
        console.log('Device changed');
    }
    
    async onModelChange() {
        const modelName = document.getElementById('modelSelect').value;
        try {
            const response = await fetch(`/api/models/${modelName}`, {
                method: 'POST'
            });
            const data = await response.json();
            
            if (!data.success) {
                this.showError(`Failed to switch model: ${data.error}`);
            }
        } catch (error) {
            console.error('Error switching model:', error);
            this.showError('Error switching model');
        }
    }
    
    onLanguageChange() {
        console.log('Language changed');
    }
    
    onVadToggle() {
        console.log('VAD toggled');
    }
}

// Initialize the app when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    window.auditeApp = new AuditeApp();
});