"""
Response handling for OpenBrowserAPI.

Provides structured response objects with metadata, streaming support,
and multiple extraction formats.
"""

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, AsyncIterator, Iterator
from enum import Enum


class FinishReason(str, Enum):
    """Reasons why generation finished."""
    
    STOP = "stop"
    LENGTH = "length"
    ERROR = "error"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    STREAM_END = "stream_end"


@dataclass
class StreamChunk:
    """A single chunk from a streaming response."""
    
    content: str
    index: int = 0
    finish_reason: Optional[FinishReason] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "index": self.index,
            "finish_reason": self.finish_reason.value if self.finish_reason else None,
            "metadata": self.metadata,
            "timestamp": self.timestamp,
        }


@dataclass
class Usage:
    """Token usage information."""
    
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    
    # Additional metrics
    input_characters: int = 0
    output_characters: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "input_characters": self.input_characters,
            "output_characters": self.output_characters,
        }


@dataclass
class ResponseMetadata:
    """Metadata about the response."""
    
    provider: str
    model: Optional[str] = None
    duration_ms: float = 0.0
    start_time: float = field(default_factory=time.time)
    end_time: float = 0.0
    worker_id: Optional[str] = None
    profile_path: Optional[str] = None
    extraction_method: str = "dom"  # dom, accessibility, markdown, stream, ocr
    retry_count: int = 0
    screenshots: List[str] = field(default_factory=list)
    dom_snapshots: List[str] = field(default_factory=list)
    logs: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    custom: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "duration_ms": self.duration_ms,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "worker_id": self.worker_id,
            "profile_path": self.profile_path,
            "extraction_method": self.extraction_method,
            "retry_count": self.retry_count,
            "screenshots": self.screenshots,
            "dom_snapshots": self.dom_snapshots,
            "logs": self.logs,
            "errors": self.errors,
            "custom": self.custom,
        }


@dataclass
class Response:
    """
    Main response object from browser generation.
    
    Contains the generated text in multiple formats along with
    comprehensive metadata about the generation process.
    """
    
    text: str
    provider: str
    markdown: Optional[str] = None
    html: Optional[str] = None
    model: Optional[str] = None
    finish_reason: FinishReason = FinishReason.STOP
    usage: Optional[Usage] = None
    metadata: Optional[ResponseMetadata] = None
    id: Optional[str] = None
    created: int = field(default_factory=lambda: int(time.time()))
    system_fingerprint: Optional[str] = None
    is_streaming: bool = False
    stream_chunks: List[StreamChunk] = field(default_factory=list)
    error: Optional[str] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = ResponseMetadata(provider=self.provider)
        elif self.metadata.provider == "":
            self.metadata.provider = self.provider
    
    @property
    def success(self) -> bool:
        """Check if the response was successful."""
        return self.error is None and self.finish_reason != FinishReason.ERROR
    
    @property
    def duration_ms(self) -> float:
        """Get the duration of the generation in milliseconds."""
        return self.metadata.duration_ms
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert response to dictionary."""
        return {
            "id": self.id,
            "text": self.text,
            "markdown": self.markdown,
            "html": self.html,
            "provider": self.provider,
            "model": self.model,
            "finish_reason": self.finish_reason.value,
            "usage": self.usage.to_dict() if self.usage else None,
            "metadata": self.metadata.to_dict(),
            "created": self.created,
            "system_fingerprint": self.system_fingerprint,
            "is_streaming": self.is_streaming,
            "error": self.error,
        }
    
    def to_openai_format(self) -> Dict[str, Any]:
        """
        Convert response to OpenAI-compatible format.
        
        This allows the response to be used as a drop-in replacement
        for OpenAI API responses.
        """
        return {
            "id": self.id or f"chatcmpl-{int(time.time())}",
            "object": "chat.completion",
            "created": self.created,
            "model": self.model or self.provider,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": self.text,
                    },
                    "finish_reason": self.finish_reason.value,
                }
            ],
            "usage": self.usage.to_dict() if self.usage else {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            },
            "system_fingerprint": self.system_fingerprint,
        }
    
    def to_anthropic_format(self) -> Dict[str, Any]:
        """Convert response to Anthropic-compatible format."""
        return {
            "id": self.id or f"msg_{int(time.time())}",
            "type": "message",
            "role": "assistant",
            "content": [
                {
                    "type": "text",
                    "text": self.text,
                }
            ],
            "model": self.model or self.provider,
            "stop_reason": self.finish_reason.value,
            "usage": self.usage.to_dict() if self.usage else {
                "input_tokens": 0,
                "output_tokens": 0,
            },
        }
    
    @classmethod
    def error_response(cls, provider: str, error: str) -> "Response":
        """Create an error response."""
        return cls(
            text="",
            provider=provider,
            finish_reason=FinishReason.ERROR,
            error=error,
            metadata=ResponseMetadata(
                provider=provider,
                errors=[error],
            ),
        )
    
    @classmethod
    def timeout_response(cls, provider: str, partial_text: str = "") -> "Response":
        """Create a timeout response."""
        return cls(
            text=partial_text,
            provider=provider,
            finish_reason=FinishReason.TIMEOUT,
            metadata=ResponseMetadata(
                provider=provider,
                errors=["Request timed out"],
            ),
        )


class StreamingResponse:
    """
    Wrapper for streaming responses.
    
    Provides an iterator interface for consuming streaming chunks
    as they arrive from the browser.
    """
    
    def __init__(
        self,
        chunks: Iterator[StreamChunk],
        provider: str,
        model: Optional[str] = None,
    ):
        self._chunks = chunks
        self.provider = provider
        self.model = model
        self._collected_text = ""
        self._chunk_count = 0
    
    def __iter__(self) -> Iterator[StreamChunk]:
        return self
    
    def __next__(self) -> StreamChunk:
        chunk = next(self._chunks)
        self._collected_text += chunk.content
        self._chunk_count += 1
        return chunk
    
    def get_full_text(self) -> str:
        """Get all collected text so far."""
        return self._collected_text
    
    def to_response(self, finish_reason: FinishReason = FinishReason.STREAM_END) -> Response:
        """
        Convert streaming response to a regular Response object.
        
        This collects all chunks and creates a complete response.
        """
        return Response(
            text=self._collected_text,
            provider=self.provider,
            model=self.model,
            finish_reason=finish_reason,
            is_streaming=True,
        )


class AsyncStreamingResponse:
    """
    Async wrapper for streaming responses.
    
    Provides an async iterator interface for consuming streaming chunks.
    """
    
    def __init__(
        self,
        chunks: AsyncIterator[StreamChunk],
        provider: str,
        model: Optional[str] = None,
    ):
        self._chunks = chunks
        self.provider = provider
        self.model = model
        self._collected_text = ""
        self._chunk_count = 0
    
    def __aiter__(self) -> AsyncIterator[StreamChunk]:
        return self
    
    async def __anext__(self) -> StreamChunk:
        chunk = await self._chunks.__anext__()
        self._collected_text += chunk.content
        self._chunk_count += 1
        return chunk
    
    def get_full_text(self) -> str:
        """Get all collected text so far."""
        return self._collected_text
    
    async def to_response(self, finish_reason: FinishReason = FinishReason.STREAM_END) -> Response:
        """Convert streaming response to a regular Response object."""
        return Response(
            text=self._collected_text,
            provider=self.provider,
            model=self.model,
            finish_reason=finish_reason,
            is_streaming=True,
        )
