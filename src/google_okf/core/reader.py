import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union
from google_okf.core.models import Concept
from google_okf.core.writer import EMBEDDINGS_FILENAME

RESERVED_FILENAMES = {"index.md", "log.md"}


def read_concept(file_path: Union[Path, str]) -> Concept:
    """
    Read a single concept file from disk.

    Args:
        file_path: Path to the concept markdown file.

    Returns:
        A parsed Concept instance.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()
    return Concept.from_file_content(content)


def read_embeddings(bundle_dir: Union[Path, str]) -> Dict[str, Dict[str, Any]]:
    """
    Read embeddings from `<bundle_dir>/embeddings.jsonl` if present.

    Returns:
        A dictionary mapping `concept_id` -> record dict containing `embedding`,
        `embedding_model`, `embedding_dimensions`, and `metadata`.
    """
    bundle_path = Path(bundle_dir)
    embeddings_path = bundle_path / EMBEDDINGS_FILENAME
    records: Dict[str, Dict[str, Any]] = {}

    if not embeddings_path.exists():
        return records

    with open(embeddings_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            concept_id = record.get("concept_id")
            if concept_id:
                records[concept_id] = record

    return records


def read_bundle(bundle_dir: Union[Path, str]) -> Dict[str, Concept]:
    """
    Scan and read an entire OKF bundle directory.
    If `<bundle_dir>/embeddings.jsonl` exists, attaches each concept's embedding vector.

    Args:
        bundle_dir: Path to the bundle directory.

    Returns:
        A dictionary mapping Concept IDs (relative paths without '.md') to Concept instances.
    """
    bundle_path = Path(bundle_dir)
    concepts: Dict[str, Concept] = {}

    if not bundle_path.exists() or not bundle_path.is_dir():
        return concepts

    for root, _, files in os.walk(bundle_path):
        for file in files:
            if not file.endswith(".md"):
                continue
            if file in RESERVED_FILENAMES:
                continue

            full_path = Path(root) / file
            # Compute relative path as Concept ID
            rel_path = full_path.relative_to(bundle_path)
            concept_id = str(rel_path.with_suffix("")).replace("\\", "/")

            try:
                concepts[concept_id] = read_concept(full_path)
            except Exception as e:
                raise ValueError(f"Error reading concept file '{rel_path}': {e}") from e

    # Re-attach stored embeddings if embeddings.jsonl is present
    embedding_records = read_embeddings(bundle_path)
    for concept_id, record in embedding_records.items():
        if concept_id in concepts and "embedding" in record:
            concepts[concept_id].embedding = record["embedding"]

    return concepts


def validate_bundle_links(bundle_dir: Union[Path, str]) -> List[Tuple[str, str, str]]:
    """
    Validate that all internal markdown links between concepts in the bundle are valid.

    Args:
        bundle_dir: Path to the bundle directory.

    Returns:
        A list of tuples: (source_concept_id, target_link_path, error_message) for broken links.
    """
    bundle_path = Path(bundle_dir)
    concepts = read_bundle(bundle_path)
    broken_links = []

    # Regular expression to match markdown links: [text](link)
    # Exclude external links starting with http://, https://, mailto:, etc.
    link_pattern = re.compile(r"\[([^\]]*)\]\((?!https?://|mailto:|#)([^\)]+)\)")

    for concept_id, concept in concepts.items():
        # The file location relative to the bundle
        concept_file_path = bundle_path / f"{concept_id}.md"
        concept_dir = concept_file_path.parent

        # Find all local links in the markdown body
        matches = link_pattern.findall(concept.body)
        for text, link in matches:
            # Clean anchors (e.g. table.md#column-id -> table.md)
            clean_link = link.split("#")[0]
            if not clean_link:
                continue

            # Resolve the link relative to the concept file directory
            target_path = (concept_dir / clean_link).resolve()

            # Check if target file exists and is within the bundle
            try:
                resolved_bundle_path = bundle_path.resolve()
                if not target_path.exists():
                    broken_links.append((
                        concept_id,
                        link,
                        f"Target file '{target_path.relative_to(resolved_bundle_path)}' does not exist."
                    ))
                elif not str(target_path).startswith(str(resolved_bundle_path)):
                    broken_links.append((
                        concept_id,
                        link,
                        "Link points outside the bundle directory."
                    ))
            except ValueError:
                broken_links.append((
                    concept_id,
                    link,
                    "Link points outside the bundle directory."
                ))

    return broken_links
