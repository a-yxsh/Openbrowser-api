"""Basic usage examples for OpenBrowserAPI."""

from openbrowserapi import Browser

def main():
    # Create browser instance
    with Browser(headless=True) as browser:
        
        # Simple generation
        print("=" * 60)
        print("Simple Generation")
        print("=" * 60)
        
        response = browser.generate(
            provider="chatgpt",
            prompt="Explain quantum computing in one sentence."
        )
        
        print(f"Provider: {response.provider}")
        print(f"Text: {response.text}")
        print(f"Duration: {response.duration_ms:.2f}ms")
        print()
        
        # Streaming
        print("=" * 60)
        print("Streaming Response")
        print("=" * 60)
        
        for chunk in browser.stream(
            provider="claude",
            prompt="Write a haiku about AI."
        ):
            print(chunk.content, end="", flush=True)
        print()
        print()
        
        # Check provider status
        print("=" * 60)
        print("Provider Status")
        print("=" * 60)
        
        status = browser.get_provider_status()
        for name, info in status.items():
            print(f"{name}: enabled={info['enabled']}, vision={info['supports_vision']}")

if __name__ == "__main__":
    main()
