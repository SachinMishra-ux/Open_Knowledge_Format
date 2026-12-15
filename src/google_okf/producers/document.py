import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Union

from google_okf.core.config import get_config, resolve_api_key
from google_okf.core.models import Concept
from google_okf.embeddings.gemini import GeminiEmbedder
from google_okf.producers.base import BaseProducer
from google_okf.producers.page_renderer import (
    SUPPORTED_DOCUMENT_EXTENSIONS,
    DocumentPage,
    extract_document_pages,
)

logger = logging.getLogger(__name__)


class DocumentProducer(BaseProducer):
    """
    Producer that imports documents (PDF, DOCX, DOC, PPTX, PPT, MD, TXT) from a directory
    and converts them into OKF Markdown Concepts using page-wise chunking.

    When a Gemini / Google API key is configured (via constructor arguments,
    `google_okf.configure(...)`, or `embed=True` with `GEMINI_API_KEY`/`GOOGLE_API_KEY`),
    each document page is rendered to a PNG image and embedded using Google's multimodal
    Gemini Embedding 2 model (`gemini-embedding-2`).
    """

    def __init__(
        self,
        source_dir: Union[Path, str],
        output_prefix: str = "documents",
        tags: Optional[List[str]] = None,
        page_wise: bool = True,
        gemini_api_key: Optional[str] = None,
        google_api_key: Optional[str] = None,
        embed: Optional[bool] = None,
        embedding_model: Optional[str] = None,
        output_dimensionality: Optional[int] = None,
        save_page_images: bool = False,
        dpi: Optional[int] = None,
        embedder: Optional[GeminiEmbedder] = None,
    ):
        """
        Args:
            source_dir: Directory containing the source documents.
            output_prefix: Subfolder path prefix for concept IDs (e.g. 'documents/financials').
            tags: Global tags to apply to all imported documents.
            page_wise: Chunk multi-page documents page-by-page into individual OKF Concepts (default: True).
            gemini_api_key: Gemini API key for multimodal page embeddings (alias for google_api_key).
            google_api_key: Google AI API key for multimodal page embeddings.
            embed: Explicitly enable/disable Gemini Embedding 2. Defaults to True if an API key
                is explicitly passed, configured via `google_okf.configure()`, or `embedder` is supplied.
            embedding_model: Gemini embedding model name (default: 'gemini-embedding-2').
            output_dimensionality: Optional vector dimension (e.g. 768, 1536, 3072).
            save_page_images: If True, persist rendered page PNG images inside the OKF bundle.
            dpi: DPI for rendering pages to images (default: 150).
            embedder: Optional pre-initialized GeminiEmbedder instance (useful for custom setups/testing).
        """
        self.source_dir = Path(source_dir)
        self.output_prefix = output_prefix
        self.tags = tags or []
        self.page_wise = page_wise
        self.save_page_images = save_page_images

        cfg = get_config()
        self.dpi = dpi if dpi is not None else cfg.dpi

        # Determine whether embeddings should be generated
        explicit_or_configured_key = resolve_api_key(
            gemini_api_key=gemini_api_key,
            google_api_key=google_api_key,
            use_env=False,
        )
        should_embed = (
            embed
            if embed is not None
            else (embedder is not None or explicit_or_configured_key is not None)
        )

        self.embedder: Optional[GeminiEmbedder] = None
        if should_embed:
            if embedder is not None:
                self.embedder = embedder
            else:
                self.embedder = GeminiEmbedder(
                    gemini_api_key=gemini_api_key,
                    google_api_key=google_api_key,
                    model=embedding_model,
                    output_dimensionality=output_dimensionality,
                )

    def _make_description(self, text: str, fallback: str) -> str:
        snippet = text[:150].strip().replace("\n", " ")
        if not snippet:
            return fallback
        return f"{snippet}..." if len(text) > 150 else snippet

    def _embed_page(self, page: DocumentPage) -> Optional[List[float]]:
        if self.embedder is None:
            return None
        return self.embedder.embed_page(
            image_bytes=page.image_bytes,
            text=page.text,
            mime_type=page.mime_type,
        )

    def produce(self) -> Dict[str, Concept]:
        concepts: Dict[str, Concept] = {}
        if not self.source_dir.exists() or not self.source_dir.is_dir():
            logger.warning(
                f"Source directory '{self.source_dir}' does not exist or is not a directory."
            )
            return concepts

        need_images = self.embedder is not None or self.save_page_images

        for root, _, files in os.walk(self.source_dir):
            for file in sorted(files):
                file_path = Path(root) / file
                ext = file_path.suffix.lower()

                if ext not in SUPPORTED_DOCUMENT_EXTENSIONS:
                    continue

                rel_path = file_path.relative_to(self.source_dir)
                concept_subpath = rel_path.with_suffix("")
                base_concept_id = (
                    f"{self.output_prefix}/{concept_subpath}"
                    if self.output_prefix
                    else str(concept_subpath)
                ).replace("\\", "/")

                try:
                    pages = extract_document_pages(
                        file_path,
                        render_images=need_images,
                        dpi=self.dpi,
                    )
                    if not pages:
                        continue

                    mod_time = datetime.fromtimestamp(file_path.stat().st_mtime)
                    resource_uri = file_path.resolve().as_uri()
                    doc_title = file_path.stem.replace("_", " ").replace("-", " ").title()
                    base_tags = self.tags.copy()
                    if ext[1:] not in base_tags:
                        base_tags.append(ext[1:])

                    if not self.page_wise or len(pages) == 1:
                        # Single-page document or page_wise=False
                        combined_text = (
                            pages[0].text
                            if len(pages) == 1
                            else "\n\n---\n\n".join(
                                f"## Page {p.page_number}\n\n{p.text}" for p in pages
                            )
                        )
                        description = self._make_description(
                            combined_text, f"Imported {ext[1:].upper()} file"
                        )
                        vector = self._embed_page(pages[0]) if self.embedder else None

                        extra_fields = {
                            "source_document": file_path.name,
                            "page_number": 1,
                            "total_pages": len(pages),
                            "chunking_strategy": "page_wise" if self.page_wise else "full_document",
                        }
                        page_img_bytes = None
                        if self.save_page_images and pages[0].image_bytes:
                            extra_fields["page_image"] = f"assets/{file_path.stem}_page_1.png"
                            page_img_bytes = pages[0].image_bytes

                        concept = Concept(
                            type="Document",
                            title=doc_title,
                            description=description,
                            resource=resource_uri,
                            tags=base_tags,
                            timestamp=mod_time,
                            body=combined_text,
                            embedding=vector,
                            embedding_model=self.embedder.model if vector is not None else None,
                            embedding_dimensions=len(vector) if vector is not None else None,
                            page_image_bytes=page_img_bytes,
                            **extra_fields,
                        )
                        concepts[base_concept_id] = concept
                        logger.info(f"Processed document: {rel_path} -> {base_concept_id}")
                    else:
                        # Multi-page document: create parent overview + one OKF Concept per page
                        doc_stem = file_path.stem
                        toc_lines = [
                            f"# {doc_title}",
                            "",
                            f"**Source:** `{file_path.name}`  ",
                            f"**Total Pages:** {len(pages)}  ",
                            "**Chunking Strategy:** Page-wise",
                            "",
                            "## Pages",
                            "",
                        ]

                        for page in pages:
                            page_concept_id = f"{base_concept_id}/page_{page.page_number}"
                            page_title = f"{doc_title} - Page {page.page_number}"
                            page_desc = self._make_description(
                                page.text,
                                f"Page {page.page_number} of {len(pages)} from {file_path.name}",
                            )
                            page_tags = base_tags + [f"page-{page.page_number}"]

                            # Build navigation footer for Graph-RAG traversal
                            nav_links = [f"[↑ {doc_title}](../{doc_stem}.md)"]
                            if page.page_number > 1:
                                nav_links.append(
                                    f"[← Previous Page](page_{page.page_number - 1}.md)"
                                )
                            if page.page_number < page.total_pages:
                                nav_links.append(
                                    f"[Next Page →](page_{page.page_number + 1}.md)"
                                )

                            page_body_parts = []
                            if page.text:
                                page_body_parts.append(page.text)
                            else:
                                page_body_parts.append(
                                    f"*(Visual / non-text content on page {page.page_number})*"
                                )
                            page_body_parts.append("\n---\n" + " | ".join(nav_links))
                            page_body = "\n".join(page_body_parts)

                            vector = self._embed_page(page) if self.embedder else None

                            extra_fields = {
                                "source_document": file_path.name,
                                "page_number": page.page_number,
                                "total_pages": page.total_pages,
                                "chunking_strategy": "page_wise",
                            }
                            page_img_bytes = None
                            if self.save_page_images and page.image_bytes:
                                extra_fields["page_image"] = f"assets/page_{page.page_number}.png"
                                page_img_bytes = page.image_bytes

                            page_concept = Concept(
                                type="Document Page",
                                title=page_title,
                                description=page_desc,
                                resource=f"{resource_uri}#page={page.page_number}",
                                tags=page_tags,
                                timestamp=mod_time,
                                body=page_body,
                                embedding=vector,
                                embedding_model=self.embedder.model if vector is not None else None,
                                embedding_dimensions=len(vector) if vector is not None else None,
                                page_image_bytes=page_img_bytes,
                                **extra_fields,
                            )
                            concepts[page_concept_id] = page_concept

                            snippet_preview = page_desc[:90]
                            toc_lines.append(
                                f"- [Page {page.page_number}]({doc_stem}/page_{page.page_number}.md) — {snippet_preview}"
                            )

                        parent_concept = Concept(
                            type="Document",
                            title=doc_title,
                            description=(
                                f"Page-wise OKF index for {file_path.name} ({len(pages)} pages)."
                            ),
                            resource=resource_uri,
                            tags=base_tags,
                            timestamp=mod_time,
                            body="\n".join(toc_lines),
                            embedding_model=self.embedder.model if self.embedder else None,
                            source_document=file_path.name,
                            total_pages=len(pages),
                            chunking_strategy="page_wise",
                        )
                        concepts[base_concept_id] = parent_concept
                        logger.info(
                            f"Processed multi-page document: {rel_path} -> {base_concept_id} ({len(pages)} pages)"
                        )
                except Exception as e:
                    logger.error(f"Failed to process document {file_path}: {e}")

        return concepts
