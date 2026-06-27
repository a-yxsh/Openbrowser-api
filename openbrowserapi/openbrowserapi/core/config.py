"""
Configuration management for OpenBrowserAPI.

Handles:
- Global configuration
- Profile configurations
- Provider settings
- Browser engine settings
- Security settings
"""

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional, Any
import logging

logger = logging.getLogger(__name__)


@dataclass
class ProfileConfig:
    """Configuration for a single provider profile."""
    
    provider_name: str
    profile_path: str
    enabled: bool = True
    auto_login: bool = True
    session_timeout: int = 3600  # seconds
    max_retries: int = 3
    headless: bool = True
    user_agent: Optional[str] = None
    proxy: Optional[str] = None
    viewport_width: int = 1920
    viewport_height: int = 1080
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProfileConfig":
        return cls(**data)


@dataclass
class EngineConfig:
    """Configuration for the browser engine."""
    
    engine_type: str = "nodriver"  # nodriver, playwright, cdp, browserless
    headless: bool = True
    debug: bool = False
    slow_mo: int = 0  # milliseconds between actions (for debugging)
    timeout: int = 30000  # default timeout in ms
    sandbox: bool = True
    executable_path: Optional[str] = None
    extra_args: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EngineConfig":
        return cls(**data)


@dataclass
class WorkerPoolConfig:
    """Configuration for the worker pool."""
    
    max_workers: int = 5
    min_workers: int = 1
    idle_timeout: int = 300  # seconds before idle workers are destroyed
    max_lifetime: int = 3600  # maximum worker lifetime in seconds
    reuse_workers: bool = False  # if True, workers can be reused across requests
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkerPoolConfig":
        return cls(**data)


@dataclass
class ObservabilityConfig:
    """Configuration for observability features."""
    
    enable_logging: bool = True
    enable_screenshots: bool = True
    enable_dom_snapshots: bool = False
    enable_network_logs: bool = False
    log_level: str = "INFO"
    screenshot_on_error: bool = True
    trace_execution: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ObservabilityConfig":
        return cls(**data)


@dataclass
class SecurityConfig:
    """Security configuration."""
    
    encrypt_profiles: bool = False
    encryption_key: Optional[str] = None
    allow_remote_access: bool = False
    allowed_origins: List[str] = field(default_factory=list)
    rate_limit_requests: int = 100  # per minute
    rate_limit_window: int = 60  # seconds
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SecurityConfig":
        return cls(**data)


@dataclass
class Config:
    """Main configuration class for OpenBrowserAPI."""
    
    base_dir: str = field(default_factory=lambda: str(Path.home() / ".openbrowserapi"))
    profiles_dir: str = ""
    logs_dir: str = ""
    cache_dir: str = ""
    
    engine: EngineConfig = field(default_factory=EngineConfig)
    worker_pool: WorkerPoolConfig = field(default_factory=WorkerPoolConfig)
    observability: ObservabilityConfig = field(default_factory=ObservabilityConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    
    profiles: Dict[str, ProfileConfig] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.profiles_dir:
            self.profiles_dir = os.path.join(self.base_dir, "profiles")
        if not self.logs_dir:
            self.logs_dir = os.path.join(self.base_dir, "logs")
        if not self.cache_dir:
            self.cache_dir = os.path.join(self.base_dir, "cache")
        
        # Ensure directories exist
        self._ensure_directories()
    
    def _ensure_directories(self):
        """Ensure all required directories exist."""
        for dir_path in [self.base_dir, self.profiles_dir, self.logs_dir, self.cache_dir]:
            Path(dir_path).mkdir(parents=True, exist_ok=True)
    
    def get_profile_path(self, provider: str) -> str:
        """Get the profile path for a specific provider."""
        return os.path.join(self.profiles_dir, provider)
    
    def get_log_path(self, filename: str) -> str:
        """Get the log file path."""
        return os.path.join(self.logs_dir, filename)
    
    def add_profile(self, config: ProfileConfig):
        """Add or update a profile configuration."""
        self.profiles[config.provider_name] = config
        self.save()
    
    def get_profile(self, provider: str) -> Optional[ProfileConfig]:
        """Get profile configuration for a provider."""
        return self.profiles.get(provider)
    
    def save(self, path: Optional[str] = None):
        """Save configuration to a JSON file."""
        if path is None:
            path = os.path.join(self.base_dir, "config.json")
        
        data = {
            "base_dir": self.base_dir,
            "profiles_dir": self.profiles_dir,
            "logs_dir": self.logs_dir,
            "cache_dir": self.cache_dir,
            "engine": self.engine.to_dict(),
            "worker_pool": self.worker_pool.to_dict(),
            "observability": self.observability.to_dict(),
            "security": self.security.to_dict(),
            "profiles": {k: v.to_dict() for k, v in self.profiles.items()},
        }
        
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        
        logger.info(f"Configuration saved to {path}")
    
    @classmethod
    def load(cls, path: Optional[str] = None) -> "Config":
        """Load configuration from a JSON file."""
        if path is None:
            path = os.path.join(str(Path.home() / ".openbrowserapi"), "config.json")
        
        if not os.path.exists(path):
            logger.info(f"No configuration found at {path}, using defaults")
            return cls()
        
        with open(path, "r") as f:
            data = json.load(f)
        
        return cls(
            base_dir=data.get("base_dir", str(Path.home() / ".openbrowserapi")),
            profiles_dir=data.get("profiles_dir", ""),
            logs_dir=data.get("logs_dir", ""),
            cache_dir=data.get("cache_dir", ""),
            engine=EngineConfig.from_dict(data.get("engine", {})),
            worker_pool=WorkerPoolConfig.from_dict(data.get("worker_pool", {})),
            observability=ObservabilityConfig.from_dict(data.get("observability", {})),
            security=SecurityConfig.from_dict(data.get("security", {})),
            profiles={
                k: ProfileConfig.from_dict(v) 
                for k, v in data.get("profiles", {}).items()
            },
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            "base_dir": self.base_dir,
            "profiles_dir": self.profiles_dir,
            "logs_dir": self.logs_dir,
            "cache_dir": self.cache_dir,
            "engine": self.engine.to_dict(),
            "worker_pool": self.worker_pool.to_dict(),
            "observability": self.observability.to_dict(),
            "security": self.security.to_dict(),
            "profiles": {k: v.to_dict() for k, v in self.profiles.items()},
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Config":
        """Create configuration from dictionary."""
        return cls(
            base_dir=data.get("base_dir", str(Path.home() / ".openbrowserapi")),
            profiles_dir=data.get("profiles_dir", ""),
            logs_dir=data.get("logs_dir", ""),
            cache_dir=data.get("cache_dir", ""),
            engine=EngineConfig.from_dict(data.get("engine", {})),
            worker_pool=WorkerPoolConfig.from_dict(data.get("worker_pool", {})),
            observability=ObservabilityConfig.from_dict(data.get("observability", {})),
            security=SecurityConfig.from_dict(data.get("security", {})),
            profiles={
                k: ProfileConfig.from_dict(v) 
                for k, v in data.get("profiles", {}).items()
            },
        )


# Global default configuration
DEFAULT_CONFIG = Config()
