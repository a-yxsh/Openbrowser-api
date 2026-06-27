"""
Browser Engine Abstraction Layer.

Defines the interface that all browser engines must implement.
This allows swapping between NoDriver, Playwright, CDP, etc.
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, AsyncIterator
from dataclasses import dataclass


@dataclass
class BrowserContext:
    """Represents a browser context with pages."""
    
    id: str
    pages: List[Any]  # Page objects
    cookies: List[Dict[str, Any]]
    user_data_dir: Optional[str] = None


@dataclass
class BrowserPage:
    """Abstract representation of a browser page."""
    
    url: str
    title: str
    content: str


class BrowserEngine(ABC):
    """
    Abstract base class for browser engines.
    
    All browser engine implementations (NoDriver, Playwright, CDP, etc.)
    must implement this interface.
    """
    
    @abstractmethod
    async def initialize(self) -> bool:
        """
        Initialize the browser engine.
        
        Returns True if successful, False otherwise.
        """
        pass
    
    @abstractmethod
    async def shutdown(self):
        """
        Shutdown the browser engine and clean up resources.
        """
        pass
    
    @abstractmethod
    async def create_browser(
        self,
        headless: bool = True,
        user_data_dir: Optional[str] = None,
        proxy: Optional[str] = None,
        viewport_width: int = 1920,
        viewport_height: int = 1080,
        user_agent: Optional[str] = None,
        extra_args: Optional[List[str]] = None,
    ) -> Any:
        """
        Create a new browser instance.
        
        Args:
            headless: Run in headless mode
            user_data_dir: Directory for persistent profile data
            proxy: Proxy server URL
            viewport_width: Browser viewport width
            viewport_height: Browser viewport height
            user_agent: Custom user agent string
            extra_args: Additional browser arguments
            
        Returns:
            Browser instance object
        """
        pass
    
    @abstractmethod
    async def close_browser(self, browser: Any):
        """
        Close a browser instance.
        
        Args:
            browser: Browser instance to close
        """
        pass
    
    @abstractmethod
    async def create_page(self, browser: Any) -> Any:
        """
        Create a new page/tab in the browser.
        
        Args:
            browser: Browser instance
            
        Returns:
            Page object
        """
        pass
    
    @abstractmethod
    async def navigate(self, page: Any, url: str, timeout: float = 30.0):
        """
        Navigate to a URL.
        
        Args:
            page: Page object
            url: URL to navigate to
            timeout: Navigation timeout in seconds
        """
        pass
    
    @abstractmethod
    async def wait_for_selector(
        self,
        page: Any,
        selector: str,
        timeout: float = 30.0,
        state: str = "visible",
    ) -> Any:
        """
        Wait for an element to match the selector.
        
        Args:
            page: Page object
            selector: CSS selector to wait for
            timeout: Timeout in seconds
            state: Expected state (visible, hidden, attached, detached)
            
        Returns:
            Element handle
        """
        pass
    
    @abstractmethod
    async def click(
        self,
        page: Any,
        selector: str,
        delay: float = 0.0,
        button: str = "left",
    ):
        """
        Click an element.
        
        Args:
            page: Page object
            selector: CSS selector of element to click
            delay: Delay before click in milliseconds
            button: Mouse button (left, right, middle)
        """
        pass
    
    @abstractmethod
    async def fill(
        self,
        page: Any,
        selector: str,
        value: str,
        delay: float = 0.0,
    ):
        """
        Fill an input field with text.
        
        Args:
            page: Page object
            selector: CSS selector of input field
            value: Text to fill
            delay: Delay between keystrokes in milliseconds
        """
        pass
    
    @abstractmethod
    async def type_text(
        self,
        page: Any,
        selector: str,
        text: str,
        delay: float = 50.0,
    ):
        """
        Type text character by character (simulates real typing).
        
        Args:
            page: Page object
            selector: CSS selector of element to type into
            text: Text to type
            delay: Delay between keystrokes in milliseconds
        """
        pass
    
    @abstractmethod
    async def get_text(self, page: Any, selector: str) -> str:
        """
        Get text content of an element.
        
        Args:
            page: Page object
            selector: CSS selector of element
            
        Returns:
            Text content
        """
        pass
    
    @abstractmethod
    async def get_html(self, page: Any, selector: Optional[str] = None) -> str:
        """
        Get HTML content of page or element.
        
        Args:
            page: Page object
            selector: Optional CSS selector (returns full page HTML if None)
            
        Returns:
            HTML content
        """
        pass
    
    @abstractmethod
    async def screenshot(
        self,
        page: Any,
        path: Optional[str] = None,
        full_page: bool = False,
    ) -> bytes:
        """
        Take a screenshot.
        
        Args:
            page: Page object
            path: Optional file path to save screenshot
            full_page: Capture full page scrollable area
            
        Returns:
            Screenshot bytes
        """
        pass
    
    @abstractmethod
    async def evaluate(self, page: Any, script: str) -> Any:
        """
        Execute JavaScript in the page context.
        
        Args:
            page: Page object
            script: JavaScript code to execute
            
        Returns:
            Result of JavaScript execution
        """
        pass
    
    @abstractmethod
    async def upload_file(
        self,
        page: Any,
        selector: str,
        file_path: str,
    ):
        """
        Upload a file to an input element.
        
        Args:
            page: Page object
            selector: CSS selector of file input
            file_path: Path to file to upload
        """
        pass
    
    @abstractmethod
    async def wait_for_navigation(
        self,
        page: Any,
        timeout: float = 30.0,
        wait_until: str = "load",
    ):
        """
        Wait for navigation to complete.
        
        Args:
            page: Page object
            timeout: Timeout in seconds
            wait_until: When to consider navigation done (load, domcontentloaded, networkidle)
        """
        pass
    
    @abstractmethod
    async def wait_for_timeout(self, page: Any, milliseconds: int):
        """
        Wait for a specified time.
        
        Args:
            page: Page object
            milliseconds: Time to wait in milliseconds
        """
        pass
    
    @abstractmethod
    async def get_cookies(self, browser: Any) -> List[Dict[str, Any]]:
        """
        Get all cookies from the browser.
        
        Args:
            browser: Browser instance
            
        Returns:
            List of cookie dictionaries
        """
        pass
    
    @abstractmethod
    async def add_cookie(self, browser: Any, cookie: Dict[str, Any]):
        """
        Add a cookie to the browser.
        
        Args:
            browser: Browser instance
            cookie: Cookie dictionary
        """
        pass
    
    @abstractmethod
    async def get_current_url(self, page: Any) -> str:
        """
        Get the current page URL.
        
        Args:
            page: Page object
            
        Returns:
            Current URL
        """
        pass
    
    @abstractmethod
    async def get_title(self, page: Any) -> str:
        """
        Get the current page title.
        
        Args:
            page: Page object
            
        Returns:
            Page title
        """
        pass
    
    @abstractmethod
    async def is_visible(self, page: Any, selector: str) -> bool:
        """
        Check if an element is visible.
        
        Args:
            page: Page object
            selector: CSS selector
            
        Returns:
            True if element is visible
        """
        pass
    
    @abstractmethod
    async def is_enabled(self, page: Any, selector: str) -> bool:
        """
        Check if an element is enabled.
        
        Args:
            page: Page object
            selector: CSS selector
            
        Returns:
            True if element is enabled
        """
        pass
    
    @property
    @abstractmethod
    def engine_name(self) -> str:
        """Return the name of the engine implementation."""
        pass
    
    @property
    @abstractmethod
    def version(self) -> str:
        """Return the engine version."""
        pass
