# google-okf

[![PyPI version](https://img.shields.io/pypi/v/google-okf.svg)](https://pypi.org/project/google-okf/)
[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25228365-blue.svg)](https://doi.org/10.5281/zenodo.25228365)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0006--0792--9084-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0009-0006-0792-9084)
[![CI Testing](https://github.com/SachinMishra-ux/Open_Knowledge_Format/actions/workflows/ci.yml/badge.svg)](https://github.com/SachinMishra-ux/Open_Knowledge_Format/actions/workflows/ci.yml)
[![Python versions](https://img.shields.io/badge/python-3.12%20%7C%203.13%20%7C%203.14%20%7C%203.15-blue.svg)](https://pypi.org/project/google-okf/)
[![Platforms](https://img.shields.io/badge/platform-linux%20%7C%20macos%20%7C%20windows-lightgrey.svg)](https://github.com/SachinMishra-ux/Open_Knowledge_Format/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

`google-okf` is a production-grade, open-source Python library designed to automatically connect to various enterprise data sources and convert them into the standard **Google Open Knowledge Format (OKF)**. 

By standardizing database schemas, collections, documentation, playbooks, and APIs into clean Markdown files with structured YAML frontmatter, `google-okf` acts as the critical intermediate context-assembly layer for Retrieval-Augmented Generation (RAG) pipelines and agentic AI systems.

---

## 📚 Interactive Documentation

For detailed installation guides, programmatic APIs, and configuration references:
👉 **[google-okf Documentation Site](https://sachinmishra-ux.github.io/Open_Knowledge_Format/)**

---

## 🧩 Role in the RAG Pipeline

Standard RAG pipelines often struggle with raw data ingestion. Extracting text from documents or querying database schemas directly yields fragmented, unstructured contexts that degrade LLM retrieval accuracy.

`google-okf` acts as the **Ingestion & Semantic Translation Layer** before the chunking and embedding steps. By converting raw data sources into a structured directory of Markdown files with rich YAML metadata and cross-referenced hyperlinks, it enables **Metadata-RAG (filtered search)** and **Graph-RAG (traversing relational entities)**.

### RAG Pipeline Ingestion Flow:
![RAG Pipeline Diagram](https://raw.githubusercontent.com/SachinMishra-ux/Open_Knowledge_Format/main/resources/rag_pipeline_diagram.png)

---

## What is Google OKF?

The **Open Knowledge Format (OKF v0.1)** is an open, vendor-neutral standard introduced by Google Cloud to formalize the "LLM Wiki" pattern. Instead of feeding raw, fragmented, and inconsistent documentation or database formats directly into vector databases, OKF structures knowledge into a unified, version-controlled (Git-friendly) directory tree:
1. **YAML Frontmatter**: Self-describing metadata for routing, filtering, and identification (requires a `type` field; recommends `title`, `description`, `resource` URI, `tags`, and `timestamp`).
2. **Markdown Body**: Structurally clean, human- and LLM-readable text content.
3. **Semantic Links**: Standard markdown links mapping relationships between concepts, enabling AI agents to walk and traverse a semantic knowledge graph.

---

## ⚡ Highlighted Features

* **🔌 Multimodal Page-Wise Document Connector (`DocumentProducer`)**:
  * Extracts content from **PDF**, **DOCX**, **DOC**, **PPTX**, **PPT**, **Markdown**, and **TXT** files.
  * Uses **page-wise chunking** (instead of recursive character splitting), producing one OKF Markdown Concept per page/slide with cross-linked parent and prev/next navigation.
  * Converts each page/slide to a PNG image and generates multimodal embeddings with Google's **Gemini Embedding 2** (`gemini-embedding-2`) whenever a Gemini or Google API key is configured.
  * Automatically writes `embeddings.jsonl` alongside the OKF Markdown bundle so vectors can be inserted directly into any vector database.
* **🗄️ Relational Database Connector (`MySQLProducer`)**:
  * Scans table schemas, column types, primary keys, and foreign keys.
  * Auto-generates clean Markdown schema tables.
  * Automatically maps foreign keys into **relative markdown links** (forming a semantic entity graph).
  * Automatically handles SSL negotiation for secure databases (e.g. AWS RDS or Aiven).
* **🍃 NoSQL MongoDB Connector (`MongoDBProducer`)**:
  * Samples documents from specified collections to **dynamically infer BSON schema structures**.
  * Outputs collection concepts with type structures mapped to Markdown.
* **🛠️ Command Line Interface (`google-okf` CLI)**:
  * `google-okf init`: Bootstrap a blank bundle.
  * `google-okf produce`: Run connectors using command arguments or a YAML configuration file.
  * `google-okf lint`: Verify YAML syntax, required frontmatter fields, and check for broken relative links.
* **🏗️ Extensible `BaseProducer`**:
  * Easy-to-use abstract interface to write custom connectors for any proprietary data source (e.g., Notion, Jira, Slack, S3).
* **🤖 Modern CI/CD Publishing**:
  * Verified unit tests running across Python `3.12`, `3.13`, `3.14`, and `3.15` on Windows, macOS M1/M2, and Linux.
  * Secure release deployments using **OIDC Trusted Publishing** to PyPI.

---

## Installation

Install the package via `pip`:
```bash
pip install google-okf
```

Or using `uv` (recommended):
```bash
uv add google-okf
```

---

## Command Line Interface (CLI)

The library provides a CLI tool named `google-okf`.

### 1. Initialize a Bundle
Create a blank OKF folder structure with default subdirectories:
```bash
google-okf init my_knowledge_bundle
```

### 2. Run a Producer
Run a connector to extract metadata from a source and write it into a bundle folder:

**Flat Files (Page-Wise Chunking):**
```bash
google-okf produce --type files --src-dir ./raw_documents --out-dir my_knowledge_bundle
```

**Flat Files with Gemini Embedding 2 (Multimodal Page-to-Image Embeddings):**
```bash
# Using --gemini-api-key (or --google-api-key)
google-okf produce --type files --src-dir ./raw_documents --out-dir my_knowledge_bundle \
  --gemini-api-key "$GEMINI_API_KEY" --embedding-dim 768 --save-page-images

# Or using GEMINI_API_KEY / GOOGLE_API_KEY from environment
export GEMINI_API_KEY="your-api-key"
google-okf produce --type files --src-dir ./raw_documents --out-dir my_knowledge_bundle --embed
```

**MySQL / Relational DB:**
```bash
google-okf produce --type mysql --uri "mysql+pymysql://user:pass@host:port/dbname?ssl-mode=REQUIRED" --out-dir my_knowledge_bundle
```

**MongoDB:**
```bash
google-okf produce --type mongodb --uri "mongodb+srv://user:pass@cluster.mongodb.net/" --db-name "my_database" --out-dir my_knowledge_bundle
```

### 3. Using a Configuration File
You can also store connection details or Gemini embedding settings in a YAML config file (`config.yaml`):
```yaml
producer: files
source_dir: "./raw_documents"
output_dir: "my_knowledge_bundle"
gemini_api_key: "YOUR_GEMINI_API_KEY"  # or use GEMINI_API_KEY / GOOGLE_API_KEY env var with embed: true
embedding_model: "gemini-embedding-2"
output_dimensionality: 768
page_wise: true
save_page_images: true
```
And run it with:
```bash
google-okf produce --config config.yaml
```

### 4. Lint and Validate Compliance
Verify that all YAML frontmatter compiles, required fields are present, and all internal relative markdown links resolve correctly:
```bash
google-okf lint my_knowledge_bundle
```

---

## Programmatic Usage

### 1. Flat Files Import (Page-Wise + Optional Gemini Embedding 2)
```python
import google_okf
from google_okf import DocumentProducer, write_bundle, read_embeddings

# Option A: Configure Gemini / Google API key once for the package
google_okf.configure(
    gemini_api_key="YOUR_GEMINI_API_KEY",  # or google_api_key="..."
    embedding_model="gemini-embedding-2",
    output_dimensionality=768,             # Optional: 768, 1536, or 3072 (default)
)

# Initialize producer for a folder of documents (PDF, DOCX, DOC, PPTX, PPT, MD, TXT)
producer = DocumentProducer(
    source_dir="./financial_statements",
    output_prefix="documents/financials",
    tags=["finance", "annual-report"],
    page_wise=True,                        # Page-wise chunking (default: True)
    save_page_images=True,                 # Optional: also save rendered page PNGs
)

# Extract page-wise Markdown concepts + multimodal page-image embeddings
concepts = producer.produce()
write_bundle("my_okf_bundle", concepts)

# Load vectors + Markdown bodies from my_okf_bundle to insert into ANY vector DB
bundle = google_okf.read_bundle("my_okf_bundle")
records = read_embeddings("my_okf_bundle")

for concept_id, record in records.items():
    vector = record["embedding"]              # List[float] from gemini-embedding-2
    metadata = record["metadata"]             # type, title, page_number, source_document, tags, ...
    markdown_text = bundle[concept_id].body   # Clean page-wise Markdown context
    # vector_db.upsert(id=concept_id, values=vector, metadata={**metadata, "text": markdown_text})
```

**Output Bundle Structure:**
```text
my_okf_bundle/
├── embeddings.jsonl                      # Multimodal Gemini Embedding 2 vectors + metadata
└── documents/
    └── financials/
        ├── q4_report.md                  # Parent index linking all pages
        └── q4_report/
            ├── page_1.md                 # Page 1 OKF Markdown Concept
            ├── page_2.md                 # Page 2 OKF Markdown Concept
            └── assets/                   # Rendered page PNGs (when save_page_images=True)
                ├── page_1.png
                └── page_2.png
```

### 2. MySQL / SQL Database Import
```python
from google_okf import MySQLProducer, write_bundle

# Connection URI (uses SQLAlchemy syntax)
connection_uri = "mysql+pymysql://user:pass@host:16512/defaultdb?ssl-mode=REQUIRED"

producer = MySQLProducer(
    connection_uri=connection_uri,
    output_prefix="database/tables",
    schema="default"  # Optional schema filter
)

# Extract tables, column types, keys, and links
concepts = producer.produce()
write_bundle("my_okf_bundle", concepts)
```

### 3. MongoDB Collection Schema Inference
```python
from google_okf import MongoDBProducer, write_bundle

producer = MongoDBProducer(
    connection_uri="mongodb+srv://user:pass@cluster.mongodb.net/?appName=Cluster",
    database_name="upi_db",
    output_prefix="database/collections",
    sample_size=15  # Number of documents to sample for type inference
)

# Sample documents, infer schemas, and write collections
concepts = producer.produce()
write_bundle("my_okf_bundle", concepts)
```

---

## Troubleshooting

### MongoDB SSL Handshake Failures (`TLSV1_ALERT_INTERNAL_ERROR`)
When connecting to a MongoDB Atlas cluster, you may encounter the following error:
```text
SSL handshake failed: ac-xxx-shard.mongodb.net:27017: [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error (_ssl.c:1010)
```

#### Root Cause
This is a secure connection rejection enforced by the MongoDB Atlas cluster. It occurs because the client IP address from which your script is running is **not whitelisted** in your Atlas database security settings. Passing `tlsAllowInvalidCertificates=True` or modifying certificates in code **will not** bypass this, as the server firewall terminates the TLS negotiation immediately at the TCP/TLS layer.

#### Solution
1. Log in to your **[MongoDB Atlas Console](https://cloud.mongodb.com/)**.
2. Under the **Security** header in the left sidebar, click **Network Access**.
3. Click **+ Add IP Address**.
4. Click **Add Current IP Address** to authorize your local machine, or input `0.0.0.0/0` (Allow Access from Anywhere) to permit connections from any network (useful for transient cloud deployments).
5. Click **Confirm** and wait 1–2 minutes for the access list to deploy.

### MySQL / PyMySQL SSL Connection Parameter Crashing
When passing connection URLs that require SSL (e.g. from providers like Aiven or AWS RDS), using `ssl-mode=REQUIRED` in query parameters can cause the PyMySQL driver to throw an exception: `Connection.__init__() got an unexpected keyword argument 'ssl-mode'`.

#### Solution
`google-okf` automatically intercepts query parameters containing `ssl-mode`, `ssl_mode`, or `ssl=true`. It strips them from the raw connection string so the driver does not crash, and configures the engine to pass the required SSL context parameters (`connect_args={"ssl": {}}`) under the hood to ensure an encrypted channel. No manual dictionary setup is necessary.

---

## Contributing & Testing

Development is managed using `uv` or `pip`. To run unit tests locally:
```bash
# Clone the repository
git clone https://github.com/SachinMishra-ux/Open_Knowledge_Format.git
cd Open_Knowledge_Format

# Sync dependencies and run tests
uv sync
uv run python -m unittest discover tests
```

---

## 🗺️ Roadmap & Upcoming Features

To bridge the gap between raw enterprise datasets and production-grade RAG, we are actively developing the following extensions:

* **✅ Multimodal Page-Wise Document Ingestion & Gemini Embedding 2 (Shipped in v0.2.0)**
  * Supports **PDF, DOCX, DOC, PPTX, PPT, MD, and TXT** with page-wise chunking, page-to-PNG rendering, `gemini-embedding-2` multimodal embeddings, and vector-DB-agnostic `embeddings.jsonl` export.
  
* **🔌 Enterprise-Grade Connectors**
  * **Current Limit**: Supports PDF/DOCX flat files, MySQL, and MongoDB.
  * **Upcoming Upgrade**: Native support for **PostgreSQL**, cloud data warehouses (BigQuery, Snowflake), and enterprise suite systems like **SAP** to automatically map large enterprise resource networks into OKF.

* **🧠 Semantic Relation Auto-Discovery**
  * **Upcoming Upgrade**: Machine learning utilities to automatically scan imported markdown documents, detect semantic linkages (e.g., table-to-table dependencies, topic cross-references), and write relative markdown links to build a Graph-RAG-ready schema tree.

---

## 📄 Research Paper & Citation

If you use `google-okf` or the Page-Wise Multimodal OKF Chunking methodology in your research or production systems, please cite:

> **Mishra, S. (2026).** *Page-Wise Multimodal Chunking with the Open Knowledge Format: Eliminating Structural Fragmentation for Grounded Retrieval-Augmented Generation.* Zenodo. https://doi.org/10.5281/zenodo.25228365

```bibtex
@misc{mishra2026pagewiseokf,
  author    = {Sachin Mishra},
  title     = {Page-Wise Multimodal Chunking with the Open Knowledge Format: Eliminating Structural Fragmentation for Grounded Retrieval-Augmented Generation},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.25228365},
  url       = {https://doi.org/10.5281/zenodo.25228365}
}
```

---

## 👤 Author

* **Sachin Mishra**  
  * 🆔 ORCID: [0009-0006-0792-9084](https://orcid.org/0009-0006-0792-9084)
  * 📧 Email: [sachin19566@gmail.com](mailto:sachin19566@gmail.com)
  * 🐙 GitHub: [@SachinMishra-ux](https://github.com/SachinMishra-ux)

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
