"""
Configuration management for Audite
"""

import os
import yaml
import jsonschema
from typing import Dict, Any, Optional
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# Configuration validation schema
CONFIG_SCHEMA = {
    "type": "object",
    "required": ["audio", "model", "logging"],
    "properties": {
        "audio": {
            "type": "object",
            "properties": {
                "sample_rate": {"type": "integer", "enum": [16000, 22050, 44100]},
                "channels": {"type": "integer", "enum": [1, 2]},
                "chunk_size": {"type": "integer", "minimum": 512, "maximum": 8192},
                "format": {"type": "string", "enum": ["int16", "float32"]},
                "record_seconds": {"type": "integer", "minimum": 1, "maximum": 3600}
            }
        },
        "model": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "enum": ["tiny", "base", "small", "medium", "large"]},
                "device": {"type": "string", "enum": ["auto", "cuda", "cpu"]},
                "language": {"type": "string"},
                "cache_dir": {"type": "string"}
            }
        },
        "vad": {
            "type": "object",
            "properties": {
                "enabled": {"type": "boolean"},
                "aggressiveness": {"type": "integer", "minimum": 0, "maximum": 3},
                "frame_duration_ms": {"type": "integer", "enum": [10, 20, 30]},
                "min_speech_frames": {"type": "integer", "minimum": 1, "maximum": 20}
            }
        },
        "logging": {
            "type": "object",
            "properties": {
                "level": {"type": "string", "enum": ["DEBUG", "INFO", "WARNING", "ERROR"]},
                "file": {"type": "string"},
                "console": {"type": "boolean"},
                "format": {"type": "string"}
            }
        }
    }
}

class ConfigManager:
    """Manages configuration loading, validation, and updates"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = Path(config_path or "config/config.yaml")
        self.config = {}
        self._load_config()
    
    def _load_config(self):
        """Load configuration from file"""
        try:
            if self.config_path.exists():
                with open(self.config_path, 'r') as f:
                    self.config = yaml.safe_load(f)
                logger.info(f"Loaded configuration from {self.config_path}")
            else:
                logger.warning(f"Config file {self.config_path} not found, using defaults")
                self.config = self._get_default_config()
            
            # Apply environment variable overrides
            self._apply_env_overrides()
            
            # Validate configuration
            self._validate_config()
            
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            self.config = self._get_default_config()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration"""
        return {
            "audio": {
                "sample_rate": 16000,
                "channels": 1,
                "chunk_size": 1024,
                "format": "int16",
                "record_seconds": 300
            },
            "model": {
                "name": "base",
                "device": "auto",
                "language": "auto",
                "cache_dir": "models_cache"
            },
            "vad": {
                "enabled": True,
                "aggressiveness": 3,
                "frame_duration_ms": 30,
                "min_speech_frames": 3
            },
            "streaming": {
                "enabled": True,
                "chunk_duration": 1.5,
                "overlap_duration": 0.3,
                "max_latency": 2.0
            },
            "performance": {
                "max_memory_mb": 1024,
                "buffer_size": 10,
                "cleanup_interval": 30.0,
                "batch_size": 4
            },
            "logging": {
                "level": "INFO",
                "file": "logs/audite.log",
                "console": True,
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            },
            "web": {
                "host": "127.0.0.1",
                "port": 5000,
                "debug": False
            },
            "output": {
                "default_format": "json",
                "export_dir": "exports",
                "auto_save": False,
                "include_metadata": True
            }
        }
    
    def _apply_env_overrides(self):
        """Apply environment variable overrides"""
        env_mappings = {
            "AUDITE_MODEL_NAME": ["model", "name"],
            "AUDITE_MODEL_DEVICE": ["model", "device"],
            "AUDITE_LOG_LEVEL": ["logging", "level"],
            "AUDITE_WEB_PORT": ["web", "port"],
            "AUDITE_WEB_HOST": ["web", "host"],
            "AUDITE_MAX_MEMORY": ["performance", "max_memory_mb"]
        }
        
        for env_var, config_path in env_mappings.items():
            value = os.getenv(env_var)
            if value is not None:
                # Type conversion
                if config_path[-1] in ["port", "max_memory_mb"]:
                    value = int(value)
                elif config_path[-1] in ["debug", "enabled"]:
                    value = value.lower() in ["true", "1", "yes"]
                
                # Set nested value
                self._set_nested_value(config_path, value)
                logger.info(f"Environment override: {env_var} -> {config_path} = {value}")
    
    def _set_nested_value(self, path: list, value: Any):
        """Set nested configuration value"""
        current = self.config
        for key in path[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        current[path[-1]] = value
    
    def _validate_config(self):
        """Validate configuration against schema"""
        try:
            jsonschema.validate(self.config, CONFIG_SCHEMA)
            logger.info("Configuration validation passed")
        except jsonschema.ValidationError as e:
            logger.error(f"Configuration validation failed: {e}")
            # Fix common issues
            self._fix_config_issues()
    
    def _fix_config_issues(self):
        """Fix common configuration issues"""
        # Ensure required sections exist
        if "audio" not in self.config:
            self.config["audio"] = {}
        if "model" not in self.config:
            self.config["model"] = {}
        if "logging" not in self.config:
            self.config["logging"] = {}
        
        # Set default values for missing required fields
        audio_defaults = {
            "sample_rate": 16000,
            "channels": 1,
            "chunk_size": 1024
        }
        
        for key, value in audio_defaults.items():
            if key not in self.config["audio"]:
                self.config["audio"][key] = value
                logger.info(f"Set default audio.{key} = {value}")
    
    def get(self, key_path: str, default: Any = None) -> Any:
        """Get configuration value by dot-separated path"""
        keys = key_path.split('.')
        current = self.config
        
        try:
            for key in keys:
                current = current[key]
            return current
        except (KeyError, TypeError):
            return default
    
    def set(self, key_path: str, value: Any):
        """Set configuration value by dot-separated path"""
        keys = key_path.split('.')
        self._set_nested_value(keys, value)
    
    def update(self, updates: Dict[str, Any]):
        """Update configuration with new values"""
        self._deep_update(self.config, updates)
        self._validate_config()
    
    def _deep_update(self, base_dict: Dict, update_dict: Dict):
        """Deep update dictionary"""
        for key, value in update_dict.items():
            if key in base_dict and isinstance(base_dict[key], dict) and isinstance(value, dict):
                self._deep_update(base_dict[key], value)
            else:
                base_dict[key] = value
    
    def save(self, config_path: Optional[str] = None):
        """Save configuration to file"""
        save_path = Path(config_path or self.config_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            with open(save_path, 'w') as f:
                yaml.dump(self.config, f, default_flow_style=False, indent=2)
            logger.info(f"Configuration saved to {save_path}")
        except Exception as e:
            logger.error(f"Failed to save config: {e}")
    
    def reload(self):
        """Reload configuration from file"""
        self._load_config()
    
    def get_audio_config(self) -> Dict[str, Any]:
        """Get audio configuration"""
        return self.config.get("audio", {})
    
    def get_model_config(self) -> Dict[str, Any]:
        """Get model configuration"""
        return self.config.get("model", {})
    
    def get_vad_config(self) -> Dict[str, Any]:
        """Get VAD configuration"""
        return self.config.get("vad", {})
    
    def get_streaming_config(self) -> Dict[str, Any]:
        """Get streaming configuration"""
        return self.config.get("streaming", {})
    
    def get_performance_config(self) -> Dict[str, Any]:
        """Get performance configuration"""
        return self.config.get("performance", {})
    
    def get_logging_config(self) -> Dict[str, Any]:
        """Get logging configuration"""
        return self.config.get("logging", {})
    
    def get_web_config(self) -> Dict[str, Any]:
        """Get web configuration"""
        return self.config.get("web", {})
    
    def get_output_config(self) -> Dict[str, Any]:
        """Get output configuration"""
        return self.config.get("output", {})
    
    def is_vad_enabled(self) -> bool:
        """Check if VAD is enabled"""
        return self.get("vad.enabled", True)
    
    def is_streaming_enabled(self) -> bool:
        """Check if streaming is enabled"""
        return self.get("streaming.enabled", True)
    
    def get_model_name(self) -> str:
        """Get model name"""
        return self.get("model.name", "base")
    
    def get_device(self) -> str:
        """Get device setting"""
        return self.get("model.device", "auto")
    
    def get_language(self) -> str:
        """Get language setting"""
        return self.get("model.language", "auto")