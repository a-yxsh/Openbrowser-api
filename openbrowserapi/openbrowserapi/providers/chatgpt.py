"""
ChatGPT Provider Plugin.

Implements browser automation for ChatGPT (chat.openai.com).
"""

import asyncio
from typing import Dict, List, Optional, Any, AsyncIterator
import logging
import time

from openbrowserapi.providers.base import (
    ProviderPlugin,
    ProviderHealth,
    GenerationResult,
    StreamChunk,
)

logger = logging.getLogger(__name__)


class ChatGPTProvider(ProviderPlugin):
    """
    Provider plugin for ChatGPT.
    
    Handles:
    - Session management via persistent profile
    - Prompt submission
    - Response extraction
    - Streaming support
    - Vision (GPT-4V)
    """
    
    @property
    def name(self) -> str:
        return "chatgpt"
    
    @property
    def display_name(self) -> str:
        return "ChatGPT"
    
    @property
    def base_url(self) -> str:
        return "https://chat.openai.com"
    
    @property
    def supports_vision(self) -> bool:
        return True
    
    @property
    def supports_streaming(self) -> bool:
        return True
    
    @property
    def supports_files(self) -> bool:
        return True
    
    @property
    def models(self) -> List[str]:
        return ["gpt-4o", "gpt-4", "gpt-3.5-turbo", "o1-preview", "o1-mini"]
    
    async def initialize(self) -> bool:
        """Initialize the ChatGPT provider."""
        logger.info("Initializing ChatGPT provider")
        return True
    
    async def shutdown(self):
        """Shutdown the ChatGPT provider."""
        logger.info("Shutting down ChatGPT provider")
    
    async def login(self, page: Any, email: Optional[str] = None, password: Optional[str] = None) -> bool:
        """
        Handle ChatGPT login.
        
        For ChatGPT, we rely on manual login through the browser.
        The profile persists in the user data directory.
        """
        try:
            # Navigate to ChatGPT
            await page.get(self.base_url)
            await asyncio.sleep(2)
            
            # Check if already logged in
            if await self._is_logged_in(page):
                logger.info("Already logged in to ChatGPT")
                return True
            
            # Wait for user to manually log in
            logger.info("Waiting for manual login to ChatGPT...")
            
            max_wait = 300  # 5 minutes
            wait_interval = 2
            
            for _ in range(int(max_wait / wait_interval)):
                await asyncio.sleep(wait_interval)
                
                if await self._is_logged_in(page):
                    logger.info("ChatGPT login successful")
                    return True
            
            logger.warning("ChatGPT login timeout")
            return False
            
        except Exception as e:
            logger.error(f"ChatGPT login failed: {e}")
            return False
    
    async def _is_logged_in(self, page: Any) -> bool:
        """Check if user is logged in to ChatGPT."""
        try:
            # Look for elements that indicate logged-in state
            # This could be the new chat button or user avatar
            selectors = [
                "nav a[href='/']",  # New chat link
                "[data-testid='account-button']",  # Account button
                "textarea[placeholder*='Message']",  # Message input
            ]
            
            for selector in selectors:
                try:
                    element = await page.query_selector(selector, timeout=3000)
                    if element:
                        return True
                except:
                    continue
            
            return False
        except:
            return False
    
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
        """Generate a response from ChatGPT."""
        start_time = time.time()
        
        try:
            # Navigate to chat if needed
            current_url = await page.evaluate("window.location.href")
            if "chat" not in current_url:
                await page.get(f"{self.base_url}/")
                await asyncio.sleep(1)
            
            # Set system prompt if provided (via settings or first message)
            if system_prompt:
                # ChatGPT doesn't have direct system prompt UI in web interface
                # We prepend it to the user message
                prompt = f"System instruction: {system_prompt}\n\n{prompt}"
            
            # Upload images/files if provided
            if images or files:
                await self._upload_files(page, images or files)
            
            # Type the prompt
            textarea_selector = "textarea[placeholder*='Message']"
            await self._type_message(page, textarea_selector, prompt)
            
            # Click send or press enter
            await self._send_message(page)
            
            # Wait for and extract response
            response_text = await self._wait_for_response(page)
            
            duration_ms = (time.time() - start_time) * 1000
            
            return GenerationResult(
                text=response_text,
                markdown=response_text,  # ChatGPT responses are typically markdown
                model="gpt-4o",  # Default model
                metadata={
                    "duration_ms": duration_ms,
                    "provider": self.name,
                }
            )
            
        except Exception as e:
            logger.error(f"ChatGPT generation failed: {e}")
            raise
    
    async def stream(
        self,
        page: Any,
        prompt: str,
        images: Optional[List[str]] = None,
        files: Optional[List[str]] = None,
        system_prompt: Optional[str] = None,
    ) -> AsyncIterator[StreamChunk]:
        """Stream a response from ChatGPT."""
        try:
            # Similar setup as generate
            current_url = await page.evaluate("window.location.href")
            if "chat" not in current_url:
                await page.get(f"{self.base_url}/")
                await asyncio.sleep(1)
            
            if system_prompt:
                prompt = f"System instruction: {system_prompt}\n\n{prompt}"
            
            if images or files:
                await self._upload_files(page, images or files)
            
            textarea_selector = "textarea[placeholder*='Message']"
            await self._type_message(page, textarea_selector, prompt)
            await self._send_message(page)
            
            # Stream the response
            index = 0
            last_text = ""
            
            while True:
                current_text = await self._get_current_response(page)
                
                if current_text and len(current_text) > len(last_text):
                    new_content = current_text[len(last_text):]
                    yield StreamChunk(
                        content=new_content,
                        index=index,
                        metadata={"timestamp": time.time()}
                    )
                    index += 1
                    last_text = current_text
                
                # Check if generation is complete
                if await self._is_generation_complete(page):
                    break
                
                await asyncio.sleep(0.1)
            
            yield StreamChunk(
                content="",
                index=index,
                finish_reason="stop",
            )
            
        except Exception as e:
            logger.error(f"ChatGPT streaming failed: {e}")
            raise
    
    async def health(self, page: Any) -> ProviderHealth:
        """Check ChatGPT session health."""
        try:
            if await self._is_logged_in(page):
                return ProviderHealth(
                    healthy=True,
                    message="Session valid",
                    session_valid=True,
                )
            else:
                return ProviderHealth(
                    healthy=False,
                    message="Not logged in",
                    requires_login=True,
                    session_valid=False,
                )
        except Exception as e:
            return ProviderHealth(
                healthy=False,
                message=f"Health check failed: {e}",
                error=str(e),
            )
    
    async def reset(self, page: Any):
        """Reset ChatGPT conversation."""
        try:
            # Click new chat button
            new_chat_btn = 'nav a[href="/"]'
            await page.click(new_chat_btn)
            await asyncio.sleep(0.5)
        except Exception as e:
            logger.warning(f"Failed to reset ChatGPT: {e}")
    
    async def upload_file(self, page: Any, file_path: str) -> bool:
        """Upload a file to ChatGPT."""
        try:
            # Find file input and upload
            file_input = await page.query_selector('input[type="file"]')
            if file_input:
                await file_input.send_file(file_path)
                await asyncio.sleep(1)
                return True
            return False
        except Exception as e:
            logger.error(f"File upload failed: {e}")
            return False
    
    async def close(self, page: Any):
        """Close ChatGPT session."""
        # No specific cleanup needed for ChatGPT
        pass
    
    async def _type_message(self, page: Any, selector: str, message: str):
        """Type a message into the chat input."""
        try:
            textarea = await page.query_selector(selector)
            if textarea:
                await textarea.send_keys(message)
        except Exception as e:
            logger.error(f"Failed to type message: {e}")
            raise
    
    async def _send_message(self, page: Any):
        """Send the message."""
        try:
            # Press Enter to send
            textarea = await page.query_selector("textarea")
            if textarea:
                await page.evaluate("""
                    const textarea = document.querySelector('textarea');
                    const enterEvent = new KeyboardEvent('keydown', {
                        key: 'Enter',
                        code: 'Enter',
                        keyCode: 13,
                        bubbles: true
                    });
                    textarea.dispatchEvent(enterEvent);
                """)
        except Exception as e:
            logger.error(f"Failed to send message: {e}")
    
    async def _wait_for_response(self, page: Any, timeout: float = 60.0) -> str:
        """Wait for response to complete and extract it."""
        start = time.time()
        
        while time.time() - start < timeout:
            if await self._is_generation_complete(page):
                return await self._get_current_response(page)
            await asyncio.sleep(0.2)
        
        # Return partial response on timeout
        return await self._get_current_response(page)
    
    async def _get_current_response(self, page: Any) -> str:
        """Get the current response text."""
        try:
            # Find the latest assistant message
            selectors = [
                "article:last-of-type .markdown",
                "article:last-of-type p",
                ".text-content",
            ]
            
            for selector in selectors:
                try:
                    element = await page.query_selector(selector, timeout=2000)
                    if element:
                        text = await element.get_text()
                        if text.strip():
                            return text.strip()
                except:
                    continue
            
            return ""
        except Exception as e:
            logger.error(f"Failed to get response: {e}")
            return ""
    
    async def _is_generation_complete(self, page: Any) -> bool:
        """Check if response generation is complete."""
        try:
            # Look for the stop indicator or regenerate button
            selectors = [
                ".stop-button",  # Stop generating button visible during generation
                "button[aria-label*='Regenerate']",  # Regenerate appears when done
            ]
            
            # If we can find a regenerate button but no stop button, generation is complete
            try:
                stop_btn = await page.query_selector(".stop-button", timeout=1000)
                if stop_btn:
                    return False
            except:
                pass
            
            try:
                regen_btn = await page.query_selector("button[aria-label*='Regenerate']", timeout=1000)
                if regen_btn:
                    return True
            except:
                pass
            
            # Alternative: check if cursor is gone
            try:
                cursor = await page.query_selector(".cursor-blink", timeout=1000)
                if cursor:
                    return False
            except:
                return True
            
            return True
            
        except:
            return True
    
    async def _upload_files(self, page: Any, file_paths: List[str]):
        """Upload files to ChatGPT."""
        for file_path in file_paths:
            await self.upload_file(page, file_path)
            await asyncio.sleep(0.5)
