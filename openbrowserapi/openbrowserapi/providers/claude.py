"""
Claude Provider Plugin.

Implements browser automation for Claude (claude.ai).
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


class ClaudeProvider(ProviderPlugin):
    """Provider plugin for Claude."""
    
    @property
    def name(self) -> str:
        return "claude"
    
    @property
    def display_name(self) -> str:
        return "Claude"
    
    @property
    def base_url(self) -> str:
        return "https://claude.ai"
    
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
        return ["claude-3-5-sonnet", "claude-3-opus", "claude-3-sonnet", "claude-3-haiku"]
    
    async def initialize(self) -> bool:
        logger.info("Initializing Claude provider")
        return True
    
    async def shutdown(self):
        logger.info("Shutting down Claude provider")
    
    async def login(self, page: Any, email: Optional[str] = None, password: Optional[str] = None) -> bool:
        try:
            await page.get(self.base_url)
            await asyncio.sleep(2)
            
            if await self._is_logged_in(page):
                return True
            
            max_wait = 300
            wait_interval = 2
            
            for _ in range(int(max_wait / wait_interval)):
                await asyncio.sleep(wait_interval)
                if await self._is_logged_in(page):
                    return True
            
            return False
        except Exception as e:
            logger.error(f"Claude login failed: {e}")
            return False
    
    async def _is_logged_in(self, page: Any) -> bool:
        try:
            selectors = [
                "button[aria-label*='New Chat']",
                ".chat-input textarea",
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
        start_time = time.time()
        
        try:
            current_url = await page.evaluate("window.location.href")
            if "chat" not in current_url:
                await page.get(f"{self.base_url}/")
                await asyncio.sleep(1)
            
            if images or files:
                await self._upload_files(page, images or files)
            
            textarea_selector = ".chat-input textarea"
            await self._type_message(page, textarea_selector, prompt)
            await self._send_message(page)
            
            response_text = await self._wait_for_response(page)
            duration_ms = (time.time() - start_time) * 1000
            
            return GenerationResult(
                text=response_text,
                markdown=response_text,
                model="claude-3-5-sonnet",
                metadata={"duration_ms": duration_ms, "provider": self.name}
            )
        except Exception as e:
            logger.error(f"Claude generation failed: {e}")
            raise
    
    async def stream(
        self,
        page: Any,
        prompt: str,
        images: Optional[List[str]] = None,
        files: Optional[List[str]] = None,
        system_prompt: Optional[str] = None,
    ) -> AsyncIterator[StreamChunk]:
        try:
            current_url = await page.evaluate("window.location.href")
            if "chat" not in current_url:
                await page.get(f"{self.base_url}/")
                await asyncio.sleep(1)
            
            if images or files:
                await self._upload_files(page, images or files)
            
            textarea_selector = ".chat-input textarea"
            await self._type_message(page, textarea_selector, prompt)
            await self._send_message(page)
            
            index = 0
            last_text = ""
            
            while True:
                current_text = await self._get_current_response(page)
                if current_text and len(current_text) > len(last_text):
                    new_content = current_text[len(last_text):]
                    yield StreamChunk(content=new_content, index=index, metadata={"timestamp": time.time()})
                    index += 1
                    last_text = current_text
                
                if await self._is_generation_complete(page):
                    break
                await asyncio.sleep(0.1)
            
            yield StreamChunk(content="", index=index, finish_reason="stop")
        except Exception as e:
            logger.error(f"Claude streaming failed: {e}")
            raise
    
    async def health(self, page: Any) -> ProviderHealth:
        try:
            if await self._is_logged_in(page):
                return ProviderHealth(healthy=True, message="Session valid", session_valid=True)
            else:
                return ProviderHealth(healthy=False, message="Not logged in", requires_login=True, session_valid=False)
        except Exception as e:
            return ProviderHealth(healthy=False, message=f"Health check failed: {e}", error=str(e))
    
    async def reset(self, page: Any):
        try:
            new_chat_btn = "button[aria-label*='New Chat']"
            await page.click(new_chat_btn)
            await asyncio.sleep(0.5)
        except Exception as e:
            logger.warning(f"Failed to reset Claude: {e}")
    
    async def upload_file(self, page: Any, file_path: str) -> bool:
        try:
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
        pass
    
    async def _type_message(self, page: Any, selector: str, message: str):
        try:
            textarea = await page.query_selector(selector)
            if textarea:
                await textarea.send_keys(message)
        except Exception as e:
            logger.error(f"Failed to type message: {e}")
            raise
    
    async def _send_message(self, page: Any):
        try:
            textarea = await page.query_selector("textarea")
            if textarea:
                await page.evaluate("""
                    const textarea = document.querySelector('textarea');
                    const enterEvent = new KeyboardEvent('keydown', {key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true});
                    textarea.dispatchEvent(enterEvent);
                """)
        except Exception as e:
            logger.error(f"Failed to send message: {e}")
    
    async def _wait_for_response(self, page: Any, timeout: float = 60.0) -> str:
        start = time.time()
        while time.time() - start < timeout:
            if await self._is_generation_complete(page):
                return await self._get_current_response(page)
            await asyncio.sleep(0.2)
        return await self._get_current_response(page)
    
    async def _get_current_response(self, page: Any) -> str:
        try:
            selectors = ["article:last-of-type .prose", "article:last-of-type p"]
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
        try:
            try:
                stop_btn = await page.query_selector("button[aria-label*='Stop']", timeout=1000)
                if stop_btn:
                    return False
            except:
                pass
            return True
        except:
            return True
    
    async def _upload_files(self, page: Any, file_paths: List[str]):
        for file_path in file_paths:
            await self.upload_file(page, file_path)
            await asyncio.sleep(0.5)
