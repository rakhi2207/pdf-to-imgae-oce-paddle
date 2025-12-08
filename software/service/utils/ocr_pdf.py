# utils/ocr_pdf.py
from pathlib import Path
from PIL import Image
import fitz
import logging
from workers.s3_ocr_background_worker import S3Client  # pymupdf

class OcrPdf:

    def __init__(self):
        self.s3_client = S3Client()
        self.logger = logging.getLogger(__name__)

        
    def split_pdf_to_images(self, pdf_path: str, out_dir: str, dpi: int = 150):
        """
        Splits PDF into per-page PNG images stored in out_dir.
        Returns ordered list of saved image paths.
        """
        data = self.s3_client.download_file(pdf_path)
    
        if data is None:
            self.logger.error(f"Could not download {pdf_path} from S3")
            return None
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        doc = fitz.open(stream=data, filetype="pdf")
        saved = []
        for i, page in enumerate(doc, start=1):
            mat = fitz.Matrix(dpi / 72, dpi / 72)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            out_path = out_dir / f"page_{i:04d}.png"
            pix.save(str(out_path))
            saved.append(str(out_path))
            saved.append(f"{out_dir}/page_{i:04d}.png")
            pix=None  # free pixmap memory
            page = None  # free page memory
        doc.close()
        return saved

    def load_image(self, path: str):
        return Image.open(path).convert("RGB")
