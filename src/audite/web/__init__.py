"""
Audite Web Interface Package

This package provides the web interface for the Audite transcription system,
including Flask application, WebSocket handlers, and API endpoints.
"""

from .app import AuditeWebApp

__all__ = ["AuditeWebApp"]
