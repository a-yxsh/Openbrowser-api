"""
Core module - Browser interface, response handling, and configuration.
"""

from openbrowserapi.core.browser import Browser
from openbrowserapi.core.response import Response, StreamChunk
from openbrowserapi.core.config import Config, ProfileConfig
from openbrowserapi.core.worker import Worker, WorkerState, WorkerPool
from openbrowserapi.core.router import Router, RouteDecision

__all__ = [
    "Browser",
    "Response",
    "StreamChunk",
    "Config",
    "ProfileConfig",
    "Worker",
    "WorkerState",
    "WorkerPool",
    "Router",
    "RouteDecision",
]
