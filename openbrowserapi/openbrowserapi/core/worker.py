"""
Worker management for OpenBrowserAPI.

Workers are temporary browser instances that:
- Load persistent profiles
- Execute single requests
- Are destroyed after completion
- Provide isolation between requests
"""

import asyncio
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Any, Callable
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class WorkerState(str, Enum):
    """States in the worker lifecycle."""
    
    PENDING = "pending"
    SPAWNING = "spawning"
    LOADING_PROFILE = "loading_profile"
    READY = "ready"
    BUSY = "busy"
    CLEANING_UP = "cleaning_up"
    DESTROYED = "destroyed"
    ERROR = "error"


@dataclass
class WorkerMetrics:
    """Metrics collected during worker lifetime."""
    
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    ready_at: Optional[float] = None
    busy_at: Optional[float] = None
    idle_at: Optional[float] = None
    destroyed_at: Optional[float] = None
    
    requests_handled: int = 0
    total_busy_time_ms: float = 0.0
    total_idle_time_ms: float = 0.0
    errors: int = 0
    retries: int = 0
    
    # Browser-specific metrics
    page_load_time_ms: float = 0.0
    navigation_count: int = 0
    screenshot_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "created_at": self.created_at,
            "started_at": self.started_at,
            "ready_at": self.ready_at,
            "busy_at": self.busy_at,
            "idle_at": self.idle_at,
            "destroyed_at": self.destroyed_at,
            "requests_handled": self.requests_handled,
            "total_busy_time_ms": self.total_busy_time_ms,
            "total_idle_time_ms": self.total_idle_time_ms,
            "errors": self.errors,
            "retries": self.retries,
            "page_load_time_ms": self.page_load_time_ms,
            "navigation_count": self.navigation_count,
            "screenshot_count": self.screenshot_count,
        }


@dataclass
class WorkerObservability:
    """Observability data for debugging and monitoring."""
    
    logs: List[str] = field(default_factory=list)
    screenshots: List[str] = field(default_factory=list)
    dom_snapshots: List[str] = field(default_factory=list)
    network_logs: List[Dict[str, Any]] = field(default_factory=list)
    console_logs: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    execution_trace: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_log(self, message: str, level: str = "INFO"):
        timestamp = time.time()
        self.logs.append(f"[{timestamp:.3f}] [{level}] {message}")
    
    def add_screenshot(self, path: str):
        self.screenshots.append(path)
    
    def add_dom_snapshot(self, html: str):
        self.dom_snapshots.append(html[:10000])  # Limit size
    
    def add_execution_trace(self, action: str, details: Dict[str, Any]):
        self.execution_trace.append({
            "timestamp": time.time(),
            "action": action,
            "details": details,
        })
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "logs": self.logs[-100:],  # Last 100 logs
            "screenshot_count": len(self.screenshots),
            "dom_snapshot_count": len(self.dom_snapshots),
            "network_log_count": len(self.network_logs),
            "console_log_count": len(self.console_logs),
            "error_count": len(self.errors),
            "execution_trace": self.execution_trace[-50:],  # Last 50 actions
        }


class Worker:
    """
    A temporary browser worker instance.
    
    Workers follow a strict lifecycle:
    1. Spawn - Create browser instance
    2. Load Profile - Load persistent profile data
    3. Ready - Wait for work
    4. Busy - Execute request
    5. Cleanup - Clean up resources
    6. Destroy - Terminate browser instance
    """
    
    def __init__(
        self,
        worker_id: Optional[str] = None,
        provider: Optional[str] = None,
        engine: Optional[Any] = None,
        config: Optional[Any] = None,
    ):
        self.id = worker_id or str(uuid.uuid4())[:8]
        self.provider = provider
        self.engine = engine
        self.config = config
        
        self.state = WorkerState.PENDING
        self.browser = None
        self.page = None
        self.profile_path: Optional[str] = None
        
        self.metrics = WorkerMetrics()
        self.obs = WorkerObservability()
        
        self._lock = asyncio.Lock()
        self._cleanup_called = False
    
    async def spawn(self) -> bool:
        """Spawn the browser instance."""
        try:
            self.state = WorkerState.SPAWNING
            self.metrics.started_at = time.time()
            
            self.obs.add_log(f"Worker {self.id} spawning")
            
            if self.engine is None:
                raise ValueError("No browser engine configured")
            
            # Get browser instance from engine
            self.browser = await self.engine.create_browser(
                headless=self.config.engine.headless if self.config else True,
                user_data_dir=self.profile_path,
            )
            
            self.obs.add_execution_trace("spawn", {
                "headless": self.config.engine.headless if self.config else True,
                "profile_path": self.profile_path,
            })
            
            logger.info(f"Worker {self.id} spawned successfully")
            return True
            
        except Exception as e:
            self.state = WorkerState.ERROR
            self.metrics.errors += 1
            self.obs.add_log(f"Failed to spawn worker: {e}", "ERROR")
            logger.error(f"Worker {self.id} failed to spawn: {e}")
            return False
    
    async def load_profile(self, profile_path: str) -> bool:
        """Load a persistent profile."""
        try:
            self.state = WorkerState.LOADING_PROFILE
            self.profile_path = profile_path
            
            self.obs.add_log(f"Loading profile from {profile_path}")
            
            # Ensure profile directory exists
            Path(profile_path).mkdir(parents=True, exist_ok=True)
            
            # Navigate to provider URL with profile
            if self.browser and hasattr(self, 'page'):
                await self.page.goto(self._get_provider_url())
                
                self.metrics.navigation_count += 1
                
                # Wait for page to be ready
                await self._wait_for_page_ready()
            
            self.obs.add_execution_trace("load_profile", {
                "profile_path": profile_path,
            })
            
            logger.info(f"Worker {self.id} loaded profile from {profile_path}")
            return True
            
        except Exception as e:
            self.state = WorkerState.ERROR
            self.metrics.errors += 1
            self.obs.add_log(f"Failed to load profile: {e}", "ERROR")
            logger.error(f"Worker {self.id} failed to load profile: {e}")
            return False
    
    async def _wait_for_page_ready(self, timeout: float = 30.0):
        """Wait for page to be fully loaded and interactive."""
        start = time.time()
        while time.time() - start < timeout:
            if self.page:
                ready_state = await self.page.evaluate("document.readyState")
                if ready_state == "complete":
                    self.metrics.page_load_time_ms = (time.time() - start) * 1000
                    return
            await asyncio.sleep(0.1)
        
        raise TimeoutError("Page did not become ready within timeout")
    
    def _get_provider_url(self) -> str:
        """Get the URL for the current provider."""
        provider_urls = {
            "chatgpt": "https://chat.openai.com",
            "claude": "https://claude.ai",
            "gemini": "https://gemini.google.com",
            "qwen": "https://chat.qwen.ai",
            "kimi": "https://kimi.moonshot.cn",
            "grok": "https://grok.x.ai",
            "perplexity": "https://www.perplexity.ai",
            "deepseek": "https://chat.deepseek.com",
            "glm": "https://chatglm.cn",
        }
        return provider_urls.get(self.provider, "https://chat.openai.com")
    
    async def execute(
        self,
        prompt: str,
        images: Optional[List[str]] = None,
        **kwargs
    ) -> Any:
        """Execute a generation request."""
        async with self._lock:
            try:
                self.state = WorkerState.BUSY
                self.metrics.busy_at = time.time()
                self.metrics.requests_handled += 1
                
                self.obs.add_log(f"Executing request: {prompt[:50]}...")
                
                if self.browser is None:
                    raise ValueError("Worker not initialized")
                
                # Delegate to provider plugin
                if hasattr(self, 'provider_plugin') and self.provider_plugin:
                    result = await self.provider_plugin.generate(
                        page=self.page,
                        prompt=prompt,
                        images=images,
                        **kwargs
                    )
                    return result
                
                raise ValueError("No provider plugin configured")
                
            except Exception as e:
                self.metrics.errors += 1
                self.obs.add_log(f"Execution failed: {e}", "ERROR")
                logger.error(f"Worker {self.id} execution failed: {e}")
                raise
            finally:
                self.metrics.idle_at = time.time()
                if self.metrics.busy_at:
                    self.metrics.total_busy_time_ms += (self.metrics.idle_at - self.metrics.busy_at) * 1000
                self.state = WorkerState.READY
    
    async def stream(
        self,
        prompt: str,
        images: Optional[List[str]] = None,
        **kwargs
    ):
        """Execute a streaming generation request."""
        async with self._lock:
            try:
                self.state = WorkerState.BUSY
                self.metrics.busy_at = time.time()
                
                self.obs.add_log(f"Starting stream: {prompt[:50]}...")
                
                if self.browser is None:
                    raise ValueError("Worker not initialized")
                
                # Delegate to provider plugin
                if hasattr(self, 'provider_plugin') and self.provider_plugin:
                    async for chunk in self.provider_plugin.stream(
                        page=self.page,
                        prompt=prompt,
                        images=images,
                        **kwargs
                    ):
                        yield chunk
                
            except Exception as e:
                self.metrics.errors += 1
                self.obs.add_log(f"Stream failed: {e}", "ERROR")
                logger.error(f"Worker {self.id} stream failed: {e}")
                raise
            finally:
                self.metrics.idle_at = time.time()
                if self.metrics.busy_at:
                    self.metrics.total_busy_time_ms += (self.metrics.idle_at - self.metrics.busy_at) * 1000
                self.state = WorkerState.READY
    
    async def screenshot(self, path: Optional[str] = None) -> str:
        """Take a screenshot of the current page."""
        if self.page is None:
            raise ValueError("No page available")
        
        if path is None:
            path = f"/tmp/worker_{self.id}_{int(time.time())}.png"
        
        await self.page.screenshot(path=path)
        self.metrics.screenshot_count += 1
        self.obs.add_screenshot(path)
        
        return path
    
    async def get_dom(self) -> str:
        """Get the current DOM content."""
        if self.page is None:
            raise ValueError("No page available")
        
        html = await self.page.content()
        self.obs.add_dom_snapshot(html)
        return html
    
    async def cleanup(self):
        """Clean up worker resources."""
        if self._cleanup_called:
            return
        
        self._cleanup_called = True
        self.state = WorkerState.CLEANING_UP
        
        self.obs.add_log("Cleaning up worker")
        
        try:
            if self.page:
                await self.page.close()
            if self.browser:
                await self.browser.close()
        except Exception as e:
            self.obs.add_log(f"Cleanup error: {e}", "ERROR")
        finally:
            self.state = WorkerState.DESTROYED
            self.metrics.destroyed_at = time.time()
            logger.info(f"Worker {self.id} cleaned up")
    
    async def health_check(self) -> Dict[str, Any]:
        """Check worker health status."""
        return {
            "id": self.id,
            "provider": self.provider,
            "state": self.state.value,
            "healthy": self.state == WorkerState.READY,
            "metrics": self.metrics.to_dict(),
            "observability": self.obs.to_dict(),
        }
    
    def __repr__(self) -> str:
        return f"Worker(id={self.id}, provider={self.provider}, state={self.state.value})"


class WorkerPool:
    """
    Manages a pool of browser workers.
    
    Features:
    - Automatic worker spawning
    - Worker reuse (optional)
    - Idle timeout cleanup
    - Maximum lifetime enforcement
    - Health monitoring
    """
    
    def __init__(
        self,
        max_workers: int = 5,
        min_workers: int = 1,
        idle_timeout: int = 300,
        max_lifetime: int = 3600,
        engine: Optional[Any] = None,
        config: Optional[Any] = None,
    ):
        self.max_workers = max_workers
        self.min_workers = min_workers
        self.idle_timeout = idle_timeout
        self.max_lifetime = max_lifetime
        self.engine = engine
        self.config = config
        
        self._workers: Dict[str, Worker] = {}
        self._locks: Dict[str, asyncio.Lock] = {}
        self._cleanup_task: Optional[asyncio.Task] = None
        self._running = False
    
    async def start(self):
        """Start the worker pool."""
        self._running = True
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        logger.info(f"Worker pool started with max {self.max_workers} workers")
    
    async def stop(self):
        """Stop the worker pool and destroy all workers."""
        self._running = False
        
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        
        # Destroy all workers
        for worker_id in list(self._workers.keys()):
            await self.destroy_worker(worker_id)
        
        logger.info("Worker pool stopped")
    
    async def acquire(
        self,
        provider: str,
        timeout: float = 30.0
    ) -> Worker:
        """Acquire a worker for the given provider."""
        start = time.time()
        
        while time.time() - start < timeout:
            # Find an available worker for this provider
            for worker in self._workers.values():
                if (
                    worker.provider == provider and
                    worker.state == WorkerState.READY
                ):
                    return worker
            
            # Try to spawn a new worker if under limit
            active_count = sum(
                1 for w in self._workers.values()
                if w.state not in (WorkerState.DESTROYED, WorkerState.ERROR)
            )
            
            if active_count < self.max_workers:
                worker = await self.spawn_worker(provider)
                if worker:
                    return worker
            
            # Wait and retry
            await asyncio.sleep(0.5)
        
        raise TimeoutError(f"No worker available for {provider} within {timeout}s")
    
    async def release(self, worker: Worker):
        """Release a worker back to the pool."""
        # Worker remains in pool for reuse if configured
        if not self.config or not self.config.worker_pool.reuse_workers:
            await self.destroy_worker(worker.id)
    
    async def spawn_worker(self, provider: str) -> Optional[Worker]:
        """Spawn a new worker for the given provider."""
        worker = Worker(
            provider=provider,
            engine=self.engine,
            config=self.config,
        )
        
        self._workers[worker.id] = worker
        self._locks[worker.id] = asyncio.Lock()
        
        success = await worker.spawn()
        if not success:
            del self._workers[worker.id]
            del self._locks[worker.id]
            return None
        
        # Load profile
        profile_path = self.config.get_profile_path(provider) if self.config else f"/tmp/profiles/{provider}"
        await worker.load_profile(profile_path)
        
        worker.state = WorkerState.READY
        worker.metrics.ready_at = time.time()
        
        logger.info(f"Worker {worker.id} ready for {provider}")
        return worker
    
    async def destroy_worker(self, worker_id: str):
        """Destroy a specific worker."""
        if worker_id not in self._workers:
            return
        
        worker = self._workers[worker_id]
        await worker.cleanup()
        
        del self._workers[worker_id]
        if worker_id in self._locks:
            del self._locks[worker_id]
    
    async def _cleanup_loop(self):
        """Background task to clean up idle/expired workers."""
        while self._running:
            try:
                await asyncio.sleep(10)  # Check every 10 seconds
                
                now = time.time()
                for worker_id, worker in list(self._workers.items()):
                    # Check max lifetime
                    if worker.metrics.created_at and now - worker.metrics.created_at > self.max_lifetime:
                        logger.info(f"Destroying worker {worker_id} (max lifetime exceeded)")
                        await self.destroy_worker(worker_id)
                        continue
                    
                    # Check idle timeout
                    if (
                        worker.state == WorkerState.READY and
                        worker.metrics.idle_at and
                        now - worker.metrics.idle_at > self.idle_timeout and
                        len(self._workers) > self.min_workers
                    ):
                        logger.info(f"Destroying worker {worker_id} (idle timeout)")
                        await self.destroy_worker(worker_id)
                        
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Cleanup loop error: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get pool statistics."""
        return {
            "total_workers": len(self._workers),
            "active_workers": sum(
                1 for w in self._workers.values()
                if w.state == WorkerState.BUSY
            ),
            "ready_workers": sum(
                1 for w in self._workers.values()
                if w.state == WorkerState.READY
            ),
            "error_workers": sum(
                1 for w in self._workers.values()
                if w.state == WorkerState.ERROR
            ),
            "max_workers": self.max_workers,
            "min_workers": self.min_workers,
        }
