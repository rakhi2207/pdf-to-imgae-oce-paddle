# utils/ocr_pdf.py
from pathlib import Path
from PIL import Image
import fitz  # pymupdf

def split_pdf_to_images(pdf_path: str, out_dir: str, dpi: int = 150):
    """
    Splits PDF into per-page PNG images stored in out_dir.
    Returns ordered list of saved image paths.
    """
    pdf_path = Path(pdf_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(str(pdf_path))
    saved = []
    for i, page in enumerate(doc, start=1):
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        out_path = out_dir / f"page_{i:04d}.png"
        pix.save(str(out_path))
        saved.append(str(out_path))
    doc.close()
    return saved

def load_image(path: str):
    return Image.open(path).convert("RGB")
