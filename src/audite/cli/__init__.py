"""
Command line interfaces for Audite
"""

from .listen import main as listen_main
from .realtime import main as realtime_main
from .streaming import main as streaming_main

__all__ = ["listen_main", "realtime_main", "streaming_main"]
