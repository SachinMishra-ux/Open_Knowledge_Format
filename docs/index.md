# google-okf

`google-okf` is an open-source Python library designed to automatically connect to enterprise data sources and convert them into the standard **Google Open Knowledge Format (OKF)**.

By standardizing documents (PDF, DOCX, DOC, PPTX, PPT, Markdown, TXT) and database schemas (MySQL, MongoDB) into clean, **page-wise Markdown files** with structured YAML frontmatter and optional **Gemini Embedding 2** multimodal page vectors, `google-okf` acts as the context-assembly and embedding layer for Retrieval-Augmented Generation (RAG) pipelines and agentic AI systems.

* **PyPI Link**: [google-okf on PyPI](https://pypi.org/project/google-okf/)
* **Repository**: [GitHub Repository](https://github.com/SachinMishra-ux/Open_Knowledge_Format)
* **Research Paper (Zenodo DOI)**: [10.5281/zenodo.25228365](https://doi.org/10.5281/zenodo.25228365)
* **Author ORCID**: [0009-0006-0792-9084](https://orcid.org/0009-0006-0792-9084)

---

## 🧩 RAG Pipeline Integration Flow

`google-okf` acts as the ingestion, page-wise chunking, and multimodal embedding layer in your intelligence stack:

![RAG Pipeline Diagram](img/rag_pipeline_diagram.png)

---

## ⚡ What's New in v0.2.0: Page-Wise Chunking & Gemini Embedding 2

Instead of splitting documents with brittle recursive character splitters, `google-okf` uses **page-wise chunking** and Google's multimodal **`gemini-embedding-2`** model:

1. **Broad Document Support**: Reads **PDF**, **DOCX**, **DOC**, **PPTX**, **PPT**, **Markdown**, and **TXT** files.
2. **Page-Wise OKF Bundles**: Multi-page documents are split cleanly into one OKF Markdown Concept per page/slide (`documents/<name>/page_1.md`, `page_2.md`, …) with a linked parent overview (`documents/<name>.md`) and prev/next navigation links for Graph-RAG.
3. **Multimodal Page-to-Image Embeddings**: Bring your own **Gemini API key** (`GEMINI_API_KEY`) or **Google API key** (`GOOGLE_API_KEY`). Each page/slide is rendered to a PNG image and embedded with **`gemini-embedding-2`** (default 3072 dims, or Matryoshka `768` / `1536`).
4. **Vector DB Agnostic Output**: Vectors and metadata are automatically written to **`embeddings.jsonl`** alongside your Markdown bundle, ready to upsert into **Pinecone, Qdrant, Chroma, AWS S3 Vectors, Milvus, pgvector, or Weaviate**.

---

## Getting Started

### Installation

!!! note "Installation Steps"
    You can install the library using `pip` from PyPI:
    ```bash
    pip install google-okf
    ```

    Or using `uv` inside your virtual environment:
    ```bash
    uv add google-okf
    ```

---

## Quickstart (CLI)

`google-okf` includes a CLI tool to initialize, generate, embed, and validate OKF bundles:

### 1. Initialize a Bundle
Create a blank OKF folder structure with default subdirectories:
```bash
google-okf init my_knowledge_bundle
```

### 2. Produce Page-Wise OKF Markdown + Gemini Embedding 2 Vectors
Import a directory of PDF / Word / PowerPoint / Markdown / TXT files into your bundle:

```bash
# Page-wise Markdown bundle (no API key required)
google-okf produce --type files --src-dir ./raw_documents --out-dir my_knowledge_bundle

# With Gemini Embedding 2 (pass key directly or set GEMINI_API_KEY / GOOGLE_API_KEY)
google-okf produce --type files \
  --src-dir ./raw_documents \
  --out-dir my_knowledge_bundle \
  --gemini-api-key "$GEMINI_API_KEY" \
  --embedding-dim 768 \
  --save-page-images
```

Or using a YAML configuration file (`config.yaml`):
```yaml
producer: files
source_dir: ./raw_documents
output_dir: my_knowledge_bundle
gemini_api_key: "YOUR_GEMINI_API_KEY"   # or set GEMINI_API_KEY / GOOGLE_API_KEY with embed: true
embedding_model: gemini-embedding-2
output_dimensionality: 768
page_wise: true
save_page_images: true
```
```bash
google-okf produce --config config.yaml
```

### 3. Validate Link Compliance
Verify that all YAML frontmatter compiles and all internal relative markdown links resolve correctly:
```bash
google-okf lint my_knowledge_bundle
```

---

## Quickstart (Python) & Vector Database Upsert

```python
import google_okf
from google_okf import DocumentProducer, write_bundle, read_bundle, read_embeddings

# 1. Configure your Gemini or Google API key
google_okf.configure(
    gemini_api_key="YOUR_API_KEY",  # or google_api_key="YOUR_API_KEY"
    output_dimensionality=768,      # optional: 768, 1536, or 3072 (default)
)

# 2. Generate page-wise Markdown concepts + multimodal page-image embeddings
producer = DocumentProducer(
    source_dir="./raw_documents",
    output_prefix="documents",
    page_wise=True,
    save_page_images=True,
)
concepts = producer.produce()
write_bundle("my_knowledge_bundle", concepts)

# 3. Load vectors + Markdown bodies and upsert into ANY vector database
bundle = read_bundle("my_knowledge_bundle")
records = read_embeddings("my_knowledge_bundle")

for concept_id, record in records.items():
    vector = record["embedding"]              # List[float] from gemini-embedding-2
    metadata = record["metadata"]             # type, title, page_number, source_document, tags, ...
    markdown_text = bundle[concept_id].body   # Clean page-wise Markdown context
    # vector_db.upsert(id=concept_id, values=vector, metadata={**metadata, "text": markdown_text})
```

### Generated Bundle Layout
```text
my_knowledge_bundle/
├── embeddings.jsonl                      # Multimodal vectors + metadata for any vector DB
└── documents/
    ├── q4_report.md                      # Parent index linking all pages
    └── q4_report/
        ├── page_1.md                     # Page 1 OKF Markdown Concept
        ├── page_2.md                     # Page 2 OKF Markdown Concept
        └── assets/                       # Rendered PNGs (when save_page_images=True)
            ├── page_1.png
            └── page_2.png
```
