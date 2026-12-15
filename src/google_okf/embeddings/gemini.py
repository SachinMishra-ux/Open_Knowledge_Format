import logging
from typing import List, Optional

from google_okf.core.config import DEFAULT_EMBEDDING_MODEL, get_config, resolve_api_key

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:
    genai = None
    genai_types = None

logger = logging.getLogger(__name__)


class GeminiEmbedder:
    """
    Multimodal embedder powered by Google's Gemini Embedding 2 model (`gemini-embedding-2`).

    Supports embedding rendered document page images (PNG/JPEG) as well as text
    into a unified vector space, ready for insertion into any vector database.
    """

    def __init__(
        self,
        gemini_api_key: Optional[str] = None,
        google_api_key: Optional[str] = None,
        model: Optional[str] = None,
        output_dimensionality: Optional[int] = None,
    ):
        if genai is None or genai_types is None:
            raise ImportError(
                "google-genai is required for Gemini embeddings. "
                "Install it with: pip install google-genai"
            )

        cfg = get_config()
        self.api_key = resolve_api_key(
            gemini_api_key=gemini_api_key,
            google_api_key=google_api_key,
            use_env=True,
        )
        if not self.api_key:
            raise ValueError(
                "No Gemini/Google API key provided. Pass `gemini_api_key` or `google_api_key`, "
                "call `google_okf.configure(gemini_api_key=...)`, or set the "
                "`GEMINI_API_KEY` / `GOOGLE_API_KEY` environment variable."
            )

        self.model = model or cfg.embedding_model or DEFAULT_EMBEDDING_MODEL
        self.output_dimensionality = (
            output_dimensionality
            if output_dimensionality is not None
            else cfg.output_dimensionality
        )
        self._client = genai.Client(api_key=self.api_key)

    def _build_config(self):
        if self.output_dimensionality is not None:
            return genai_types.EmbedContentConfig(
                output_dimensionality=self.output_dimensionality
            )
        return None

    def embed_image(
        self,
        image_bytes: bytes,
        mime_type: str = "image/png",
        text_context: Optional[str] = None,
    ) -> List[float]:
        """
        Generate a multimodal embedding vector from a rendered document page image.

        Args:
            image_bytes: Raw image bytes (PNG or JPEG).
            mime_type: Image MIME type (default: 'image/png').
            text_context: Optional text to co-embed alongside the page image.

        Returns:
            List of floats representing the embedding vector.
        """
        contents = [
            genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        ]
        if text_context:
            contents.append(text_context)

        config = self._build_config()
        kwargs = {"model": self.model, "contents": contents}
        if config is not None:
            kwargs["config"] = config

        response = self._client.models.embed_content(**kwargs)
        return list(response.embeddings[0].values)

    def embed_text(self, text: str) -> List[float]:
        """
        Generate an embedding vector from plain text using Gemini Embedding 2.

        Args:
            text: Text content to embed.

        Returns:
            List of floats representing the embedding vector.
        """
        config = self._build_config()
        kwargs = {"model": self.model, "contents": text}
        if config is not None:
            kwargs["config"] = config

        response = self._client.models.embed_content(**kwargs)
        return list(response.embeddings[0].values)

    def embed_page(
        self,
        image_bytes: Optional[bytes] = None,
        text: Optional[str] = None,
        mime_type: str = "image/png",
    ) -> List[float]:
        """
        Embed a document page, preferring its rendered page image for full
        multimodal understanding (layout, tables, charts, diagrams) and falling
        back to text only if no image bytes are available.
        """
        if image_bytes:
            return self.embed_image(image_bytes=image_bytes, mime_type=mime_type)
        if text:
            return self.embed_text(text)
        raise ValueError("Either `image_bytes` or `text` must be provided to embed a page.")
