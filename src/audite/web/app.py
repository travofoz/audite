"""
Audite Web Application

Main Flask application with SocketIO for real-time transcription.
Provides web interface and REST API for the Audite transcription system.
"""

import logging
import time
from typing import Dict, Any, Optional, Set

from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
from flask_cors import CORS

from ..config.config_manager import ConfigManager
from ..models.model_manager import ModelManager
from ..core.audio_processor import AudioProcessor
from ..core.streaming_transcriber import StreamingTranscriber


class AuditeWebApp:
    """Main web application class for Audite transcription system."""

    def __init__(self, config_manager: Optional[ConfigManager] = None):
        """Initialize the web application."""
        self.config_manager = config_manager or ConfigManager()
        self.app = Flask(__name__)

        # Configure Flask app
        self.app.config["SECRET_KEY"] = self.config_manager.get(
            "web.secret_key", "audite-secret-change-in-production"
        )

        # Initialize SocketIO
        self.socketio = SocketIO(
            self.app,
            cors_allowed_origins=self.config_manager.get("web.cors_origins", ["*"]),
            async_mode="threading",
        )

        # Enable CORS
        CORS(self.app)

        # Initialize core components
        cache_dir = self.config_manager.get("model.cache_dir", "models_cache")
        self.model_manager = ModelManager(cache_dir=cache_dir)

        sample_rate = self.config_manager.get("audio.sample_rate", 16000)
        channels = self.config_manager.get("audio.channels", 1)
        chunk_size = self.config_manager.get("audio.chunk_size", 1024)
        self.audio_processor = AudioProcessor(
            sample_rate=sample_rate, channels=channels, chunk_size=chunk_size
        )

        self.streaming_transcriber = StreamingTranscriber(
            self.model_manager, config=self.config_manager.config
        )

        # State management
        self.connected_clients: Set[str] = set()
        self.is_transcribing = False
        self.current_device_id: Optional[int] = None

        # Setup logging
        self.logger = logging.getLogger(__name__)

        # Setup routes and events
        self._setup_routes()
        self._setup_socket_events()

    def _setup_routes(self):
        """Setup Flask routes."""

        @self.app.route("/")
        def index():
            """Main transcription interface."""
            return render_template("index.html")

        @self.app.route("/api/devices")
        def get_devices():
            """Get available audio devices."""
            try:
                devices = self.audio_processor.list_audio_devices()
                return jsonify({"success": True, "devices": devices})
            except Exception as e:
                self.logger.error(f"Failed to get devices: {e}")
                return jsonify({"success": False, "error": str(e)})

        @self.app.route("/api/config")
        def get_config():
            """Get current configuration."""
            try:
                config = self.config_manager.config
                # Remove sensitive information
                safe_config = {
                    k: v
                    for k, v in config.items()
                    if k not in ["secret_key", "password"]
                }
                return jsonify({"success": True, "config": safe_config})
            except Exception as e:
                return jsonify({"success": False, "error": str(e)})

        @self.app.route("/api/config", methods=["POST"])
        def update_config():
            """Update configuration."""
            try:
                new_config = request.json
                if not new_config:
                    return jsonify(
                        {"success": False, "error": "No configuration provided"}
                    )

                self.config_manager.update(new_config)
                return jsonify({"success": True})
            except Exception as e:
                self.logger.error(f"Failed to update config: {e}")
                return jsonify({"success": False, "error": str(e)})

        @self.app.route("/api/models")
        def get_models():
            """Get available models."""
            try:
                models = {
                    "available": self.model_manager.get_available_models(),
                    "loaded": self.model_manager.get_loaded_models(),
                    "current": self.model_manager.get_current_model(),
                    "device_info": self.model_manager.get_device_info(),
                }
                return jsonify({"success": True, "models": models})
            except Exception as e:
                self.logger.error(f"Failed to get models: {e}")
                return jsonify({"success": False, "error": str(e)})

        @self.app.route("/api/models/<model_name>", methods=["POST"])
        def switch_model(model_name: str):
            """Switch to different model."""
            try:
                success = self.model_manager.switch_model(model_name)
                return jsonify({"success": success})
            except Exception as e:
                self.logger.error(f"Failed to switch model: {e}")
                return jsonify({"success": False, "error": str(e)})

        @self.app.route("/api/status")
        def get_status():
            """Get system status."""
            try:
                status = {
                    "is_transcribing": self.is_transcribing,
                    "current_device": self.current_device_id,
                    "connected_clients": len(self.connected_clients),
                    "model_info": self.model_manager.get_device_info(),
                    "performance": self.streaming_transcriber.get_performance_stats(),
                }
                return jsonify({"success": True, "status": status})
            except Exception as e:
                self.logger.error(f"Failed to get status: {e}")
                return jsonify({"success": False, "error": str(e)})

    def _setup_socket_events(self):
        """Setup SocketIO event handlers."""

        @self.socketio.on("connect")
        def handle_connect(auth=None):
            """Handle client connection."""
            from flask import request as flask_request

            # Get session ID from request context
            session_id = getattr(flask_request, "sid", "unknown")
            self.connected_clients.add(session_id)
            self.logger.info(f"Client connected: {session_id}")

            # Send initial status
            emit(
                "connected",
                {"message": "Connected to Audite", "status": self._get_status()},
            )

        @self.socketio.on("disconnect")
        def handle_disconnect():
            """Handle client disconnection."""
            from flask import request as flask_request

            # Get session ID from request context
            session_id = getattr(flask_request, "sid", "unknown")
            self.connected_clients.discard(session_id)
            self.logger.info(f"Client disconnected: {session_id}")

        @self.socketio.on("start_transcription")
        def handle_start_transcription(data):
            """Handle transcription start request."""
            try:
                device_id = data.get("device_id")
                config = data.get("config", {})

                if device_id is None:
                    emit("error", {"message": "Device ID is required"})
                    return

                # Update configuration if provided
                if config:
                    self.config_manager.update(config)

                # Start transcription
                success = self._start_transcription(device_id)

                if success:
                    self.is_transcribing = True
                    self.current_device_id = device_id
                    emit(
                        "transcription_started",
                        {
                            "message": "Transcription started successfully",
                            "timestamp": time.time(),
                        },
                    )
                    self.broadcast_status()
                else:
                    emit("error", {"message": "Failed to start transcription"})

            except Exception as e:
                self.logger.error(f"Start transcription error: {e}")
                emit("error", {"message": str(e)})

        @self.socketio.on("stop_transcription")
        def handle_stop_transcription():
            """Handle transcription stop request."""
            try:
                success = self._stop_transcription()

                if success:
                    self.is_transcribing = False
                    self.current_device_id = None
                    emit(
                        "transcription_stopped",
                        {"message": "Transcription stopped", "timestamp": time.time()},
                    )
                    self.broadcast_status()
                else:
                    emit("error", {"message": "Failed to stop transcription"})

            except Exception as e:
                self.logger.error(f"Stop transcription error: {e}")
                emit("error", {"message": str(e)})

        @self.socketio.on("get_status")
        def handle_get_status():
            """Handle status request."""
            try:
                status = self._get_status()
                emit("status_update", status)
            except Exception as e:
                self.logger.error(f"Get status error: {e}")
                emit("error", {"message": str(e)})

    def _start_transcription(self, device_id: int) -> bool:
        """Start transcription with given device."""
        try:
            # Initialize audio processor with device
            self.audio_processor.initialize_device(device_id)

            # Setup transcription callback
            def transcription_callback(result):
                """Handle transcription results."""
                self.broadcast_transcription(
                    {
                        "text": result.text,
                        "confidence": result.confidence,
                        "timestamp": result.timestamp,
                    }
                )

            # Setup transcription callback
            self.streaming_transcriber.add_result_callback(transcription_callback)

            # Start streaming transcription
            success = self.streaming_transcriber.start_transcription()
            if not success:
                return False

            return True
        except Exception as e:
            self.logger.error(f"Failed to start transcription: {e}")
            return False

    def _stop_transcription(self) -> bool:
        """Stop transcription."""
        try:
            self.streaming_transcriber.stop_transcription()
            self.audio_processor.cleanup()
            return True
        except Exception as e:
            self.logger.error(f"Failed to stop transcription: {e}")
            return False

    def _get_status(self) -> Dict[str, Any]:
        """Get current system status."""
        try:
            # Get model info safely
            model_info = self.model_manager.get_device_info()
            if model_info is None:
                model_info = {"device": "unknown", "memory": "unknown"}

            # Get performance stats safely
            performance = self.streaming_transcriber.get_performance_stats()
            if performance is None:
                performance = {"avg_latency": 0.0, "memory_usage": 0.0}

            return {
                "is_transcribing": self.is_transcribing,
                "current_device": self.current_device_id,
                "connected_clients": len(self.connected_clients),
                "model_info": model_info,
                "performance": performance,
                "audio_level": getattr(self.audio_processor, "audio_level", 0.0),
            }
        except Exception as e:
            self.logger.error(f"Failed to get status: {e}")
            return {"error": str(e)}

    def broadcast_transcription(self, transcription_data: Dict[str, Any]):
        """Broadcast transcription to all connected clients."""
        self.socketio.emit("transcription", transcription_data)

    def broadcast_status(self):
        """Broadcast status update to all connected clients."""
        status = self._get_status()
        self.socketio.emit("status_update", status)

    def broadcast_error(self, error_message: str):
        """Broadcast error to all connected clients."""
        self.socketio.emit("error", {"message": error_message})

    def run(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        debug: bool = False,
    ):
        """Run the web application."""
        host = host or self.config_manager.get("web.host", "127.0.0.1")
        port = port or self.config_manager.get("web.port", 5000)
        debug = debug or self.config_manager.get("web.debug", False)

        self.logger.info(f"Starting Audite web server on {host}:{port}")
        self.socketio.run(self.app, host=host, port=port, debug=debug)


def main():
    """Main entry point for web application."""
    import argparse

    parser = argparse.ArgumentParser(description="Audite Web Interface")
    parser.add_argument("--host", default=None, help="Host to bind to")
    parser.add_argument("--port", type=int, default=None, help="Port to bind to")
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")

    args = parser.parse_args()

    # Initialize configuration
    config_manager = ConfigManager()

    # Create and run web app
    app = AuditeWebApp(config_manager)
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
