import io
import logging
import shutil
import subprocess
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)

SUPPORTED_DOCUMENT_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".doc",
    ".pptx",
    ".ppt",
    ".md",
    ".txt",
}

# Optional / standard runtime imports
try:
    import pymupdf
except ImportError:
    pymupdf = None

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    import docx as python_docx
    from docx.oxml.ns import qn as docx_qn
except ImportError:
    python_docx = None
    docx_qn = None

try:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
except ImportError:
    Presentation = None
    MSO_SHAPE_TYPE = None

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None
    ImageDraw = None
    ImageFont = None


@dataclass
class DocumentPage:
    """Represents a single page-wise chunk of a document, optionally with its rendered PNG image."""

    page_number: int
    total_pages: int
    text: str
    image_bytes: Optional[bytes] = None
    mime_type: str = "image/png"


def _find_libreoffice() -> Optional[str]:
    """Return path to LibreOffice executable if available on the system."""
    for candidate in ("soffice", "libreoffice"):
        found = shutil.which(candidate)
        if found:
            return found
    mac_path = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    if mac_path.exists():
        return str(mac_path)
    return None


def _convert_office_to_pdf(file_path: Path, out_dir: Path) -> Optional[Path]:
    """Convert an Office document (.docx/.doc/.pptx/.ppt) to PDF via LibreOffice if installed."""
    soffice = _find_libreoffice()
    if not soffice:
        return None
    try:
        subprocess.run(
            [
                soffice,
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(out_dir),
                str(file_path),
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=120,
        )
        pdf_path = out_dir / f"{file_path.stem}.pdf"
        if pdf_path.exists():
            return pdf_path
    except Exception as exc:
        logger.warning(f"LibreOffice conversion failed for {file_path.name}: {exc}")
    return None


def _load_font(size: int, bold: bool = False):
    """Load a clean TrueType font when available, falling back to Pillow's default font."""
    if ImageFont is None:
        return None
    candidates = (
        [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "C:\\Windows\\Fonts\\arialbd.ttf",
        ]
        if bold
        else [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "C:\\Windows\\Fonts\\arial.ttf",
        ]
    )
    for font_path in candidates:
        if Path(font_path).exists():
            try:
                return ImageFont.truetype(font_path, size)
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def render_page_to_png(
    text: str,
    title: Optional[str] = None,
    page_number: Optional[int] = None,
    total_pages: Optional[int] = None,
    embedded_images: Optional[List[bytes]] = None,
    width: int = 1240,
    height: int = 1754,
    landscape: bool = False,
) -> bytes:
    """
    Render a document page or slide (text + optional embedded images) into a clean PNG image
    using Pillow so it can be embedded directly by Gemini Embedding 2 even without LibreOffice.
    """
    if Image is None or ImageDraw is None:
        raise ImportError(
            "Pillow is required to render document pages to images. Install it with: pip install pillow"
        )

    if landscape:
        width, height = max(width, height), min(width, height)

    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    margin_x = 72
    margin_y = 64
    max_text_width = width - 2 * margin_x

    title_font = _load_font(34, bold=True)
    heading_font = _load_font(26, bold=True)
    body_font = _load_font(20, bold=False)
    footer_font = _load_font(16, bold=False)

    y = margin_y

    if title:
        for line in textwrap.wrap(title, width=max(30, max_text_width // 18)):
            draw.text((margin_x, y), line, fill=(15, 23, 42), font=title_font)
            y += 44
        draw.line([(margin_x, y + 4), (width - margin_x, y + 4)], fill=(203, 213, 225), width=2)
        y += 24

    chars_per_line = max(45, max_text_width // 11)
    bottom_limit = height - 80

    for raw_line in text.splitlines():
        if y >= bottom_limit:
            break
        stripped = raw_line.strip()
        if not stripped:
            y += 14
            continue

        if stripped.startswith("#"):
            heading_text = stripped.lstrip("#").strip()
            for wrapped in textwrap.wrap(heading_text, width=max(35, chars_per_line - 10)):
                if y >= bottom_limit:
                    break
                draw.text((margin_x, y), wrapped, fill=(30, 41, 59), font=heading_font)
                y += 34
            y += 6
        else:
            for wrapped in textwrap.wrap(stripped, width=chars_per_line) or [""]:
                if y >= bottom_limit:
                    break
                draw.text((margin_x, y), wrapped, fill=(51, 65, 85), font=body_font)
                y += 27

    # Paste any embedded images extracted from the page/slide in remaining space
    if embedded_images and y < bottom_limit - 80:
        y += 16
        available_h = bottom_limit - y
        per_img_h = max(80, available_h // len(embedded_images) - 12)
        for raw_img_bytes in embedded_images:
            if y >= bottom_limit - 40:
                break
            try:
                sub_img = Image.open(io.BytesIO(raw_img_bytes)).convert("RGB")
                sub_img.thumbnail((max_text_width, per_img_h))
                img.paste(sub_img, (margin_x, y))
                y += sub_img.height + 16
            except Exception:
                continue

    if page_number is not None:
        footer = f"Page {page_number}" + (f" of {total_pages}" if total_pages else "")
        draw.text((margin_x, height - 48), footer, fill=(100, 116, 139), font=footer_font)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def extract_pdf_pages(
    path: Path,
    render_images: bool = False,
    dpi: int = 150,
) -> List[DocumentPage]:
    """Extract PDF content page-by-page using PyMuPDF (with pypdf fallback for text-only)."""
    if pymupdf is not None:
        pages: List[DocumentPage] = []
        with pymupdf.open(path) as doc:
            total = len(doc)
            for idx, page in enumerate(doc, start=1):
                text = (page.get_text("text") or "").strip()
                image_bytes = None
                if render_images:
                    pix = page.get_pixmap(dpi=dpi)
                    image_bytes = pix.tobytes("png")
                pages.append(
                    DocumentPage(
                        page_number=idx,
                        total_pages=total,
                        text=text,
                        image_bytes=image_bytes,
                    )
                )
        return pages

    if PdfReader is None:
        raise ImportError(
            "pymupdf (recommended) or pypdf is required to parse PDF files. "
            "Install with: pip install pymupdf"
        )

    reader = PdfReader(path)
    total = len(reader.pages)
    pages = []
    for idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        image_bytes = None
        if render_images:
            image_bytes = render_page_to_png(
                text=text,
                title=path.stem.replace("_", " ").replace("-", " ").title(),
                page_number=idx,
                total_pages=total,
            )
        pages.append(
            DocumentPage(
                page_number=idx,
                total_pages=total,
                text=text,
                image_bytes=image_bytes,
            )
        )
    return pages


def _format_table_markdown(rows: List[List[str]]) -> str:
    """Convert a 2D list of table cells into a clean Markdown table."""
    if not rows:
        return ""
    col_count = max(len(r) for r in rows)
    normalized = [
        [cell.replace("\n", " ").replace("|", "\\|").strip() for cell in r]
        + [""] * (col_count - len(r))
        for r in rows
    ]
    header = "| " + " | ".join(normalized[0]) + " |"
    sep = "| " + " | ".join(["---"] * col_count) + " |"
    body_lines = ["| " + " | ".join(r) + " |" for r in normalized[1:]]
    return "\n".join([header, sep] + body_lines)


def extract_pptx_pages(
    path: Path,
    render_images: bool = False,
    dpi: int = 150,
) -> List[DocumentPage]:
    """Extract PowerPoint (.pptx) content slide-by-slide and optionally render each slide to PNG."""
    if Presentation is None:
        raise ImportError(
            "python-pptx is required to parse PPTX files. Install with: pip install python-pptx"
        )

    prs = Presentation(path)
    slides_data: List[Tuple[str, str, List[bytes]]] = []

    for idx, slide in enumerate(prs.slides, start=1):
        slide_title = ""
        text_parts: List[str] = []
        embedded_images: List[bytes] = []

        for shape in slide.shapes:
            if shape.has_text_frame:
                paragraphs = [p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip()]
                if paragraphs:
                    if not slide_title and slide.shapes.title == shape:
                        slide_title = paragraphs[0]
                        text_parts.append(f"## {slide_title}")
                        if len(paragraphs) > 1:
                            text_parts.extend(paragraphs[1:])
                    else:
                        text_parts.extend(paragraphs)
            elif shape.has_table:
                rows = [
                    [cell.text.strip() for cell in row.cells]
                    for row in shape.table.rows
                ]
                md_table = _format_table_markdown(rows)
                if md_table:
                    text_parts.append(md_table)
            elif MSO_SHAPE_TYPE is not None and shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                try:
                    embedded_images.append(shape.image.blob)
                except Exception:
                    pass

        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                text_parts.append(f"\n> **Speaker Notes:** {notes}")

        slide_text = "\n\n".join(text_parts).strip()
        slides_data.append((slide_title or f"Slide {idx}", slide_text, embedded_images))

    # If LibreOffice + PyMuPDF are available, render pixel-accurate slide images via PDF
    rendered_pdf_images: List[Optional[bytes]] = [None] * len(slides_data)
    if render_images and pymupdf is not None:
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = _convert_office_to_pdf(path, Path(tmpdir))
            if pdf_path is not None:
                pdf_pages = extract_pdf_pages(pdf_path, render_images=True, dpi=dpi)
                for i in range(min(len(pdf_pages), len(rendered_pdf_images))):
                    rendered_pdf_images[i] = pdf_pages[i].image_bytes

    total = len(slides_data)
    pages: List[DocumentPage] = []
    for idx, (slide_title, slide_text, embedded_images) in enumerate(slides_data, start=1):
        img_bytes = rendered_pdf_images[idx - 1]
        if render_images and img_bytes is None:
            img_bytes = render_page_to_png(
                text=slide_text,
                title=slide_title,
                page_number=idx,
                total_pages=total,
                embedded_images=embedded_images,
                width=1280,
                height=720,
                landscape=True,
            )
        pages.append(
            DocumentPage(
                page_number=idx,
                total_pages=total,
                text=slide_text,
                image_bytes=img_bytes,
            )
        )
    return pages


def _docx_paragraph_has_page_break(paragraph) -> bool:
    """Detect explicit or rendered page breaks inside a python-docx paragraph."""
    if docx_qn is None:
        return False
    p_elem = paragraph._p
    # Check paragraph-level pageBreakBefore
    pPr = p_elem.find(docx_qn("w:pPr"))
    if pPr is not None:
        pbb = pPr.find(docx_qn("w:pageBreakBefore"))
        if pbb is not None:
            val = pbb.get(docx_qn("w:val"))
            if val is None or val.lower() not in ("0", "false"):
                return True
    # Check run-level w:br type="page" or w:lastRenderedPageBreak
    for br in p_elem.iter(docx_qn("w:br")):
        if br.get(docx_qn("w:type")) == "page":
            return True
    for _ in p_elem.iter(docx_qn("w:lastRenderedPageBreak")):
        return True
    return False


def _docx_paragraph_images(paragraph, doc) -> List[bytes]:
    """Extract any embedded image blobs referenced inside a python-docx paragraph."""
    images: List[bytes] = []
    if docx_qn is None:
        return images
    for blip in paragraph._p.iter(docx_qn("a:blip")):
        r_id = blip.get(docx_qn("r:embed"))
        if r_id and r_id in doc.part.related_parts:
            try:
                images.append(doc.part.related_parts[r_id].blob)
            except Exception:
                continue
    return images


def extract_docx_pages(
    path: Path,
    render_images: bool = False,
    dpi: int = 150,
    max_lines_per_page: int = 45,
) -> List[DocumentPage]:
    """
    Extract Word (.docx) content page-by-page.
    Uses LibreOffice -> PDF -> PyMuPDF when LibreOffice is installed for exact Word pagination;
    otherwise parses python-docx elements with explicit page-break detection and renders PNGs via Pillow.
    """
    if render_images and pymupdf is not None:
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = _convert_office_to_pdf(path, Path(tmpdir))
            if pdf_path is not None:
                return extract_pdf_pages(pdf_path, render_images=True, dpi=dpi)

    if python_docx is None:
        raise ImportError(
            "python-docx is required to parse DOCX files. Install with: pip install python-docx"
        )

    doc = python_docx.Document(path)
    pages_blocks: List[Tuple[List[str], List[bytes]]] = [([], [])]
    current_line_count = 0

    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in doc.element.body.iterchildren():
        tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        if tag == "p":
            para = Paragraph(child, doc)
            has_break = _docx_paragraph_has_page_break(para)
            if has_break and (pages_blocks[-1][0] or pages_blocks[-1][1]):
                pages_blocks.append(([], []))
                current_line_count = 0

            text = para.text.strip()
            para_images = _docx_paragraph_images(para, doc)

            if text:
                style_name = (para.style.name or "").lower() if para.style else ""
                if style_name.startswith("heading"):
                    level = "".join(ch for ch in style_name if ch.isdigit()) or "2"
                    hashes = "#" * min(int(level), 6)
                    formatted = f"{hashes} {text}"
                else:
                    formatted = text

                est_lines = max(1, len(formatted) // 85 + 1)
                if current_line_count + est_lines > max_lines_per_page and pages_blocks[-1][0]:
                    pages_blocks.append(([], []))
                    current_line_count = 0

                pages_blocks[-1][0].append(formatted)
                current_line_count += est_lines + 1

            if para_images:
                pages_blocks[-1][1].extend(para_images)

        elif tag == "tbl":
            table = Table(child, doc)
            rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
            md_table = _format_table_markdown(rows)
            if md_table:
                est_lines = len(rows) + 2
                if current_line_count + est_lines > max_lines_per_page and pages_blocks[-1][0]:
                    pages_blocks.append(([], []))
                    current_line_count = 0
                pages_blocks[-1][0].append(md_table)
                current_line_count += est_lines

    # Drop trailing empty page if an explicit page break appeared at the very end
    if len(pages_blocks) > 1 and not pages_blocks[-1][0] and not pages_blocks[-1][1]:
        pages_blocks.pop()

    total = len(pages_blocks)
    title_str = path.stem.replace("_", " ").replace("-", " ").title()
    pages: List[DocumentPage] = []
    for idx, (blocks, imgs) in enumerate(pages_blocks, start=1):
        page_text = "\n\n".join(blocks).strip()
        img_bytes = None
        if render_images:
            img_bytes = render_page_to_png(
                text=page_text,
                title=title_str if idx == 1 else None,
                page_number=idx,
                total_pages=total,
                embedded_images=imgs,
            )
        pages.append(
            DocumentPage(
                page_number=idx,
                total_pages=total,
                text=page_text,
                image_bytes=img_bytes,
            )
        )
    return pages


def extract_legacy_office_pages(
    path: Path,
    render_images: bool = False,
    dpi: int = 150,
) -> List[DocumentPage]:
    """
    Extract legacy binary Office files (.doc, .ppt).
    Uses LibreOffice -> PDF -> PyMuPDF if available; on macOS falls back to `textutil` for .doc.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_dir_path = Path(tmpdir)
        pdf_path = _convert_office_to_pdf(path, tmp_dir_path)
        if pdf_path is not None:
            return extract_pdf_pages(pdf_path, render_images=render_images, dpi=dpi)

        # macOS native textutil fallback for .doc -> .docx
        if path.suffix.lower() == ".doc" and shutil.which("textutil"):
            converted_docx = tmp_dir_path / f"{path.stem}.docx"
            try:
                subprocess.run(
                    ["textutil", "-convert", "docx", str(path), "-output", str(converted_docx)],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=60,
                )
                if converted_docx.exists():
                    return extract_docx_pages(converted_docx, render_images=render_images, dpi=dpi)
            except Exception as exc:
                logger.warning(f"textutil conversion failed for {path.name}: {exc}")

    raise RuntimeError(
        f"Cannot parse legacy '{path.suffix}' file '{path.name}' without LibreOffice installed. "
        "Install LibreOffice (`soffice`) or convert the file to .docx / .pptx / .pdf."
    )


def extract_text_or_md_pages(
    path: Path,
    render_images: bool = False,
) -> List[DocumentPage]:
    """
    Extract .txt or .md files page-wise.
    Splits on explicit form-feed (`\\f`) or `<!-- pagebreak -->` markers if present;
    otherwise keeps the document as a single page.
    """
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    content_stripped = content.strip()
    if path.suffix.lower() == ".md" and content_stripped.startswith("---"):
        try:
            parts = content_stripped.split("---", 2)
            if len(parts) >= 3:
                content = parts[2].lstrip()
        except Exception:
            pass

    if "\f" in content:
        raw_pages = [p.strip() for p in content.split("\f") if p.strip()]
    elif "<!-- pagebreak -->" in content:
        raw_pages = [p.strip() for p in content.split("<!-- pagebreak -->") if p.strip()]
    else:
        raw_pages = [content]

    if not raw_pages:
        raw_pages = [""]

    total = len(raw_pages)
    title_str = path.stem.replace("_", " ").replace("-", " ").title()
    pages: List[DocumentPage] = []
    for idx, page_text in enumerate(raw_pages, start=1):
        img_bytes = None
        if render_images:
            img_bytes = render_page_to_png(
                text=page_text,
                title=title_str if idx == 1 else None,
                page_number=idx,
                total_pages=total,
            )
        pages.append(
            DocumentPage(
                page_number=idx,
                total_pages=total,
                text=page_text,
                image_bytes=img_bytes,
            )
        )
    return pages


def extract_document_pages(
    path: Path,
    render_images: bool = False,
    dpi: int = 150,
) -> List[DocumentPage]:
    """
    Dispatch page-wise document extraction (and optional page-to-PNG rendering)
    for any supported document format: PDF, DOCX, DOC, PPTX, PPT, MD, TXT.
    """
    ext = path.suffix.lower()
    if ext == ".pdf":
        return extract_pdf_pages(path, render_images=render_images, dpi=dpi)
    elif ext == ".pptx":
        return extract_pptx_pages(path, render_images=render_images, dpi=dpi)
    elif ext == ".docx":
        return extract_docx_pages(path, render_images=render_images, dpi=dpi)
    elif ext in {".doc", ".ppt"}:
        return extract_legacy_office_pages(path, render_images=render_images, dpi=dpi)
    elif ext in {".md", ".txt"}:
        return extract_text_or_md_pages(path, render_images=render_images)
    else:
        raise ValueError(f"Unsupported document extension: {ext}")
