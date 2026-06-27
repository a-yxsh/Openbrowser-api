# OpenBrowserAPI

**The Browser Native Inference Layer**

OpenBrowserAPI transforms browser-based AI platforms into API-compatible providers. It makes AI websites behave exactly like official APIs while hiding every aspect of browser automation from developers.

## Philosophy

- **The browser is infrastructure**
- **Profiles are identities**
- **Workers are disposable**
- **Providers are plugins**
- **The SDK is the product**

## Quick Start

```python
from openbrowserapi import Browser

browser = Browser()

# Simple generation
response = browser.generate(
    provider="chatgpt",
    prompt="Explain quantum computing."
)
print(response.text)

# Streaming
for chunk in browser.stream(
    provider="claude",
    prompt="Write a poem about AI"
):
    print(chunk, end="", flush=True)

# With vision
response = browser.generate(
    provider="gemini",
    prompt="Describe this image",
    images=["/path/to/image.png"]
)
```

## Installation

```bash
pip install openbrowserapi
```

## Features

- 🚀 **NoDriver-based browser engine** - Lightweight, fast, no Playwright/Selenium dependency
- 🔌 **Plugin architecture** - Add new providers with a single interface
- 👤 **Persistent profiles** - Login once, sessions persist forever
- ⚡ **Disposable workers** - Fast startup, automatic cleanup
- 📡 **Real-time streaming** - True streaming support with auto-completion detection
- 🖼️ **Vision support** - Image uploads, PDFs, multi-file support
- 🔄 **Intelligent routing** - Automatic provider selection based on task type
- 📊 **Full observability** - Logs, screenshots, DOM snapshots, execution traces
- 🛡️ **Recovery mechanisms** - Intelligent retry, re-detection, worker restart
- 🌐 **OpenAI-compatible API** - Drop-in replacement for OpenAI SDK
- 🎮 **Modern GUI** - Provider management, session monitoring, debugging
- 🐍 **Python & TypeScript SDKs** - Native support for both languages
- 🖥️ **REST & WebSocket APIs** - Full HTTP and real-time interfaces

## Supported Providers

- ChatGPT
- Claude
- Gemini
- Qwen
- Kimi
- Grok
- Perplexity
- DeepSeek
- GLM

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      SDK Layer                               │
│  Python SDK  │  TypeScript SDK  │  REST API  │  WebSocket   │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                      Core Layer                              │
│  Router  │  Worker Manager  │  Streaming  │  Uploads        │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                   Browser Engine                             │
│              NoDriverEngine (default)                        │
│         (Pluggable: Playwright, CDP, Browserless)            │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                   Provider Plugins                           │
│  ChatGPT  │  Claude  │  Gemini  │  Qwen  │  ...more...     │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                   Persistent Profiles                        │
│  chatgpt/  │  claude/  │  gemini/  │  ...more...           │
└─────────────────────────────────────────────────────────────┘
```

## Documentation

See [docs/](docs/) for comprehensive documentation including:

- Architecture Overview
- Installation Guide
- Quick Start Tutorial
- Provider Development Guide
- Browser Engine Guide
- Plugin Architecture
- REST API Reference
- SDK Documentation
- CLI Reference
- Examples
- Troubleshooting

## License

MIT License - See LICENSE file for details.

## Contributing

We welcome contributions! Please see our contributing guidelines.
