"""Setup script for OpenBrowserAPI."""
from setuptools import setup, find_packages
from pathlib import Path

README = (Path(__file__).parent / "README.md").read_text()

setup(
    name="openbrowserapi",
    version="0.1.0",
    author="OpenBrowserAPI Contributors",
    description="The Browser Native Inference Layer - Transform browser-based AI platforms into API-compatible providers",
    long_description=README,
    long_description_content_type="text/markdown",
    url="https://github.com/openbrowserapi/openbrowserapi",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
    ],
    python_requires=">=3.9",
    install_requires=[
        "nodriver>=0.25.0",
        "aiohttp>=3.9.0",
        "websockets>=12.0",
        "pydantic>=2.0.0",
        "click>=8.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-asyncio>=0.21.0",
            "black>=23.0.0",
            "ruff>=0.1.0",
            "mypy>=1.0.0",
        ],
        "gui": [
            "nicegui>=1.4.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "openbrowser=openbrowserapi.cli.main:main",
        ],
    },
)
