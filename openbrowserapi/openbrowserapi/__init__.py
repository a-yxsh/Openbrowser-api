"""
OpenBrowserAPI - The Browser Native Inference Layer

Transforms browser-based AI platforms into API-compatible providers.
"""

__version__ = "0.1.0"
__author__ = "OpenBrowserAPI Contributors"

from openbrowserapi.core.browser import Browser
from openbrowserapi.core.response import Response
from openbrowserapi.core.config import Config

__all__ = ["Browser", "Response", "Config", "__version__"]
