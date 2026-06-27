"""
Provider plugin system for OpenBrowserAPI.

All AI providers (ChatGPT, Claude, Gemini, etc.) implement this interface.
This allows the framework to work with any provider through a unified API.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, AsyncIterator
import logging

logger = logging.getLogger(__name__)


@dataclass
class ProviderHealth:
    """Health status of a provider session."""
    
    healthy: bool = True
    message: str = ""
    requires_login: bool = False
    session_valid: bool = True
    last_check: float = field(default_factory=lambda: __import__('time').time())
    error: Optional[str] = None


@dataclass
class GenerationResult:
    """Result from a generation request."""
    
    text: str
    markdown: Optional[str] = None
    html: Optional[str] = None
    model: Optional[str] = None
    finish_reason: str = "stop"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class StreamChunk:
    """A chunk from streaming response."""
    
    content: str
    index: int = 0
    finish_reason: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class ProviderPlugin(ABC):
    """
    Abstract base class for all provider plugins.
    
    Each provider (ChatGPT, Claude, Gemini, etc.) must implement
    this interface to work with OpenBrowserAPI.
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Return the provider name identifier."""
        pass
    
    @property
    @abstractmethod
    def display_name(self) -> str:
        """Return human-readable provider name."""
        pass
    
    @property
    @abstractmethod
    def base_url(self) -> str:
        """Return the provider's base URL."""
        pass
    
    @property
    def enabled(self) -> bool:
        """Whether this provider is enabled."""
        return True
    
    @property
    def supports_vision(self) -> bool:
        """Whether this provider supports image inputs."""
        return False
    
    @property
    def supports_streaming(self) -> bool:
        """Whether this provider supports streaming responses."""
        return True
    
    @property
    def supports_files(self) -> bool:
        """Whether this provider supports file uploads."""
        return False
    
    @property
    def models(self) -> List[str]:
        """List of available models for this provider."""
        return []
    
    @abstractmethod
    async def initialize(self) -> bool:
        """
        Initialize the provider plugin.
        
        Called once when the provider is registered.
        Returns True if successful.
        """
        pass
    
    @abstractmethod
    async def shutdown(self):
        """
        Shutdown the provider plugin.
        
        Called when the application is shutting down.
        """
        pass
    
    @abstractmethod
    async def login(self, page: Any, email: Optional[str] = None, password: Optional[str] = None) -> bool:
        """
        Perform login to the provider.
        
        In most cases, this opens a visible browser for manual login.
        The profile persists across sessions.
        
        Args:
            page: Browser page object
            email: Optional email (usually not used for manual login)
            password: Optional password (usually not used for manual login)
            
        Returns:
            True if login successful
        """
        pass
    
    @abstractmethod
    async def generate(
        self,
        page: Any,
        prompt: str,
        images: Optional[List[str]] = None,
        files: Optional[List[str]] = None,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> GenerationResult:
        """
        Generate a response from the provider.
        
        This is the main generation method that all providers must implement.
        
        Args:
            page: Browser page object
            prompt: User prompt/message
            images: Optional list of image file paths
            files: Optional list of file paths
            system_prompt: Optional system instruction
            temperature: Optional sampling temperature
            max_tokens: Optional max tokens limit
            
        Returns:
            GenerationResult with response text and metadata
        """
        pass
    
    @abstractmethod
    async def stream(
        self,
        page: Any,
        prompt: str,
        images: Optional[List[str]] = None,
        files: Optional[List[str]] = None,
        system_prompt: Optional[str] = None,
    ) -> AsyncIterator[StreamChunk]:
        """
        Stream a response from the provider.
        
        Yields chunks as they are generated.
        
        Args:
            page: Browser page object
            prompt: User prompt/message
            images: Optional list of image file paths
            files: Optional list of file paths
            system_prompt: Optional system instruction
            
        Yields:
            StreamChunk objects
        """
        pass
    
    @abstractmethod
    async def health(self, page: Any) -> ProviderHealth:
        """
        Check the health status of the provider session.
        
        Args:
            page: Browser page object
            
        Returns:
            ProviderHealth object with status information
        """
        pass
    
    @abstractmethod
    async def reset(self, page: Any):
        """
        Reset the conversation/session.
        
        Clears the current conversation and starts fresh.
        
        Args:
            page: Browser page object
        """
        pass
    
    @abstractmethod
    async def upload_file(self, page: Any, file_path: str) -> bool:
        """
        Upload a file to the provider.
        
        Args:
            page: Browser page object
            file_path: Path to file to upload
            
        Returns:
            True if upload successful
        """
        pass
    
    @abstractmethod
    async def close(self, page: Any):
        """
        Close the provider session.
        
        Cleans up any provider-specific resources.
        
        Args:
            page: Browser page object
        """
        pass
    
    def get_selectors(self) -> Dict[str, str]:
        """
        Get CSS selectors for key elements.
        
        Override this in subclasses to provide provider-specific selectors.
        
        Returns:
            Dictionary of selector names to CSS selectors
        """
        return {
            "input": "textarea",
            "submit": "button[type='submit']",
            "response": ".response",
            "new_chat": "button.new-chat",
        }
    
    def extract_response(self, page: Any, selector: Optional[str] = None) -> str:
        """
        Extract the response text from the page.
        
        Default implementation uses basic DOM extraction.
        Override in subclasses for provider-specific extraction.
        
        Args:
            page: Browser page object
            selector: Optional custom selector
            
        Returns:
            Extracted response text
        """
        return ""


class ProviderRegistry:
    """
    Registry for provider plugins.
    
    Manages registration and lookup of provider implementations.
    """
    
    def __init__(self):
        self._providers: Dict[str, ProviderPlugin] = {}
    
    def register(self, provider: ProviderPlugin):
        """Register a provider plugin."""
        self._providers[provider.name] = provider
        logger.info(f"Registered provider: {provider.name}")
    
    def unregister(self, name: str) -> bool:
        """Unregister a provider by name."""
        if name in self._providers:
            del self._providers[name]
            logger.info(f"Unregistered provider: {name}")
            return True
        return False
    
    def get(self, name: str) -> Optional[ProviderPlugin]:
        """Get a provider by name."""
        return self._providers.get(name)
    
    def list_providers(self) -> List[str]:
        """List all registered provider names."""
        return list(self._providers.keys())
    
    @property
    def providers(self) -> Dict[str, ProviderPlugin]:
        """Get all registered providers."""
        return self._providers.copy()
    
    def get_enabled_providers(self) -> List[ProviderPlugin]:
        """Get all enabled providers."""
        return [p for p in self._providers.values() if p.enabled]


# Global registry instance
DEFAULT_REGISTRY = ProviderRegistry()
