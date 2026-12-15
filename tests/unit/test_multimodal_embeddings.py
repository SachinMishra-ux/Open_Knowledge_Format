import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import docx
import pymupdf
from pptx import Presentation

from google_okf import (
    Concept,
    DEFAULT_EMBEDDING_MODEL,
    DocumentProducer,
    GeminiEmbedder,
    configure,
    read_bundle,
    read_embeddings,
    reset_config,
    validate_bundle_links,
    write_bundle,
)


def _create_sample_pdf(path: Path, pages: list[str]) -> None:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=14)
    doc.save(str(path))
    doc.close()


def _create_sample_docx(path: Path) -> None:
    doc = docx.Document()
    doc.add_heading("Quarterly Overview", level=1)
    doc.add_paragraph("Page 1 revenue grew 24% year-over-year.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "ARR"
    table.cell(1, 1).text = "$12.5M"
    doc.add_page_break()
    doc.add_heading("Forward Outlook", level=1)
    doc.add_paragraph("Page 2 projects continued expansion in EMEA.")
    doc.save(str(path))


def _create_sample_pptx(path: Path) -> None:
    prs = Presentation()
    slide1 = prs.slides.add_slide(prs.slide_layouts[1])
    slide1.shapes.title.text = "Architecture Overview"
    slide1.placeholders[1].text = "Page-wise multimodal ingestion into OKF bundles."

    slide2 = prs.slides.add_slide(prs.slide_layouts[1])
    slide2.shapes.title.text = "Gemini Embedding 2"
    slide2.placeholders[1].text = "Each slide is rendered to PNG and embedded in 3072 dims."
    prs.save(str(path))


class TestMultimodalPageWiseOKF(unittest.TestCase):
    def tearDown(self):
        reset_config()

    def test_pdf_page_wise_chunking_and_links(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            src = Path(tmpdir) / "src"
            out = Path(tmpdir) / "bundle"
            src.mkdir()
            _create_sample_pdf(
                src / "report.pdf",
                ["Page 1: Executive Summary", "Page 2: Financial Tables"],
            )

            producer = DocumentProducer(source_dir=src, output_prefix="documents")
            concepts = producer.produce()

            self.assertIn("documents/report", concepts)
            self.assertIn("documents/report/page_1", concepts)
            self.assertIn("documents/report/page_2", concepts)

            p1 = concepts["documents/report/page_1"]
            p2 = concepts["documents/report/page_2"]
            self.assertEqual(p1.type, "Document Page")
            self.assertEqual(p1.model_extra["page_number"], 1)
            self.assertEqual(p1.model_extra["total_pages"], 2)
            self.assertIn("Executive Summary", p1.body)
            self.assertIn("Financial Tables", p2.body)

            write_bundle(out, concepts)
            broken = validate_bundle_links(out)
            self.assertEqual(broken, [])

    def test_docx_page_wise_chunking(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            src = Path(tmpdir) / "src"
            src.mkdir()
            _create_sample_docx(src / "q4_brief.docx")

            producer = DocumentProducer(source_dir=src, output_prefix="documents")
            concepts = producer.produce()

            self.assertIn("documents/q4_brief", concepts)
            self.assertIn("documents/q4_brief/page_1", concepts)
            self.assertIn("documents/q4_brief/page_2", concepts)
            self.assertIn("| Metric | Value |", concepts["documents/q4_brief/page_1"].body)
            self.assertIn("EMEA", concepts["documents/q4_brief/page_2"].body)

    def test_pptx_slide_wise_chunking(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            src = Path(tmpdir) / "src"
            src.mkdir()
            _create_sample_pptx(src / "deck.pptx")

            producer = DocumentProducer(source_dir=src, output_prefix="documents")
            concepts = producer.produce()

            self.assertIn("documents/deck", concepts)
            self.assertIn("documents/deck/page_1", concepts)
            self.assertIn("documents/deck/page_2", concepts)
            self.assertIn("Architecture Overview", concepts["documents/deck/page_1"].body)
            self.assertIn("Gemini Embedding 2", concepts["documents/deck/page_2"].body)

    def test_multimodal_embedding_roundtrip_and_image_saving(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            src = Path(tmpdir) / "src"
            out = Path(tmpdir) / "bundle"
            src.mkdir()
            _create_sample_pdf(src / "two_pager.pdf", ["Alpha Page", "Beta Page"])

            mock_embedder = MagicMock(spec=GeminiEmbedder)
            mock_embedder.model = DEFAULT_EMBEDDING_MODEL
            mock_embedder.embed_page.return_value = [0.1, 0.2, 0.3, 0.4]

            producer = DocumentProducer(
                source_dir=src,
                output_prefix="documents",
                embedder=mock_embedder,
                save_page_images=True,
            )
            concepts = producer.produce()

            # Verify each page was converted to PNG bytes and passed to GeminiEmbedder
            self.assertEqual(mock_embedder.embed_page.call_count, 2)
            for call in mock_embedder.embed_page.call_args_list:
                img_bytes = call.kwargs["image_bytes"]
                self.assertIsNotNone(img_bytes)
                self.assertTrue(img_bytes.startswith(b"\x89PNG"))

            # Write bundle and verify embeddings.jsonl + PNGs + frontmatter cleanliness
            write_bundle(out, concepts)

            self.assertTrue((out / "embeddings.jsonl").exists())
            self.assertTrue((out / "documents" / "two_pager" / "assets" / "page_1.png").exists())
            self.assertTrue((out / "documents" / "two_pager" / "assets" / "page_2.png").exists())

            # Ensure raw float vector is NOT dumped into Markdown frontmatter
            md_text = (out / "documents" / "two_pager" / "page_1.md").read_text(encoding="utf-8")
            self.assertIn("embedding_model: gemini-embedding-2", md_text)
            self.assertIn("embedding_dimensions: 4", md_text)
            self.assertNotIn("0.1", md_text.split("---", 2)[1])

            # Round-trip read_bundle and read_embeddings
            loaded = read_bundle(out)
            self.assertEqual(loaded["documents/two_pager/page_1"].embedding, [0.1, 0.2, 0.3, 0.4])
            self.assertEqual(loaded["documents/two_pager/page_2"].embedding, [0.1, 0.2, 0.3, 0.4])

            emb_records = read_embeddings(out)
            self.assertEqual(len(emb_records), 2)
            self.assertEqual(emb_records["documents/two_pager/page_1"]["embedding_dimensions"], 4)

            # Validate links pass lint
            self.assertEqual(validate_bundle_links(out), [])

    @patch("google_okf.embeddings.gemini.genai")
    def test_configure_and_api_key_resolution(self, mock_genai):
        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.embeddings = [MagicMock(values=[0.5, 0.6])]
        mock_client.models.embed_content.return_value = mock_resp
        mock_genai.Client.return_value = mock_client

        configure(gemini_api_key="test-gemini-key", output_dimensionality=768)
        embedder = GeminiEmbedder()
        self.assertEqual(embedder.api_key, "test-gemini-key")
        self.assertEqual(embedder.model, "gemini-embedding-2")
        self.assertEqual(embedder.output_dimensionality, 768)

        vec = embedder.embed_image(b"\x89PNGfake")
        self.assertEqual(vec, [0.5, 0.6])
        mock_genai.Client.assert_called_once_with(api_key="test-gemini-key")

    @patch("google_okf.embeddings.gemini.genai")
    def test_google_api_key_env_fallback(self, mock_genai):
        mock_genai.Client.return_value = MagicMock()
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "env-google-key"}, clear=False):
            os.environ.pop("GEMINI_API_KEY", None)
            embedder = GeminiEmbedder()
            self.assertEqual(embedder.api_key, "env-google-key")


if __name__ == "__main__":
    unittest.main()
