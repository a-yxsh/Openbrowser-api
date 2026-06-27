"""OpenAI-compatible REST API Server."""
import asyncio
import json
import time
import uuid
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

try:
    from aiohttp import web
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False

from openbrowserapi.core.browser import Browser
from openbrowserapi.core.response import Response, FinishReason

@dataclass
class ChatMessage:
    role: str
    content: str

@dataclass
class ChatCompletionRequest:
    model: str
    messages: List[ChatMessage]
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    stream: bool = False

class RESTServer:
    """OpenAI-compatible REST API server."""
    
    def __init__(self, browser: Browser, host: str = "0.0.0.0", port: int = 8000):
        self.browser = browser
        self.host = host
        self.port = port
        self.app: Optional[web.Application] = None
    
    async def start(self):
        """Start the REST server."""
        if not AIOHTTP_AVAILABLE:
            raise ImportError("aiohttp is required. Install with: pip install aiohttp")
        
        self.app = web.Application()
        self.app.router.add_post("/v1/chat/completions", self.chat_completions)
        self.app.router.add_post("/v1/completions", self.completions)
        self.app.router.add_get("/v1/models", self.list_models)
        self.app.router.add_get("/health", self.health)
        
        runner = web.AppRunner(self.app)
        await runner.setup()
        site = web.TCPSite(runner, self.host, self.port)
        await site.start()
        
        print(f"REST API server running on http://{self.host}:{self.port}")
        print(f"OpenAI-compatible endpoint: http://{self.host}:{self.port}/v1/chat/completions")
    
    async def stop(self):
        """Stop the REST server."""
        if self.app:
            await self.app.shutdown()
    
    async def chat_completions(self, request: web.Request) -> web.Response:
        """Handle /v1/chat/completions requests."""
        try:
            data = await request.json()
            
            # Parse messages
            messages = [ChatMessage(**msg) for msg in data.get("messages", [])]
            
            # Extract prompt from messages
            prompt = "\n".join([f"{m.role}: {m.content}" for m in messages])
            
            # Map model to provider
            model = data.get("model", "gpt-4o")
            provider = self._model_to_provider(model)
            
            # Check if streaming
            stream = data.get("stream", False)
            
            if stream:
                return await self._stream_chat_completion(provider, prompt, model, data)
            else:
                return await self._chat_completion(provider, prompt, model, data)
                
        except Exception as e:
            return web.json_response(
                {"error": {"message": str(e), "type": "server_error"}},
                status=500
            )
    
    async def _chat_completion(self, provider: str, prompt: str, model: str, data: Dict) -> web.Response:
        """Handle non-streaming chat completion."""
        response = self.browser.generate(
            prompt=prompt,
            provider=provider,
            timeout=data.get("timeout", 120.0),
        )
        
        result = {
            "id": f"chatcmpl-{uuid.uuid4().hex[:8]}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": response.text,
                    },
                    "finish_reason": response.finish_reason.value,
                }
            ],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            },
        }
        
        return web.json_response(result)
    
    async def _stream_chat_completion(self, provider: str, prompt: str, model: str, data: Dict) -> web.Response:
        """Handle streaming chat completion."""
        async def generate_stream():
            for chunk in self.browser.stream(prompt=prompt, provider=provider):
                delta = {"content": chunk.content} if chunk.content else {}
                data = {
                    "id": f"chatcmpl-{uuid.uuid4().hex[:8]}",
                    "object": "chat.completion.chunk",
                    "created": int(time.time()),
                    "model": model,
                    "choices": [
                        {
                            "index": 0,
                            "delta": delta,
                            "finish_reason": chunk.finish_reason,
                        }
                    ],
                }
                yield f"data: {json.dumps(data)}\n\n"
            yield "data: [DONE]\n\n"
        
        return web.StreamResponse(
            status=200,
            headers={
                "Content-Type": "text/event-stream",
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
            },
        )
    
    async def completions(self, request: web.Request) -> web.Response:
        """Handle /v1/completions requests (legacy)."""
        try:
            data = await request.json()
            prompt = data.get("prompt", "")
            model = data.get("model", "gpt-3.5-turbo-instruct")
            provider = self._model_to_provider(model)
            
            response = self.browser.generate(prompt=prompt, provider=provider)
            
            result = {
                "id": f"cmpl-{uuid.uuid4().hex[:8]}",
                "object": "text_completion",
                "created": int(time.time()),
                "model": model,
                "choices": [
                    {
                        "text": response.text,
                        "index": 0,
                        "finish_reason": response.finish_reason.value,
                    }
                ],
            }
            
            return web.json_response(result)
        except Exception as e:
            return web.json_response(
                {"error": {"message": str(e), "type": "server_error"}},
                status=500
            )
    
    async def list_models(self, request: web.Request) -> web.Response:
        """Handle /v1/models requests."""
        models = [
            {"id": "gpt-4o", "object": "model", "owned_by": "openai"},
            {"id": "gpt-4", "object": "model", "owned_by": "openai"},
            {"id": "gpt-3.5-turbo", "object": "model", "owned_by": "openai"},
            {"id": "claude-3-5-sonnet", "object": "model", "owned_by": "anthropic"},
            {"id": "gemini-1.5-pro", "object": "model", "owned_by": "google"},
        ]
        
        return web.json_response({"data": models})
    
    async def health(self, request: web.Request) -> web.Response:
        """Health check endpoint."""
        return web.json_response({"status": "healthy"})
    
    def _model_to_provider(self, model: str) -> str:
        """Map model name to provider."""
        model_lower = model.lower()
        if "claude" in model_lower:
            return "claude"
        elif "gemini" in model_lower:
            return "gemini"
        elif "qwen" in model_lower:
            return "qwen"
        elif "kimi" in model_lower:
            return "kimi"
        elif "perplexity" in model_lower:
            return "perplexity"
        elif "deepseek" in model_lower:
            return "deepseek"
        elif "glm" in model_lower:
            return "glm"
        else:
            return "chatgpt"


def create_app(browser: Browser, host: str = "0.0.0.0", port: int = 8000) -> RESTServer:
    """Create a REST server instance."""
    return RESTServer(browser=browser, host=host, port=port)
