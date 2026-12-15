import os
from dataclasses import dataclass
from typing import Optional

DEFAULT_EMBEDDING_MODEL = "gemini-embedding-2"


@dataclass
class OKFConfig:
    """Global runtime configuration for google-okf."""

    api_key: Optional[str] = None
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    output_dimensionality: Optional[int] = None
    dpi: int = 150


_global_config = OKFConfig()


def resolve_api_key(
    gemini_api_key: Optional[str] = None,
    google_api_key: Optional[str] = None,
    use_env: bool = True,
) -> Optional[str]:
    """
    Resolve a Gemini / Google API key in priority order:
    1. Explicit gemini_api_key argument
    2. Explicit google_api_key argument
    3. Global package config set via google_okf.configure(...)
    4. GEMINI_API_KEY environment variable (if use_env=True)
    5. GOOGLE_API_KEY environment variable (if use_env=True)
    """
    if gemini_api_key:
        return gemini_api_key
    if google_api_key:
        return google_api_key
    if _global_config.api_key:
        return _global_config.api_key
    if use_env:
        return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    return None


def configure(
    gemini_api_key: Optional[str] = None,
    google_api_key: Optional[str] = None,
    embedding_model: Optional[str] = None,
    output_dimensionality: Optional[int] = None,
    dpi: Optional[int] = None,
) -> OKFConfig:
    """
    Configure global settings for google-okf, including the Gemini / Google API key
    for multimodal page-wise embeddings.

    Args:
        gemini_api_key: Gemini API key (alias for google_api_key).
        google_api_key: Google AI API key.
        embedding_model: Gemini embedding model name (default: 'gemini-embedding-2').
        output_dimensionality: Optional Matryoshka vector dimension (e.g. 768, 1536, 3072).
        dpi: DPI used when rendering document pages to images (default: 150).

    Returns:
        The updated global OKFConfig instance.
    """
    key = gemini_api_key or google_api_key
    if key is not None:
        _global_config.api_key = key
    if embedding_model is not None:
        _global_config.embedding_model = embedding_model
    if output_dimensionality is not None:
        _global_config.output_dimensionality = output_dimensionality
    if dpi is not None:
        _global_config.dpi = dpi
    return _global_config


def get_config() -> OKFConfig:
    """Return the current global OKFConfig."""
    return _global_config


def reset_config() -> None:
    """Reset the global OKFConfig to defaults."""
    global _global_config
    _global_config = OKFConfig()
