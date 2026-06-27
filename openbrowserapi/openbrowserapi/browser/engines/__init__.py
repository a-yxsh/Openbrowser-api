"""
Browser engines module.

Provides the base interface and implementations for browser automation engines.
"""

from openbrowserapi.browser.engines.base import (
    BrowserEngine,
    BrowserContext,
    BrowserPage,
)

__all__ = ["BrowserEngine", "BrowserContext", "BrowserPage"]
