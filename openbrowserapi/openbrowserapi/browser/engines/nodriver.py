"""
NoDriver Browser Engine Implementation.

Uses the NoDriver library for lightweight, fast browser automation.
NoDriver is a modern alternative to Playwright/Selenium with:
- Lower memory footprint
- Faster startup
- Simpler API
- Native async support
"""

import asyncio
from typing import Dict, List, Optional, Any
from pathlib import Path
import logging

from openbrowserapi.browser.engines.base import BrowserEngine

logger = logging.getLogger(__name__)

try:
    import nodriver as nd
    NODRIVER_AVAILABLE = True
except ImportError:
    NODRIVER_AVAILABLE = False
    logger.warning("NoDriver not installed. Install with: pip install nodriver")


class NoDriverEngine(BrowserEngine):
    """
    Browser engine implementation using NoDriver.
    
    NoDriver provides a modern, async-first approach to browser automation
    without the overhead of Playwright or Selenium.
    """
    
    def __init__(self, config: Optional[Any] = None):
        self.config = config
        self._browsers: Dict[str, Any] = {}
        self._initialized = False
    
    @property
    def engine_name(self) -> str:
        return "nodriver"
    
    @property
    def version(self) -> str:
        if NODRIVER_AVAILABLE:
            return getattr(nd, "__version__", "unknown")
        return "not installed"
    
    async def initialize(self) -> bool:
        """Initialize the NoDriver engine."""
        if not NODRIVER_AVAILABLE:
            logger.error("NoDriver is not installed")
            return False
        
        try:
            # NoDriver doesn't require explicit initialization
            self._initialized = True
            logger.info("NoDriver engine initialized")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize NoDriver: {e}")
            return False
    
    async def shutdown(self):
        """Shutdown the engine and close all browsers."""
        logger.info("Shutting down NoDriver engine")
        
        # Close all browsers
        for browser_id in list(self._browsers.keys()):
            try:
                await self.close_browser(self._browsers[browser_id])
            except Exception as e:
                logger.error(f"Error closing browser {browser_id}: {e}")
        
        self._browsers.clear()
        self._initialized = False
    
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
        """Create a new browser instance using NoDriver."""
        if not self._initialized:
            await self.initialize()
        
        try:
            # Build browser arguments
            args = extra_args or []
            
            if headless:
                args.append("--headless=new")
            
            if user_data_dir:
                Path(user_data_dir).mkdir(parents=True, exist_ok=True)
                args.append(f"--user-data-dir={user_data_dir}")
            
            if proxy:
                args.append(f"--proxy-server={proxy}")
            
            args.append(f"--window-size={viewport_width},{viewport_height}")
            
            if user_agent:
                args.append(f"--user-agent={user_agent}")
            
            # Additional optimizations for AI chat interfaces
            args.extend([
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-accelerated-2d-canvas",
                "--disable-gpu",
            ])
            
            # Start browser with NoDriver
            browser = await nd.start(
                headless=headless,
                user_data_dir=user_data_dir,
                browser_args=args,
            )
            
            browser_id = str(id(browser))
            self._browsers[browser_id] = browser
            
            logger.info(f"Created browser instance: {browser_id}")
            return browser
            
        except Exception as e:
            logger.error(f"Failed to create browser: {e}")
            raise
    
    async def close_browser(self, browser: Any):
        """Close a browser instance."""
        try:
            browser.stop()
            
            # Remove from tracking
            browser_id = str(id(browser))
            if browser_id in self._browsers:
                del self._browsers[browser_id]
            
            logger.info(f"Closed browser: {browser_id}")
        except Exception as e:
            logger.error(f"Error closing browser: {e}")
    
    async def create_page(self, browser: Any) -> Any:
        """Create a new page in the browser."""
        try:
            page = await browser.get(f"about:blank")
            return page
        except Exception as e:
            logger.error(f"Failed to create page: {e}")
            raise
    
    async def navigate(self, page: Any, url: str, timeout: float = 30.0):
        """Navigate to a URL."""
        try:
            await page.get(url, timeout=timeout)
        except Exception as e:
            logger.error(f"Navigation failed: {e}")
            raise
    
    async def wait_for_selector(
        self,
        page: Any,
        selector: str,
        timeout: float = 30.0,
        state: str = "visible",
    ) -> Any:
        """Wait for an element to match the selector."""
        try:
            # NoDriver uses query_selector with wait
            element = await page.query_selector(selector, timeout=int(timeout * 1000))
            
            if state == "visible" and element:
                await element.wait_for(element.is_interactable())
            
            return element
        except Exception as e:
            logger.error(f"Wait for selector failed: {e}")
            raise
    
    async def click(
        self,
        page: Any,
        selector: str,
        delay: float = 0.0,
        button: str = "left",
    ):
        """Click an element."""
        try:
            element = await self.wait_for_selector(page, selector)
            
            if delay > 0:
                await asyncio.sleep(delay / 1000)
            
            await element.click()
        except Exception as e:
            logger.error(f"Click failed: {e}")
            raise
    
    async def fill(
        self,
        page: Any,
        selector: str,
        value: str,
        delay: float = 0.0,
    ):
        """Fill an input field with text."""
        try:
            element = await self.wait_for_selector(page, selector)
            await element.send_keys(value)
        except Exception as e:
            logger.error(f"Fill failed: {e}")
            raise
    
    async def type_text(
        self,
        page: Any,
        selector: str,
        text: str,
        delay: float = 50.0,
    ):
        """Type text character by character."""
        try:
            element = await self.wait_for_selector(page, selector)
            
            for char in text:
                await element.send_keys(char)
                if delay > 0:
                    await asyncio.sleep(delay / 1000)
        except Exception as e:
            logger.error(f"Type text failed: {e}")
            raise
    
    async def get_text(self, page: Any, selector: str) -> str:
        """Get text content of an element."""
        try:
            element = await self.wait_for_selector(page, selector)
            return await element.get_text()
        except Exception as e:
            logger.error(f"Get text failed: {e}")
            return ""
    
    async def get_html(self, page: Any, selector: Optional[str] = None) -> str:
        """Get HTML content of page or element."""
        try:
            if selector:
                element = await self.wait_for_selector(page, selector)
                return await element.get_html()
            else:
                return await page.get_content()
        except Exception as e:
            logger.error(f"Get HTML failed: {e}")
            return ""
    
    async def screenshot(
        self,
        page: Any,
        path: Optional[str] = None,
        full_page: bool = False,
    ) -> bytes:
        """Take a screenshot."""
        try:
            screenshot_bytes = await page.screenshot(full_page=full_page)
            
            if path:
                with open(path, "wb") as f:
                    f.write(screenshot_bytes)
            
            return screenshot_bytes
        except Exception as e:
            logger.error(f"Screenshot failed: {e}")
            raise
    
    async def evaluate(self, page: Any, script: str) -> Any:
        """Execute JavaScript in the page context."""
        try:
            result = await page.evaluate(script)
            return result
        except Exception as e:
            logger.error(f"Evaluate failed: {e}")
            raise
    
    async def upload_file(
        self,
        page: Any,
        selector: str,
        file_path: str,
    ):
        """Upload a file to an input element."""
        try:
            element = await self.wait_for_selector(page, selector)
            await element.send_file(file_path)
        except Exception as e:
            logger.error(f"File upload failed: {e}")
            raise
    
    async def wait_for_navigation(
        self,
        page: Any,
        timeout: float = 30.0,
        wait_until: str = "load",
    ):
        """Wait for navigation to complete."""
        try:
            await page.wait_for_load_state(wait_until, timeout=int(timeout * 1000))
        except Exception as e:
            logger.error(f"Wait for navigation failed: {e}")
            raise
    
    async def wait_for_timeout(self, page: Any, milliseconds: int):
        """Wait for a specified time."""
        await asyncio.sleep(milliseconds / 1000)
    
    async def get_cookies(self, browser: Any) -> List[Dict[str, Any]]:
        """Get all cookies from the browser."""
        try:
            # NoDriver cookie access via CDP
            page = await browser.get("about:blank")
            cookies = await page.cookies.get_all()
            return [c.__dict__ if hasattr(c, '__dict__') else c for c in cookies]
        except Exception as e:
            logger.error(f"Get cookies failed: {e}")
            return []
    
    async def add_cookie(self, browser: Any, cookie: Dict[str, Any]):
        """Add a cookie to the browser."""
        try:
            page = await browser.get("about:blank")
            await page.cookies.set(**cookie)
        except Exception as e:
            logger.error(f"Add cookie failed: {e}")
    
    async def get_current_url(self, page: Any) -> str:
        """Get the current page URL."""
        try:
            return page.url
        except Exception as e:
            logger.error(f"Get URL failed: {e}")
            return ""
    
    async def get_title(self, page: Any) -> str:
        """Get the current page title."""
        try:
            return await page.evaluate("document.title")
        except Exception as e:
            logger.error(f"Get title failed: {e}")
            return ""
    
    async def is_visible(self, page: Any, selector: str) -> bool:
        """Check if an element is visible."""
        try:
            element = await page.query_selector(selector)
            if element:
                return await element.is_visible()
            return False
        except Exception as e:
            logger.error(f"Is visible check failed: {e}")
            return False
    
    async def is_enabled(self, page: Any, selector: str) -> bool:
        """Check if an element is enabled."""
        try:
            element = await page.query_selector(selector)
            if element:
                return not await element.evaluate("el => el.disabled")
            return False
        except Exception as e:
            logger.error(f"Is enabled check failed: {e}")
            return False


# Factory function for creating the engine
def create_nodriver_engine(config: Optional[Any] = None) -> NoDriverEngine:
    """Create a NoDriver engine instance."""
    return NoDriverEngine(config=config)
