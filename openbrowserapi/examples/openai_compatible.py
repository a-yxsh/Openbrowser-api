"""OpenAI-compatible API example.

This shows how to use OpenBrowserAPI as a drop-in replacement for the OpenAI API.
"""

# First, start the REST server:
# python -m openbrowserapi.server.rest --port 8000

# Then use it like this:

from openai import OpenAI

# Point to local OpenBrowserAPI server instead of OpenAI
client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="not-needed"  # API key not required for local server
)

# Chat completions
response = client.chat.completions.create(
    model="gpt-4o",  # Maps to ChatGPT provider
    messages=[
        {"role": "user", "content": "Hello, how are you?"}
    ]
)

print(response.choices[0].message.content)

# Streaming
stream = client.chat.completions.create(
    model="claude-3-5-sonnet",  # Maps to Claude provider
    messages=[
        {"role": "user", "content": "Write a short poem"}
    ],
    stream=True
)

for chunk in stream:
    if chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)
