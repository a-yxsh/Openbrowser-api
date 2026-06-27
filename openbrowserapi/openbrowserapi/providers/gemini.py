"""Gemini Provider Plugin."""
import asyncio
from typing import Dict, List, Optional, Any, AsyncIterator
import logging
import time
from openbrowserapi.providers.base import ProviderPlugin, ProviderHealth, GenerationResult, StreamChunk

logger = logging.getLogger(__name__)

class GeminiProvider(ProviderPlugin):
    @property
    def name(self) -> str: return "gemini"
    @property
    def display_name(self) -> str: return "Gemini"
    @property
    def base_url(self) -> str: return "https://gemini.google.com"
    @property
    def supports_vision(self) -> bool: return True
    @property
    def supports_streaming(self) -> bool: return True
    @property
    def supports_files(self) -> bool: return True
    @property
    def models(self) -> List[str]: return ["gemini-1.5-pro", "gemini-1.5-flash"]
    
    async def initialize(self) -> bool: return True
    async def shutdown(self): pass
    
    async def login(self, page: Any, email: Optional[str] = None, password: Optional[str] = None) -> bool:
        try:
            await page.get(self.base_url)
            await asyncio.sleep(2)
            for _ in range(150):
                await asyncio.sleep(2)
                if await self._is_logged_in(page): return True
            return False
        except Exception as e:
            logger.error(f"Gemini login failed: {e}")
            return False
    
    async def _is_logged_in(self, page: Any) -> bool:
        try:
            el = await page.query_selector("textarea[placeholder*='message']", timeout=3000)
            return el is not None
        except: return False
    
    async def generate(self, page: Any, prompt: str, images: Optional[List[str]] = None, files: Optional[List[str]] = None, system_prompt: Optional[str] = None, temperature: Optional[float] = None, max_tokens: Optional[int] = None) -> GenerationResult:
        start_time = time.time()
        try:
            textarea = await page.query_selector("textarea")
            if textarea: await textarea.send_keys(prompt)
            await page.evaluate("document.querySelector('textarea')?.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true}))")
            response_text = await self._wait_for_response(page)
            return GenerationResult(text=response_text, markdown=response_text, model="gemini-1.5-pro", metadata={"duration_ms": (time.time() - start_time) * 1000, "provider": self.name})
        except Exception as e:
            logger.error(f"Gemini generation failed: {e}")
            raise
    
    async def stream(self, page: Any, prompt: str, images: Optional[List[str]] = None, files: Optional[List[str]] = None, system_prompt: Optional[str] = None) -> AsyncIterator[StreamChunk]:
        index = 0
        last_text = ""
        while True:
            current_text = await self._get_current_response(page)
            if current_text and len(current_text) > len(last_text):
                yield StreamChunk(content=current_text[len(last_text):], index=index)
                index += 1
                last_text = current_text
            if await self._is_generation_complete(page): break
            await asyncio.sleep(0.1)
        yield StreamChunk(content="", index=index, finish_reason="stop")
    
    async def health(self, page: Any) -> ProviderHealth:
        if await self._is_logged_in(page): return ProviderHealth(healthy=True, message="Session valid", session_valid=True)
        return ProviderHealth(healthy=False, message="Not logged in", requires_login=True, session_valid=False)
    
    async def reset(self, page: Any): pass
    async def upload_file(self, page: Any, file_path: str) -> bool: return False
    async def close(self, page: Any): pass
    async def _wait_for_response(self, page: Any, timeout: float = 60.0) -> str:
        start = time.time()
        while time.time() - start < timeout:
            if await self._is_generation_complete(page): return await self._get_current_response(page)
            await asyncio.sleep(0.2)
        return await self._get_current_response(page)
    async def _get_current_response(self, page: Any) -> str:
        try:
            el = await page.query_selector("article:last-of-type p", timeout=2000)
            return await el.get_text() if el else ""
        except: return ""
    async def _is_generation_complete(self, page: Any) -> bool:
        try:
            stop_btn = await page.query_selector("button[aria-label*='Stop']", timeout=1000)
            return stop_btn is None
        except: return True
