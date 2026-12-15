# Page-Wise Multimodal Chunking with the Open Knowledge Format: Eliminating Structural Fragmentation for Grounded Retrieval-Augmented Generation

**Author:** Sachin Mishra ([ORCID: 0009-0006-0792-9084](https://orcid.org/0009-0006-0792-9084))  
**Affiliation:** Senior Data Scientist & AI Researcher  
**Email:** [sachin19566@gmail.com](mailto:sachin19566@gmail.com)  
**DOI:** [10.5281/zenodo.25228365](https://doi.org/10.5281/zenodo.25228365)  
**Project & Documentation:** [https://sachinmishra-ux.github.io/Open_Knowledge_Format/](https://sachinmishra-ux.github.io/Open_Knowledge_Format/)  
**Date:** December 2026

---

## Abstract

Enterprise Retrieval-Augmented Generation (RAG) pipelines overwhelmingly rely on optical character recognition (OCR) or text extraction followed by recursive character splitting or embedding-based semantic chunking. While convenient for plain prose, these text-only partitioning strategies introduce severe structural failure modes on real-world enterprise documents (PDF reports, Word specifications, and PowerPoint slide decks): they tear tabular headers from numeric rows, discard embedded charts and diagrams, propagate OCR layout errors, and inject fragmented micro-chunks that degrade downstream generation grounding.

In this paper, we present a **Page-Wise Multimodal Chunking** architecture built atop the **Google Open Knowledge Format (OKF)** and implemented in the open-source Python package `google-okf` (v0.2.0). Rather than fragmenting documents along arbitrary character budgets or costly sentence-similarity breakpoints, our approach treats each document page or presentation slide as an atomic multimodal unit. Each page is simultaneously (i) rasterized into a high-resolution PNG image for direct visual embedding and (ii) serialized into a structured OKF Markdown concept enriched with deterministic YAML provenance (`source_document`, `page_number`, `resource#page=N`) and relative Graph-RAG navigation links (`parent`, `previous`, `next`). Crucially, the architecture is **model-agnostic** and **vector-database-agnostic**: it supports natively multimodal encoders including Google's `gemini-embedding-2` (with Matryoshka Representation Learning), open-weights late-interaction Vision-Language Models such as `ColPali`/`ColQwen2`/`ColGemma`, and single-backbone commercial encoders such as `voyage-multimodal-3.5`, exporting portable vectors in `embeddings.jsonl`. Synthesizing empirical evidence from the NVIDIA chunking benchmark, NAACL 2025 semantic chunking evaluations, and the ViDoRe v1/v2 visual retrieval suites alongside a live multi-format verification of `google-okf`, we demonstrate why page-wise multimodal OKF chunking achieves stronger retrieval accuracy, lower cross-document variance, and superior citation grounding.

---

## 1. Introduction

Retrieval-Augmented Generation (RAG) has emerged as the dominant paradigm for grounding Large Language Models (LLMs) in proprietary, domain-specific, and rapidly evolving enterprise knowledge (Lewis et al., 2020). In practice, however, the factual reliability of a production RAG system is bounded by its **ingestion and chunking layer**.

Most production RAG pipelines inherit a text-centric ingestion workflow: binary documents (PDFs, Word files, slide decks) are flattened into raw character streams via PDF parsers or OCR engines, segmented using a *Recursive Character Text Splitter* (e.g., 512–1,024 characters with 10–20% sliding overlap) or a *Semantic Chunker*, and projected into dense text embeddings. On enterprise knowledge assets—annual financial filings, technical architecture decks, legal contracts, and medical guidelines—meaning is encoded not merely in linear prose, but in **2D spatial layout**: multi-column tables, bar charts, footnotes, callout boxes, and slide hierarchy (Faysse et al., 2025).

Text-only chunking introduces four compounding failure modes:
1. **Table and Figure Tearing:** Fixed character budgets slice financial tables between column headers and numeric rows, leaving the LLM with orphaned numbers.
2. **Visual-Semantic Blindness:** Diagrams, trend charts, infographics, and spatial slide layouts are silently dropped or mangled into illegible token streams.
3. **Unfavorable Compute-Accuracy Trade-offs in Semantic Chunking:** Sentence-embedding semantic chunkers incur heavy ingestion latency without consistent downstream gains over fixed-size splitting (Qu, Tu, & Bao, NAACL 2025).
4. **Provenance Loss and Context Dilution:** Returning 10–20 noisy micro-chunks to recover a single analytical fact dilutes the prompt window and exacerbates the *"Lost in the Middle"* positional degradation in modern LLMs (Liu et al., TACL 2024).

Our core thesis is straightforward: *for paginated enterprise documents, the author-designed page or slide is already a coherent semantic and visual unit.* By converting every page into a dual representation—a rendered PNG image embedded by a multimodal encoder and a clean, link-validated OKF Markdown file with YAML frontmatter—`google-okf` eliminates brittle text splitting, preserves full visual fidelity, and delivers verifiable page-level grounding across any vector database or multimodal model.

---

## 2. Background and Related Work

### 2.1 Text Chunking Studies and the Limits of Semantic Splitting
- **Chroma Research (Smith & Troynikov, 2024):** Introduced fine-grained token-level retrieval metrics (precision, recall, IoU) across fixed, recursive, and semantic chunkers, demonstrating up to a ~9% recall swing depending on strategy and parameterization.
- **NVIDIA Chunking Benchmark (2024):** Evaluated token-level vs. page-level chunking across paginated financial, legal, and scientific documents. **Page-level chunking** achieved the **highest overall accuracy (0.648)** and the **lowest standard deviation (σ = 0.107)** across datasets.
- **Qu, Tu, & Bao (NAACL 2025 Findings, `arXiv:2410.13070`):** Evaluated semantic chunking across BEIR and RAGBench on document retrieval, evidence retrieval, and answer generation, concluding that semantic chunking is generally **not worth its computational cost** compared to simpler fixed-size splitting.

### 2.2 Visual Document Retrieval and ViDoRe Benchmarks
- **ColPali & ViDoRe v1 (Faysse et al., ICLR 2025, `arXiv:2407.01449`):** Rendered document pages directly to images and encoded them with PaliGemma-3B + ColBERT-style multi-vector late interaction (`MaxSim`; Khattab & Zaharia, 2020). ColPali achieved **81.3% NDCG@5** on ViDoRe v1, beating the strongest OCR + text-chunking baseline (**67.0% NDCG@5**) by **+14.3 percentage points**.
- **ViDoRe v2 (Macé, Loison, & Faysse, 2025, `arXiv:2505.17166`):** Introduced blind contextual queries, multi-faceted analytical prompts, and multilingual visual documents after ViDoRe v1 saturated above 90% NDCG@5.

### 2.3 Unified Multimodal Embeddings and Matryoshka Scaling
- **Gemini Embedding 2 (Google DeepMind, 2026):** Natively maps text, images, PDFs, audio, and video into a single unified vector space, scoring **64.9 NDCG@10** on ViDoRe v2 with native **Matryoshka Representation Learning (MRL)** (Kusupati et al., NeurIPS 2022) scaling from 3,072 down to 1,536 or 768 dimensions.
- **Voyage Multimodal 3 & 3.5 (Voyage AI, 2024–2026):** Single-backbone interleaved text, image, and video embeddings with MRL (2048 → 256 dims) and quantization; `voyage-multimodal-3.5` outperforms `voyage-multimodal-3` by **+3.03%** across 15+ visual document retrieval benchmarks (ViDoRe, ViDoRe v2, MIRACL-VISION).

### 2.4 Long-Context Grounding
- **Lost in the Middle (Liu et al., TACL 2024, `arXiv:2307.03172`):** Demonstrated a U-shaped attention degradation curve where evidence buried in the middle of long, distractor-heavy prompts causes steep accuracy drops—directly motivating compact, high-precision page-wise retrieval over noisy micro-chunk stuffing.

---

## 3. Why Page-Wise Multimodal Chunking Outperforms Text Splitters

![Figure 1: Document Chunking Paradigms](figures/fig1_chunking_paradigms.svg)

| Chunking Strategy | Visual/Chart Fidelity | Table Integrity | Ingestion Cost | Citation Precision | Primary Limitation |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Fixed-Size / Token | None | Broken | Very Low | Approximate | Arbitrary mid-sentence & mid-table cuts |
| Recursive Character | None | Often Broken | Low | Approximate | Drops charts; fails on multi-column PDFs |
| Semantic Chunking (Qu et al., 2025) | None | Fragile | High (*O(N)* emb.) | Variable | High compute with minimal gain over fixed |
| OCR + Layout Parser | Partial | Moderate | Medium–High | Region-level | Cascading OCR & layout-detection errors |
| **Page-Wise Multimodal OKF (Ours)** | **Full (PNG)** | **Intact** | **Low–Med (1/pg)** | **Exact (`#page=N`)** | Multi-page spans use 1-hop neighbor link |

---

## 4. Architecture: Page-Wise Multimodal Open Knowledge Format (`google-okf v0.2.0`)

![Figure 2: Model-Agnostic Page-Wise Multimodal OKF Architecture](figures/fig2_okf_pipeline_architecture.svg)

### 4.1 Multi-Format Page-Wise Extraction & Rasterization
`google-okf` supports **PDF, DOCX, DOC, PPTX, PPT, MD, and TXT** alongside **MySQL** and **MongoDB** schemas:
- **PDF (`.pdf`):** PyMuPDF extracts per-page text and renders 150 DPI PNGs directly without external `poppler` binaries.
- **Word & PowerPoint (`.docx`, `.doc`, `.pptx`, `.ppt`):** Uses headless LibreOffice → PDF → PyMuPDF when installed, or a zero-dependency pure-Python `python-docx` / `python-pptx` + Pillow PNG renderer (converting tables to Markdown, preserving headings, speaker notes, and embedded images; with native macOS `textutil` fallback for `.doc`).
- **Markdown & Text (`.md`, `.txt`):** Splits on form-feed (`\f`) or `<!-- pagebreak -->` markers and renders uniform PNG pages.

### 4.2 Model-Agnostic Multimodal Embedding & Portable Vector Export
By separating human-readable Markdown from numeric vectors, `write_bundle()` emits:
1. **Parent Overview Concept** (`documents/<doc>.md`) linking to all pages.
2. **Page Concepts** (`documents/<doc>/page_k.md`) with clean YAML frontmatter (`type: Document Page`, `page_number`, `total_pages`, `source_document`, `embedding_model`, `embedding_dimensions`, `page_image`) and Graph-RAG navigation links (`[↑ Overview]`, `[← Previous Page]`, `[Next Page →]`).
3. **Portable Vector Store** (`embeddings.jsonl`) storing `concept_id`, `embedding`, model info, and full OKF metadata for direct ingestion into **Pinecone, Qdrant, Chroma, AWS S3 Vectors, Milvus, pgvector, or Weaviate**.

```python
import google_okf
from google_okf import DocumentProducer, write_bundle, read_bundle, read_embeddings

google_okf.configure(gemini_api_key="YOUR_API_KEY", output_dimensionality=768)

producer = DocumentProducer(
    source_dir="./enterprise_docs",
    output_prefix="documents",
    page_wise=True,
    save_page_images=True,
)
concepts = producer.produce()
write_bundle("./okf_bundle", concepts)

bundle = read_bundle("./okf_bundle")
for concept_id, rec in read_embeddings("./okf_bundle").items():
    vector_db.upsert(
        id=concept_id,
        values=rec["embedding"],
        metadata={**rec["metadata"], "text": bundle[concept_id].body},
    )
```

---

## 5. Comparative Benchmark Synthesis and Grounding Analysis

![Figure 3: Published Empirical Benchmarks](figures/fig3_benchmark_comparison.svg)

| Study / Model | Benchmark | Published Result | Key Finding |
| :--- | :--- | :--- | :--- |
| NVIDIA (2024) | Enterprise Paginated Docs | **0.648 Acc.** (σ = 0.107) | Page-level chunking achieved highest accuracy and lowest variance across financial/legal/research PDFs. |
| Qu et al. (NAACL 2025) | BEIR & RAGBench | No consistent gain | Semantic chunking incurs heavy ingestion compute without statistically significant gains over fixed splitting. |
| ColPali (ICLR 2025) | ViDoRe v1 (NDCG@5) | **81.3%** vs. 67.0% OCR | Direct page-image late interaction beats best OCR + text chunking baseline by **+14.3 pts**. |
| Gemini Embedding 2 (2026) | ViDoRe v2 (NDCG@10) | **64.9** | Single-vector natively multimodal model with MRL scaling (3072d → 768d) on blind contextual visual queries. |
| Voyage Multimodal 3.5 (2026) | 15+ Visual Doc Suites | **+3.03%** over v3 | Single-backbone interleaved text/image/video retrieval with MRL + quantization across ViDoRe v1/v2 & MIRACL-VISION. |

### 5.1 Live Empirical Evaluation on the MiG-29 Flight Manual (`MIG29-Flight-Manual-Pt-1.pdf`)
We benchmarked `google-okf v0.2.0` live on a 10-page representative subset of the 77-page scanned *MiG-29 Flight Manual* (original pages 6, 10, 14, 18, 22, 28, 34, 42, 52, 62 — **0 extractable text characters** across all 77 pages) across 10 technical aerospace queries:

![Figure 5: Live Empirical Benchmark on the MiG-29 Flight Manual](figures/fig5_mig29_empirical_benchmark.svg)

| Pipeline Configuration | Recall@1 | MRR | NDCG@5 | Vector / Page | Ingest / Page | Observed Behavior |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| Recursive Char Splitter (Text) | 0.0% | 0.000 | 0.0% | N/A | — | 0 chars extracted; total ingestion failure |
| Semantic Chunking (Text-Only) | 0.0% | 0.000 | 0.0% | N/A | — | 0 chars extracted; requires brittle OCR |
| **Page-Wise OKF + Gemini 2 (768d MRL)** | **100.0%** | **1.000** | **100.0%** | **3.0 KB** | **3.18 s** | **10/10 Rank-1 hits; 4× smaller index; avg sim 0.534** |
| **Page-Wise OKF + Gemini 2 (3072d Full)** | **100.0%** | **1.000** | **100.0%** | 12.0 KB | 3.36 s | 10/10 Rank-1 hits; full precision; avg sim 0.519 |

### 5.2 Multimodal Embedding Backend Trade-offs (`gemini-embedding-2` vs. `ColPali/ColGemma` vs. `voyage-multimodal-3.5`)

![Figure 6: Multimodal Embedding Backend Trade-offs](figures/fig6_multimodal_model_tradeoffs.svg)

### 5.3 Four Grounding Pillars

![Figure 4: Four Grounding Pillars of Page-Wise Multimodal OKF Retrieval](figures/fig4_grounding_mechanism.svg)

---

## 6. Limitations and Future Work

1. **Cross-Page Tables and Continuous Logs:** Multi-page tables spanning 3+ pages benefit from 1-hop Graph-RAG expansion using OKF `previous`/`next` links.
2. **Single-Vector vs. Multi-Vector Index Footprint:** Single-vector MRL models (`gemini-embedding-2`, `voyage-multimodal-3.5`) fit standard ANN vector DBs cleanly, whereas late-interaction models (`ColPali`/`ColQwen2`) trade higher patch-vector memory for fine-grained visual matching.
3. **Future Work:** Built-in native adapters for `ColPali`/`ColGemma` and `voyage-multimodal-3.5`, automated cross-document link discovery, and a large-scale end-to-end generation faithfulness benchmark on ViDoRe v2.

---

## 7. Conclusion

Natively multimodal embeddings (`gemini-embedding-2`, `voyage-multimodal-3.5`) and vision-language late-interaction retrievers (`ColPali`, `ColQwen2`, `ColGemma`) make legacy OCR + recursive text splitting obsolete for paginated enterprise documents. Pairing **page-wise multimodal chunking** with the **Google Open Knowledge Format (OKF)** in `google-okf v0.2.0` yields a clean, model-agnostic, vector-DB-agnostic pipeline with higher retrieval accuracy, deterministic `#page=N` citations, and grounded RAG generation.

---

## References

1. Faysse, M., Sibille, H., Wu, T., Omrani, B., Viaud, G., Hudelot, C., & Colombo, P. (2025). *ColPali: Efficient Document Retrieval with Vision Language Models*. ICLR 2025. [arXiv:2407.01449](https://arxiv.org/abs/2407.01449)
2. Google DeepMind. (2026). *Gemini Embedding 2: Natively Multimodal Unified Embeddings for Text, Images, Documents, Audio, and Video*. [Google AI Docs](https://ai.google.dev/gemini-api/docs/embeddings)
3. Khattab, O., & Zaharia, M. (2020). *ColBERT: Efficient and Effective Passage Search via Contextualized Late Interaction over BERT*. SIGIR 2020. [arXiv:2004.12832](https://arxiv.org/abs/2004.12832)
4. Kusupati, A., Bhatt, G., Rege, A., Wallingford, M., Sinha, A., Ramanujan, V., Howard-Snyder, W., Chen, K., Kakade, S., Jain, P., & Farhadi, A. (2022). *Matryoshka Representation Learning*. NeurIPS 2022. [arXiv:2205.13147](https://arxiv.org/abs/2205.13147)
5. Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W., Rocktäschel, T., Riedel, S., & Kiela, D. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS 2020. [arXiv:2005.11401](https://arxiv.org/abs/2005.11401)
6. Liu, N. F., Lin, K., Hewitt, J., Paranjape, A., Bevilacqua, M., Petroni, F., & Liang, P. (2024). *Lost in the Middle: How Language Models Use Long Contexts*. TACL, 12, 157–173. [arXiv:2307.03172](https://arxiv.org/abs/2307.03172)
7. Macé, Q., Loison, A., & Faysse, M. (2025). *ViDoRe Benchmark V2: Raising the Bar for Visual Retrieval*. [arXiv:2505.17166](https://arxiv.org/abs/2505.17166)
8. Mishra, S. (2026). *google-okf: Open-Source Python Library for Google Open Knowledge Format (OKF) Bundles and Page-Wise Multimodal Retrieval* (v0.2.0). [GitHub](https://github.com/SachinMishra-ux/Open_Knowledge_Format)
9. NVIDIA Technical Blog. (2024). *Finding the Best Chunking Strategy for Accurate AI Responses*. [NVIDIA Developer Blog](https://developer.nvidia.com/blog/finding-the-best-chunking-strategy-for-accurate-ai-responses/)
10. Qu, R., Tu, R., & Bao, F. S. (2025). *Is Semantic Chunking Worth the Computational Cost?* Findings of NAACL 2025. [arXiv:2410.13070](https://arxiv.org/abs/2410.13070)
11. Smith, B., & Troynikov, A. (2024). *Evaluating Chunking Strategies for Retrieval*. Chroma Research Technical Report. [Chroma Research](https://research.trychroma.com/evaluating-chunking)
12. Voyage AI. (2024). *voyage-multimodal-3: Rich Multimodal Embeddings for Interleaved Text and Images*. [Voyage AI Blog](https://blog.voyageai.com/2024/11/12/voyage-multimodal-3/)
13. Voyage AI. (2026). *voyage-multimodal-3.5: Advancing Visual Document and Video Retrieval with Matryoshka Quantization*. [Voyage AI Blog](https://blog.voyageai.com/)
