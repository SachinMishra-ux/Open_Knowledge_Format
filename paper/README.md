# Research Paper: Page-Wise Multimodal Chunking with Google OKF

[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25228365-blue.svg)](https://doi.org/10.5281/zenodo.25228365)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0006--0792--9084-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0009-0006-0792-9084)

This directory contains the manuscript, BibTeX bibliography, Overleaf bundle, and publication-grade SVG/PDF diagrams for:

> **Page-Wise Multimodal Chunking with the Open Knowledge Format: Eliminating Structural Fragmentation for Grounded Retrieval-Augmented Generation**  
> *Sachin Mishra (December 2026)* — **Zenodo DOI:** [https://doi.org/10.5281/zenodo.25228365](https://doi.org/10.5281/zenodo.25228365)

## Contents

- `paper.tex` — Complete LaTeX preprint manuscript (NeurIPS/arXiv/Zenodo single-column format).
- `references.bib` — Verified BibTeX bibliography (13 peer-reviewed & official technical references).
- `paper.md` — Full GitHub-readable Markdown preprint with inline SVG figures.
- `figures/` — 6 vector SVG diagrams (+ Overleaf-ready vector `.pdf` exports):
  - `fig1_chunking_paradigms.svg` — Recursive Character Splitting vs. Semantic Chunking vs. Page-Wise Multimodal OKF.
  - `fig2_okf_pipeline_architecture.svg` — Four-stage model-agnostic `google-okf v0.2.0` architecture.
  - `fig3_benchmark_comparison.svg` — Published empirical benchmarks (ViDoRe v1/v2, NVIDIA 2024, Gemini Embedding 2, Voyage Multimodal 3.5, NAACL 2025).
  - `fig4_grounding_mechanism.svg` — Four grounding pillars for hallucination reduction.
  - `fig5_mig29_empirical_benchmark.svg` — Live empirical benchmark on the scanned MiG-29 Flight Manual (`MIG29-Flight-Manual-Pt-1.pdf`).
  - `fig6_multimodal_model_tradeoffs.svg` — Multimodal backend storage & architecture trade-offs (`gemini-embedding-2` vs. `ColPali/ColQwen2/ColGemma` vs. `voyage-multimodal-3.5`).
- `okf_multimodal_paper.zip` — Single-click Overleaf upload archive (`paper.tex`, `references.bib`, and all 6 vector PDFs).

---

## How to Compile to PDF (For Zenodo / arXiv)

### Option 1: Overleaf (Recommended — Zero Local Setup)
1. Convert the 4 `.svg` files in `figures/` to `.pdf` or `.png` (e.g., via Inkscape, `rsvg-convert`, or any SVG-to-PDF tool — `paper.tex` automatically picks up `figures/fig*.pdf` or `figures/fig*.png`).
2. Create a new blank project on [Overleaf](https://www.overleaf.com/).
3. Upload `paper.tex`, `references.bib`, and the `figures/` folder.
4. Click **Recompile** and download the compiled PDF (`paper.pdf`).

### Option 2: Local LaTeX Compilation
If you have MacTeX / TeX Live and `rsvg-convert` (from `librsvg`) installed:
```bash
# 1. Convert SVG figures to vector PDFs for crisp LaTeX embedding
for f in figures/*.svg; do
  rsvg-convert -f pdf -o "${f%.svg}.pdf" "$f"
done

# 2. Compile manuscript + bibliography
pdflatex paper.tex
bibtex paper
pdflatex paper.tex
pdflatex paper.tex
```

---

## Publishing as a Preprint on Zenodo

1. Log in to [Zenodo](https://zenodo.org/) and click **New upload**.
2. Upload the compiled `paper.pdf` (and optionally a `.zip` of `paper/` for full reproducibility).
3. Recommended Zenodo Metadata:
   - **Resource type:** `Publication` → `Preprint`
   - **Title:** `Page-Wise Multimodal Chunking with the Open Knowledge Format: Eliminating Structural Fragmentation for Grounded Retrieval-Augmented Generation`
   - **Creators:** `Mishra, Sachin`
   - **Keywords:** `Retrieval-Augmented Generation`, `RAG`, `Multimodal Embeddings`, `Page-Wise Chunking`, `Open Knowledge Format`, `Gemini Embedding 2`, `ColPali`, `Voyage Multimodal`, `Document Retrieval`
   - **License:** `Creative Commons Attribution 4.0 International (CC BY 4.0)`
   - **Related identifiers:** Link your GitHub repository (`https://github.com/SachinMishra-ux/Open_Knowledge_Format`) as `isSupplementedBy`.
4. Click **Publish** to mint your permanent **DOI** and add the Zenodo DOI badge to the repository `README.md`.

---

## Submitting to arXiv

1. Compile once locally or on Overleaf to generate `paper.bbl` (arXiv does not run BibTeX).
2. Package `paper.tex`, `paper.bbl`, and `figures/*.pdf` into a `.zip` archive.
3. Upload to [arXiv](https://arxiv.org/) under primary category `cs.IR` (Information Retrieval) with cross-lists `cs.CL` (Computation and Language) and `cs.SE` (Software Engineering).
