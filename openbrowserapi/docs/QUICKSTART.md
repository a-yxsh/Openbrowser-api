# OpenBrowserAPI Quick Start

## Installation

```bash
pip install openbrowserapi
```

## Basic Usage

### Simple Generation

```python
from openbrowserapi import Browser

browser = Browser()

response = browser.generate(
    provider="chatgpt",
    prompt="Explain quantum computing."
)

print(response.text)
```

### Streaming

```python
for chunk in browser.stream(
    provider="claude",
    prompt="Write a poem about AI"
):
    print(chunk.content, end="", flush=True)
```

### With Vision

```python
response = browser.generate(
    provider="gemini",
    prompt="Describe this image",
    images=["/path/to/image.png"]
)
```

## Supported Providers

- `chatgpt` - ChatGPT (chat.openai.com)
- `claude` - Claude (claude.ai)
- `gemini` - Gemini (gemini.google.com)
- `qwen` - Qwen (chat.qwen.ai)
- `kimi` - Kimi (kimi.moonshot.cn)
- `perplexity` - Perplexity (perplexity.ai)
- `deepseek` - DeepSeek (chat.deepseek.com)
- `glm` - GLM (chatglm.cn)

## First-Time Setup

1. Run the application
2. A browser window will open for each provider
3. Log in manually to each provider
4. Sessions are saved persistently
5. Future runs use saved sessions automatically

## OpenAI-Compatible API

Start the REST server:

```bash
openbrowser serve --port 8000
```

Then use with OpenAI SDK:

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="not-needed"
)

response = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "Hello!"}]
)
```

## Configuration

```python
from openbrowserapi import Config, Browser

config = Config(
    headless=True,
    max_workers=5,
    debug=False,
)

browser = Browser(config=config)
```

## Debug Mode

```python
# Visible browser for debugging
browser = Browser(debug=True)
```
