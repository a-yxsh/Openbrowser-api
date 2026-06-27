"""
Main Browser interface for OpenBrowserAPI.

This is the primary entry point for developers. It provides a simple,
clean API that hides all browser automation complexity.
"""

import asyncio
import time
from typing import Dict, List, Optional, Any, Union, AsyncIterator
from pathlib import Path
import logging

from openbrowserapi.core.config import Config, DEFAULT_CONFIG
from openbrowserapi.core.response import Response, StreamChunk, StreamingResponse, FinishReason
from openbrowserapi.core.worker import Worker, WorkerPool, WorkerState
from openbrowserapi.browser.engines.nodriver import NoDriverEngine
from openbrowserapi.providers.base import ProviderPlugin
from openbrowserapi.providers.registry import ProviderRegistry

logger = logging.getLogger(__name__)


class Browser:
    """
    Main browser interface for OpenBrowserAPI.
    
    This class provides the primary API for interacting with AI providers
    through browser automation. All browser complexity is hidden behind
    a simple, clean interface.
    
    Example usage:
        browser = Browser()
        
        # Simple generation
        response = browser.generate(
            provider="chatgpt",
            prompt="Explain quantum computing."
        )
        
        # Streaming
        for chunk in browser.stream(provider="claude", prompt="Write a poem"):
            print(chunk, end="", flush=True)
        
        # With images
        response = browser.generate(
            provider="gemini",
            prompt="Describe this image",
            images=["/path/to/image.png"]
        )
    """
    
    def __init__(
        self,
        config: Optional[Config] = None,
        headless: bool = True,
        debug: bool = False,
        max_workers: int = 5,
    ):
        """
        Initialize the Browser.
        
        Args:
            config: Configuration object (uses defaults if None)
            headless: Run browsers in headless mode
            debug: Enable debug mode (visible browsers, verbose logging)
            max_workers: Maximum number of concurrent browser workers
        """
        self.config = config or DEFAULT_CONFIG
        
        # Override config with constructor parameters
        if debug:
            self.config.engine.headless = False
            self.config.engine.debug = True
            self.config.observability.log_level = "DEBUG"
        else:
            self.config.engine.headless = headless
        
        self._engine: Optional[NoDriverEngine] = None
        self._worker_pool: Optional[WorkerPool] = None
        self._provider_registry = ProviderRegistry()
        self._initialized = False
        self._async_initialized = False
    
    def _sync_wrapper(self, coro):
        """Wrapper to run async code synchronously."""
        try:
            loop = asyncio.get_running_loop()
            # If we're already in an async context, create a task
            return asyncio.ensure_future(coro)
        except RuntimeError:
            # No running loop, create a new one
            return asyncio.run(coro)
    
    async def initialize_async(self):
        """Initialize the browser asynchronously."""
        if self._initialized:
            return
        
        logger.info("Initializing OpenBrowserAPI...")
        
        # Initialize browser engine
        self._engine = NoDriverEngine(config=self.config)
        await self._engine.initialize()
        
        # Initialize worker pool
        self._worker_pool = WorkerPool(
            max_workers=self.config.worker_pool.max_workers,
            min_workers=self.config.worker_pool.min_workers,
            idle_timeout=self.config.worker_pool.idle_timeout,
            max_lifetime=self.config.worker_pool.max_lifetime,
            engine=self._engine,
            config=self.config,
        )
        await self._worker_pool.start()
        
        # Register built-in providers
        self._register_builtin_providers()
        
        self._initialized = True
        self._async_initialized = True
        logger.info("OpenBrowserAPI initialized successfully")
    
    def initialize(self):
        """Initialize the browser synchronously."""
        return self._sync_wrapper(self.initialize_async())
    
    def _register_builtin_providers(self):
        """Register all built-in provider plugins."""
        # Import and register providers
        from openbrowserapi.providers.chatgpt import ChatGPTProvider
        from openbrowserapi.providers.claude import ClaudeProvider
        from openbrowserapi.providers.gemini import GeminiProvider
        from openbrowserapi.providers.qwen import QwenProvider
        from openbrowserapi.providers.kimi import KimiProvider
        from openbrowserapi.providers.perplexity import PerplexityProvider
        from openbrowserapi.providers.deepseek import DeepSeekProvider
        from openbrowserapi.providers.glm import GLMProvider
        
        # Grok may need special handling due to X/Twitter auth
        # from openbrowserapi.providers.grok import GrokProvider
        
        providers = [
            ChatGPTProvider(),
            ClaudeProvider(),
            GeminiProvider(),
            QwenProvider(),
            KimiProvider(),
            PerplexityProvider(),
            DeepSeekProvider(),
            GLMProvider(),
        ]
        
        for provider in providers:
            self._provider_registry.register(provider)
    
    async def generate_async(
        self,
        prompt: str,
        provider: str = "chatgpt",
        model: Optional[str] = None,
        images: Optional[List[str]] = None,
        files: Optional[List[str]] = None,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        timeout: float = 120.0,
        retry_count: int = 3,
    ) -> Response:
        """
        Generate a response from an AI provider.
        
        Args:
            prompt: The input prompt/message
            provider: Provider name (chatgpt, claude, gemini, etc.)
            model: Model name (optional, provider-specific)
            images: List of image file paths for vision
            files: List of file paths to upload
            system_prompt: System prompt/instruction
            temperature: Sampling temperature (if supported)
            max_tokens: Maximum tokens (if supported)
            timeout: Request timeout in seconds
            retry_count: Number of retries on failure
            
        Returns:
            Response object with generated text and metadata
        """
        if not self._async_initialized:
            await self.initialize_async()
        
        start_time = time.time()
        
        # Get provider plugin
        provider_plugin = self._provider_registry.get(provider)
        if not provider_plugin:
            return Response.error_response(
                provider=provider,
                error=f"Unknown provider: {provider}",
            )
        
        # Acquire worker
        try:
            worker = await self._worker_pool.acquire(provider, timeout=30.0)
        except TimeoutError as e:
            return Response.error_response(
                provider=provider,
                error=f"No worker available: {str(e)}",
            )
        
        # Attach provider plugin to worker
        worker.provider_plugin = provider_plugin
        
        last_error = None
        for attempt in range(retry_count + 1):
            try:
                # Check session health
                health = await provider_plugin.health(worker.page)
                if not health.healthy:
                    logger.warning(f"Provider {provider} session unhealthy: {health.message}")
                    
                    # Attempt recovery
                    if health.requires_login:
                        logger.info(f"Opening browser for manual login to {provider}")
                        await self._handle_manual_login(provider)
                
                # Execute generation
                result = await worker.execute(
                    prompt=prompt,
                    images=images or files,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                
                # Calculate duration
                duration_ms = (time.time() - start_time) * 1000
                
                # Create response
                response = Response(
                    text=result.text,
                    markdown=result.markdown,
                    provider=provider,
                    model=model or result.model,
                    finish_reason=result.finish_reason,
                    metadata=result.metadata,
                )
                response.metadata.duration_ms = duration_ms
                response.metadata.worker_id = worker.id
                response.metadata.profile_path = worker.profile_path
                
                return response
                
            except Exception as e:
                last_error = e
                logger.warning(f"Attempt {attempt + 1}/{retry_count + 1} failed: {e}")
                
                if attempt < retry_count:
                    # Wait before retry with exponential backoff
                    await asyncio.sleep(min(2 ** attempt, 10))
                    
                    # Try to recover worker
                    try:
                        await worker.cleanup()
                        worker = await self._worker_pool.acquire(provider, timeout=10.0)
                        worker.provider_plugin = provider_plugin
                    except Exception:
                        break
        
        # All retries exhausted
        error_msg = f"All {retry_count + 1} attempts failed. Last error: {last_error}"
        logger.error(error_msg)
        
        return Response.error_response(
            provider=provider,
            error=error_msg,
        )
    
    def generate(
        self,
        prompt: str,
        provider: str = "chatgpt",
        model: Optional[str] = None,
        images: Optional[List[str]] = None,
        files: Optional[List[str]] = None,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        timeout: float = 120.0,
        retry_count: int = 3,
    ) -> Response:
        """
        Synchronous version of generate_async.
        
        This is the main method developers will use.
        """
        coro = self.generate_async(
            prompt=prompt,
            provider=provider,
            model=model,
            images=images,
            files=files,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            retry_count=retry_count,
        )
        return self._sync_wrapper(coro)
    
    async def stream_async(
        self,
        prompt: str,
        provider: str = "chatgpt",
        model: Optional[str] = None,
        images: Optional[List[str]] = None,
        files: Optional[List[str]] = None,
        timeout: float = 120.0,
    ) -> AsyncIterator[StreamChunk]:
        """
        Stream a response from an AI provider.
        
        Args:
            prompt: The input prompt/message
            provider: Provider name
            model: Model name (optional)
            images: List of image file paths
            files: List of file paths
            timeout: Request timeout in seconds
            
        Yields:
            StreamChunk objects containing incremental text
        """
        if not self._async_initialized:
            await self.initialize_async()
        
        provider_plugin = self._provider_registry.get(provider)
        if not provider_plugin:
            raise ValueError(f"Unknown provider: {provider}")
        
        worker = await self._worker_pool.acquire(provider, timeout=30.0)
        worker.provider_plugin = provider_plugin
        
        try:
            async for chunk in worker.stream(
                prompt=prompt,
                images=images or files,
            ):
                yield chunk
        finally:
            await self._worker_pool.release(worker)
    
    def stream(
        self,
        prompt: str,
        provider: str = "chatgpt",
        model: Optional[str] = None,
        images: Optional[List[str]] = None,
        files: Optional[List[str]] = None,
        timeout: float = 120.0,
    ) -> StreamingResponse:
        """
        Synchronous streaming generator.
        
        Example:
            for chunk in browser.stream(provider="claude", prompt="Write a story"):
                print(chunk.content, end="", flush=True)
        """
        async_gen = self.stream_async(
            prompt=prompt,
            provider=provider,
            model=model,
            images=images,
            files=files,
            timeout=timeout,
        )
        
        # Convert async generator to sync generator
        def sync_wrapper():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                while True:
                    try:
                        chunk = loop.run_until_complete(async_gen.__anext__())
                        yield chunk
                    except StopAsyncIteration:
                        break
            finally:
                loop.close()
        
        return StreamingResponse(sync_wrapper(), provider=provider, model=model)
    
    async def _handle_manual_login(self, provider: str):
        """Handle manual login by opening a visible browser."""
        # Create a temporary visible browser for login
        from openbrowserapi.browser.engines.nodriver import NoDriverEngine
        
        temp_engine = NoDriverEngine(config=self.config)
        await temp_engine.initialize()
        
        # Override headless for login
        browser = await temp_engine.create_browser(
            headless=False,
            user_data_dir=self.config.get_profile_path(provider),
        )
        
        page = await temp_engine.create_page(browser)
        
        # Navigate to provider
        provider_urls = {
            "chatgpt": "https://chat.openai.com",
            "claude": "https://claude.ai",
            "gemini": "https://gemini.google.com",
            "qwen": "https://chat.qwen.ai",
            "kimi": "https://kimi.moonshot.cn",
            "perplexity": "https://www.perplexity.ai",
            "deepseek": "https://chat.deepseek.com",
            "glm": "https://chatglm.cn",
        }
        
        url = provider_urls.get(provider, "https://chat.openai.com")
        await temp_engine.navigate(page, url)
        
        print(f"\n{'='*60}")
        print(f"Please log in to {provider} in the browser window.")
        print("The application will continue once you're logged in.")
        print(f"{'='*60}\n")
        
        # Wait for user to log in (simple polling approach)
        # In production, this would be more sophisticated
        max_wait = 300  # 5 minutes
        wait_interval = 2
        
        for _ in range(int(max_wait / wait_interval)):
            await asyncio.sleep(wait_interval)
            
            # Check if logged in (provider-specific check)
            # This is simplified - each provider would have its own check
            current_url = await temp_engine.get_current_url(page)
            
            # If we're no longer on login page, assume success
            if "login" not in current_url.lower() and "auth" not in current_url.lower():
                print("Login detected! Continuing...")
                break
        
        await temp_engine.close_browser(browser)
        await temp_engine.shutdown()
    
    async def health_async(self, provider: str) -> Dict[str, Any]:
        """Check health status of a provider."""
        if not self._async_initialized:
            await self.initialize_async()
        
        provider_plugin = self._provider_registry.get(provider)
        if not provider_plugin:
            return {"healthy": False, "error": f"Unknown provider: {provider}"}
        
        # Acquire worker for health check
        worker = await self._worker_pool.acquire(provider, timeout=10.0)
        
        try:
            health = await provider_plugin.health(worker.page)
            return {
                "healthy": health.healthy,
                "message": health.message,
                "requires_login": health.requires_login,
                "session_valid": health.session_valid,
            }
        finally:
            await self._worker_pool.release(worker)
    
    def health(self, provider: str) -> Dict[str, Any]:
        """Synchronous health check."""
        coro = self.health_async(provider)
        return self._sync_wrapper(coro)
    
    def get_provider_status(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all registered providers."""
        status = {}
        for name, plugin in self._provider_registry.providers.items():
            status[name] = {
                "registered": True,
                "enabled": plugin.enabled,
                "supports_vision": plugin.supports_vision,
                "supports_streaming": plugin.supports_streaming,
                "supports_files": plugin.supports_files,
            }
        return status
    
    async def shutdown_async(self):
        """Shutdown the browser and cleanup resources."""
        logger.info("Shutting down OpenBrowserAPI...")
        
        if self._worker_pool:
            await self._worker_pool.stop()
        
        if self._engine:
            await self._engine.shutdown()
        
        self._initialized = False
        self._async_initialized = False
        logger.info("OpenBrowserAPI shutdown complete")
    
    def shutdown(self):
        """Synchronous shutdown."""
        return self._sync_wrapper(self.shutdown_async())
    
    def __enter__(self):
        """Context manager entry."""
        self.initialize()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.shutdown()
    
    def __del__(self):
        """Destructor - ensure cleanup."""
        if self._initialized:
            try:
                self.shutdown()
            except Exception:
                pass
