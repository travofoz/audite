"""
Error handling utilities for Audite
Provides consistent error handling patterns across the application
"""

import logging
import time
import traceback
from enum import Enum
from functools import wraps
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)


class ErrorSeverity(Enum):
    """Error severity levels"""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AuditeError(Exception):
    """Base exception for Audite-specific errors"""

    def __init__(
        self,
        message: str,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        error_code: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.message = message
        self.severity = severity
        self.error_code = error_code
        self.context = context or {}
        self.timestamp = time.time()

    def to_dict(self) -> Dict[str, Any]:
        """Convert error to dictionary format"""
        return {
            "error": self.message,
            "severity": self.severity.value,
            "error_code": self.error_code,
            "context": self.context,
            "timestamp": self.timestamp,
        }


class AudioDeviceError(AuditeError):
    """Audio device related errors"""



class ModelLoadError(AuditeError):
    """Model loading errors"""



class TranscriptionError(AuditeError):
    """Transcription related errors"""



class ConfigurationError(AuditeError):
    """Configuration related errors"""



class ValidationError(AuditeError):
    """Validation related errors"""



def handle_errors(
    default_return: Any = None, log_errors: bool = True, reraise: bool = False
):
    """Decorator for consistent error handling"""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except AuditeError as e:
                if log_errors:
                    logger.error(f"Audite error in {func.__name__}: {e.message}")
                    if e.context:
                        logger.debug(f"Error context: {e.context}")

                if reraise:
                    raise
                return default_return
            except Exception as e:
                error_msg = f"Unexpected error in {func.__name__}: {e!s}"
                if log_errors:
                    logger.error(error_msg)
                    logger.debug(f"Traceback: {traceback.format_exc()}")

                if reraise:
                    raise
                return default_return

        return wrapper

    return decorator


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exceptions: tuple = (Exception,),
):
    """Decorator for retrying operations with exponential backoff"""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e

                    if attempt == max_retries:
                        logger.error(
                            f"Failed after {max_retries} attempts in {func.__name__}: {e!s}"
                        )
                        raise

                    delay = min(base_delay * (2**attempt), max_delay)
                    logger.warning(
                        f"Attempt {attempt + 1} failed in {func.__name__}, retrying in {delay:.2f}s: {e!s}"
                    )
                    time.sleep(delay)

            # This should not be reached
            raise last_exception

        return wrapper

    return decorator


def validate_audio_device(device_id: int, processor) -> bool:
    """Validate audio device"""
    try:
        device_info = processor.get_device_info(device_id)
        if not device_info:
            raise AudioDeviceError(
                f"Device {device_id} not found",
                severity=ErrorSeverity.HIGH,
                error_code="DEVICE_NOT_FOUND",
                context={"device_id": device_id},
            )

        # Check device capabilities
        if device_info.get("max_input_channels", 0) <= 0:
            raise AudioDeviceError(
                f"Device {device_id} has no input channels",
                severity=ErrorSeverity.HIGH,
                error_code="DEVICE_NO_INPUT",
                context={"device_id": device_id, "device_info": device_info},
            )

        return True

    except Exception as e:
        raise AudioDeviceError(
            f"Device validation failed: {e!s}",
            severity=ErrorSeverity.HIGH,
            error_code="DEVICE_VALIDATION_FAILED",
            context={"device_id": device_id},
        )


def validate_model_parameters(model_name: str, device: str = "cpu") -> bool:
    """Validate model parameters"""
    available_models = [
        "tiny",
        "base",
        "small",
        "medium",
        "large-v1",
        "large-v2",
        "large-v3",
    ]

    if model_name not in available_models:
        raise ValidationError(
            f"Invalid model: {model_name}. Available: {', '.join(available_models)}",
            severity=ErrorSeverity.MEDIUM,
            error_code="INVALID_MODEL",
            context={"model_name": model_name, "available_models": available_models},
        )

    if device not in ["cpu", "cuda"]:
        raise ValidationError(
            f"Invalid device: {device}. Must be 'cpu' or 'cuda'",
            severity=ErrorSeverity.MEDIUM,
            error_code="INVALID_DEVICE",
            context={"device": device},
        )

    return True


def validate_audio_format(audio_data: Any, sample_rate: int = 16000) -> bool:
    """Validate audio data format"""
    if audio_data is None:
        raise ValidationError(
            "Audio data is None",
            severity=ErrorSeverity.MEDIUM,
            error_code="AUDIO_DATA_NONE",
        )

    try:
        import numpy as np

        if not isinstance(audio_data, np.ndarray):
            raise ValidationError(
                f"Audio data must be numpy array, got {type(audio_data)}",
                severity=ErrorSeverity.MEDIUM,
                error_code="INVALID_AUDIO_TYPE",
                context={"audio_type": str(type(audio_data))},
            )

        # Check audio properties
        if len(audio_data.shape) != 1:
            raise ValidationError(
                f"Audio must be mono (1 channel), got {len(audio_data.shape)} channels",
                severity=ErrorSeverity.MEDIUM,
                error_code="INVALID_AUDIO_CHANNELS",
                context={"audio_shape": audio_data.shape},
            )

        if audio_data.dtype not in [np.float32, np.int16, np.int32]:
            raise ValidationError(
                f"Audio dtype must be float32, int16, or int32, got {audio_data.dtype}",
                severity=ErrorSeverity.MEDIUM,
                error_code="INVALID_AUDIO_DTYPE",
                context={"audio_dtype": str(audio_data.dtype)},
            )

        # Check for invalid values
        if np.any(np.isnan(audio_data)):
            raise ValidationError(
                "Audio data contains NaN values",
                severity=ErrorSeverity.HIGH,
                error_code="AUDIO_CONTAINS_NAN",
            )

        if np.any(np.isinf(audio_data)):
            raise ValidationError(
                "Audio data contains infinite values",
                severity=ErrorSeverity.HIGH,
                error_code="AUDIO_CONTAINS_INF",
            )

        return True

    except ImportError:
        raise ValidationError(
            "NumPy not available for audio validation",
            severity=ErrorSeverity.HIGH,
            error_code="NUMPY_NOT_AVAILABLE",
        )


def create_error_response(
    error: Exception, request_context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Create standardized error response"""
    if isinstance(error, AuditeError):
        response = error.to_dict()
    else:
        response = {
            "error": str(error),
            "severity": ErrorSeverity.MEDIUM.value,
            "error_code": "UNKNOWN_ERROR",
            "timestamp": time.time(),
        }

    # Add request context
    if request_context:
        response["request_context"] = request_context

    # Add traceback for debugging
    response["traceback"] = traceback.format_exc()

    return response


def log_performance_metrics(
    operation: str,
    duration: float,
    success: bool,
    metadata: Optional[Dict[str, Any]] = None,
):
    """Log performance metrics"""
    status = "SUCCESS" if success else "FAILED"

    log_data = {
        "operation": operation,
        "duration_seconds": duration,
        "status": status,
        "timestamp": time.time(),
    }

    if metadata:
        log_data["metadata"] = metadata

    if success:
        logger.info(f"Performance: {operation} completed in {duration:.3f}s")
    else:
        logger.warning(f"Performance: {operation} failed after {duration:.3f}s")

    # Log detailed metrics
    logger.debug(f"Performance metrics: {log_data}")


class ErrorContext:
    """Context manager for error handling"""

    def __init__(self, operation: str, context: Optional[Dict[str, Any]] = None):
        self.operation = operation
        self.context = context or {}
        self.start_time = time.time()
        self.logger = logging.getLogger(f"{__name__}.{operation}")

    def __enter__(self):
        self.logger.info(f"Starting {self.operation}")
        if self.context:
            self.logger.debug(f"Context: {self.context}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        duration = time.time() - self.start_time

        if exc_type is None:
            self.logger.info(f"Completed {self.operation} in {duration:.3f}s")
        else:
            self.logger.error(
                f"Failed {self.operation} after {duration:.3f}s: {exc_val}"
            )
            if exc_tb:
                self.logger.debug(f"Traceback: {exc_tb}")

        return False  # Don't suppress exceptions


def setup_error_handling(config: Optional[Dict[str, Any]] = None):
    """Setup error handling based on configuration"""
    if config is None:
        return

    # Configure logging level
    log_level = config.get("log_level", "INFO")
    logging.getLogger().setLevel(getattr(logging, log_level.upper()))

    # Configure error reporting
    error_reporting = config.get("error_reporting", {})

    if error_reporting.get("enable_traceback", True):
        # Enable detailed traceback logging
        logging.getLogger().handlers[0].formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s\n%(traceback)s"
        )

    logger.info("Error handling configured")
