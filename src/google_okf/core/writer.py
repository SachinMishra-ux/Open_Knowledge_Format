import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Union
from google_okf.core.models import Concept

EMBEDDINGS_FILENAME = "embeddings.jsonl"


def write_concept(bundle_dir: Union[Path, str], concept_id: str, concept: Concept) -> Path:
    """
    Save a Concept to the bundle directory.
    If the concept has attached page image bytes and a `page_image` relative path in
    its frontmatter, the PNG image is also written to the bundle.

    Args:
        bundle_dir: The root directory of the OKF bundle.
        concept_id: The relative path/identity of the concept (e.g. 'tables/users').
        concept: The Concept model instance.

    Returns:
        The absolute path to the written markdown file.
    """
    bundle_path = Path(bundle_dir)
    # Ensure the concept_id doesn't end with .md
    if concept_id.endswith(".md"):
        concept_id = concept_id[:-3]

    file_path = bundle_path / f"{concept_id}.md"

    # Create parent directories if they don't exist
    file_path.parent.mkdir(parents=True, exist_ok=True)

    file_content = concept.to_file_content()
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(file_content)

    # Optionally persist rendered page image if attached to the concept
    if concept.page_image_bytes:
        page_image_rel = None
        if concept.model_extra:
            page_image_rel = concept.model_extra.get("page_image")
        if page_image_rel:
            img_path = (file_path.parent / page_image_rel).resolve()
            img_path.parent.mkdir(parents=True, exist_ok=True)
            with open(img_path, "wb") as img_file:
                img_file.write(concept.page_image_bytes)

    return file_path


def _serialize_metadata(frontmatter: Dict) -> Dict:
    """Ensure frontmatter metadata values are JSON-serializable."""
    serialized = {}
    for k, v in frontmatter.items():
        if isinstance(v, datetime):
            serialized[k] = v.isoformat()
        else:
            serialized[k] = v
    return serialized


def write_bundle(bundle_dir: Union[Path, str], concepts: Dict[str, Concept]) -> None:
    """
    Write a collection of concepts into a bundle directory.

    If any concepts carry Gemini embedding vectors (`concept.embedding`), this also
    writes `<bundle_dir>/embeddings.jsonl` containing the vectors and concept metadata,
    ready for direct ingestion into any vector database.

    Args:
        bundle_dir: The root directory of the OKF bundle.
        concepts: A dictionary mapping concept IDs (e.g. 'tables/users') to Concept objects.
    """
    bundle_path = Path(bundle_dir)
    bundle_path.mkdir(parents=True, exist_ok=True)

    embedding_records = []

    for concept_id, concept in concepts.items():
        write_concept(bundle_path, concept_id, concept)
        if concept.embedding is not None:
            clean_id = concept_id[:-3] if concept_id.endswith(".md") else concept_id
            embedding_records.append(
                {
                    "concept_id": clean_id,
                    "embedding": concept.embedding,
                    "embedding_model": concept.embedding_model,
                    "embedding_dimensions": concept.embedding_dimensions or len(concept.embedding),
                    "metadata": _serialize_metadata(concept.get_frontmatter()),
                }
            )

    if embedding_records:
        embeddings_path = bundle_path / EMBEDDINGS_FILENAME
        with open(embeddings_path, "w", encoding="utf-8") as ef:
            for record in embedding_records:
                ef.write(json.dumps(record, ensure_ascii=False) + "\n")
