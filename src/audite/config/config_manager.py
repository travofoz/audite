"""
Configuration manager for Audite
"""

import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class ConfigManager:
    """Manages application configuration"""

    def __init__(self, config_path: Optional[str] = None):
        """Initialize configuration manager"""
        if config_path is None:
            # Look for config in standard locations
            config_dir = Path(__file__).parent.parent.parent / "config"
            config_path = config_dir / "config.yaml"

        self.config_path = Path(config_path)
        self.config = self._load_default_config()

        if self.config_path.exists():
            self._load_config_file()
        else:
            logger.warning(f"Config file not found: {self.config_path}")

    def _load_default_config(self) -> Dict[str, Any]:
        """Load default configuration"""
        return {
            "audio": {
                "sample_rate": 16000,
                "channels": 1,
                "chunk_size": 1024,
                "format": "int16",
            },
            "whisper": {
                "model_name": "base",
                "enable_diarization": False,
                "device": "cpu",
                "compute_type": "int8",
            },
            "live": {
                "chunk_duration": 10.0,
                "overlap_duration": 2.0,
            },
            "huggingface": {
                "token": os.getenv("HF_TOKEN", ""),
            },
            "web": {
                "host": "localhost",
                "port": 5000,
                "debug": False,
            },
        }

    def _load_config_file(self) -> None:
        """Load configuration from YAML file"""
        try:
            import yaml

            with open(self.config_path) as f:
                file_config = yaml.safe_load(f)
                self._merge_config(self.config, file_config)
            logger.info(f"Configuration loaded from {self.config_path}")
        except ImportError:
            logger.warning("PyYAML not available, using default config")
        except Exception as e:
            logger.error(f"Failed to load config file: {e}")

    def _merge_config(self, base: Dict, override: Dict) -> None:
        """Recursively merge configuration dictionaries"""
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._merge_config(base[key], value)
            else:
                base[key] = value

    def get_config(self) -> Dict[str, Any]:
        """Get the complete configuration"""
        return self.config.copy()

    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value by key (supports dot notation)"""
        keys = key.split(".")
        value = self.config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default

        return value

    def set(self, key: str, value: Any) -> None:
        """Set a configuration value by key (supports dot notation)"""
        keys = key.split(".")
        config = self.config

        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]

        config[keys[-1]] = value

    def update(self, updates: Dict[str, Any]) -> None:
        """Update multiple configuration values"""
        for key, value in updates.items():
            self.set(key, value)

    def save(self, path: Optional[str] = None) -> bool:
        """Save configuration to file"""
        try:
            import yaml

            save_path = Path(path) if path else self.config_path

            with open(save_path, "w") as f:
                yaml.dump(self.config, f, default_flow_style=False, indent=2)

            logger.info(f"Configuration saved to {save_path}")
            return True
        except ImportError:
            logger.error("PyYAML not available for saving config")
            return False
        except Exception as e:
            logger.error(f"Failed to save config: {e}")
            return False
