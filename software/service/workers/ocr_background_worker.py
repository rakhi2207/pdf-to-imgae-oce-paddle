# # workers/ocr_background_worker.py
# import sys
# import os

# # add your local PaddleOCR repo path (adjust)
# sys.path.append(
#     r"C:\Users\U6076861\OneDrive - Clarivate Analytics\Documents\proof\pr-bts-ocr-tool-python\software\PaddleOCR"
# )

# sys.path.append(os.path.dirname(os.path.dirname(__file__)))
# import time
# import json
# import traceback
# from pathlib import Path

# # DB + utils
# from utils.ocr_db import SessionLocal, Job, JobStatus, init_db
# from utils.ocr_pdf import split_pdf_to_images, load_image

# # numpy & paddle
# import numpy as np
# import paddle
# from paddleocr import PaddleOCR

# # Import your real UnifiedOCRService (you pasted its file earlier)
# from ocr_engine.unified_service import UnifiedOCRService

# # Base paths (Phase1 uses /data/ocr)
# BASE_DIR = Path("/data/ocr")
# OUTPUT_ROOT = BASE_DIR / "outputs"
# OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

# # Model paths: resolve relative to project (assumes repo root two levels up)
# PROJECT_ROOT = Path(__file__).resolve().parents[2]
# print("Project root resolved to:", PROJECT_ROOT)
# MODEL_ROOT = PROJECT_ROOT / "software" / "models" / "official_models" / "gpu"
# DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")
# REC_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_rec")

# # GPU init function
# def init_paddle_ocr() -> UnifiedOCRService:
#     """
#     Initialize Paddle device, PaddleOCR pipeline and return an instance of
#     UnifiedOCRService(ocr_pipeline).
#     """
#     # ensure Paddle uses GPU (safe for GPU hosts)
#     try:
#         paddle.device.set_device("gpu")
#     except Exception:
#         # fallback to cpu if gpu not available; helpful for local dev
#         paddle.device.set_device("cpu")

#     ocr_pipeline = PaddleOCR(
#         text_detection_model_dir=DET_MODEL_DIR,
#         text_recognition_model_dir=REC_MODEL_DIR,
#         textline_orientation_model_dir=None,
#         use_doc_orientation_classify=False,
#         use_textline_orientation=False,
#         use_doc_unwarping=False,
#         lang="en",
#         text_det_limit_side_len=1200,
#     )

#     return UnifiedOCRService(ocr_pipeline)


# # Create/hold the unified_service per worker process (model load once)
# print("Initializing PaddleOCR pipeline for worker (this may take a while)...")
# unified_service = init_paddle_ocr()
# print("PaddleOCR pipeline initialized in worker.")


# def process_job(job, n_columns: int = 2):
#     job_dir = Path(job.input_path).parent
#     images_dir = job_dir / "pages"
#     images_dir.mkdir(parents=True, exist_ok=True)

#     # split or handle single image
#     if str(job.input_path).lower().endswith(".pdf"):
#         pages = split_pdf_to_images(job.input_path, str(images_dir))
#     else:
#         # single image file path (already on disk); copy not required
#         pages = [job.input_path]

#     page_results = []
#     for p in pages:
#         try:
#             # load_image returns a PIL.Image in utils.ocr_pdf
#             pil = load_image(p)
#             # If your UnifiedOCRService expects resizing similar to your app,
#             # you can resize here. For now we keep original size and let service handle it.
#             np_img = np.array(pil)

#             # call the real process_image (it expects numpy array)
#             res = unified_service.process_image(np_img, n_columns)

#             # Save per-page JSON beside the page image
#             page_json_path = Path(p).with_suffix(".json")
#             with open(page_json_path, "w", encoding="utf-8") as f:
#                 json.dump(res, f, ensure_ascii=False, indent=2)

#             page_results.append(res)
#             print(f"Processed page: {p}")
#         except Exception as e:
#             print("Error processing page", p, e)
#             traceback.print_exc()

#     # Merge results into a single JSON
#     output_dir = OUTPUT_ROOT / job.job_id
#     output_dir.mkdir(parents=True, exist_ok=True)
#     final_path = output_dir / "result.json"
#     with open(final_path, "w", encoding="utf-8") as f:
#         json.dump({"job_id": job.job_id, "pages": page_results}, f, ensure_ascii=False, indent=2)

#     return str(final_path)


# def worker_loop(poll_interval: int = 3):
#     print("OCR background worker started — polling every", poll_interval, "seconds")
#     init_db()
#     while True:
#         db = SessionLocal()
#         # pick pending jobs
#         pending = db.query(Job).filter(Job.status == JobStatus.PENDING).all()
#         if not pending:
#             db.close()
#             time.sleep(poll_interval)
#             continue
#         for job in pending:
#             try:
#                 print("Picking job", job.job_id)
#                 job.status = JobStatus.RUNNING
#                 db.add(job)
#                 db.commit()

#                 output_path = process_job(job)

#                 job.status = JobStatus.DONE
#                 job.output_path = output_path
#                 db.add(job)
#                 db.commit()
#                 print("Job done", job.job_id, "->", output_path)
#             except Exception as e:
#                 print("Job failed", job.job_id, e)
#                 traceback.print_exc()
#                 job.status = JobStatus.FAILED
#                 db.add(job)
#                 db.commit()
#         db.close()
#         time.sleep(poll_interval)


# if __name__ == "__main__":
#     worker_loop()



# workers/ocr_background_worker.py
# import sys
# import os
# import time
# import json
# import traceback
# from pathlib import Path

# # add your local PaddleOCR repo path (adjust) if you need local PaddleOCR folder in PYTHONPATH
# sys.path.append(r"C:\Users\U6076861\OneDrive - Clarivate Analytics\Documents\proof\pr-bts-ocr-tool-python\software\PaddleOCR")

# # allow imports from repo root
# sys.path.append(os.path.dirname(os.path.dirname(__file__)))

# # DB + utils
# from utils.ocr_db import SessionLocal, Job, JobStatus, init_db
# from utils.ocr_pdf import split_pdf_to_images, load_image

# # numpy & paddle
# import numpy as np
# import paddle

# # Import your UnifiedOCRService factory and helper annotation function
# from ocr_engine.unified_service import create_unified_service, annotate_image_bytes

# # Base paths (Phase1 uses repo-local data/ocr)
# # Use environment override if provided, else default to ./data/ocr relative to repo root
# BASE_DIR = Path(os.getenv("OCR_BASE_DIR", Path(__file__).resolve().parents[2] / "data" / "ocr"))
# INPUT_ROOT = BASE_DIR / "inputs"
# OUTPUT_ROOT = BASE_DIR / "outputs"
# INPUT_ROOT.mkdir(parents=True, exist_ok=True)
# OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

# # Model paths: resolve relative to project (assumes repo root two levels up)
# PROJECT_ROOT = Path(__file__).resolve().parents[2]
# print("Project root resolved to:", PROJECT_ROOT)

# # Model dirs may be configured in create_unified_service; keep defaults there.
# DET_MODEL_DIR = os.getenv("DET_MODEL_DIR", None)
# REC_MODEL_DIR = os.getenv("REC_MODEL_DIR", None)

# # Worker config
# POLL_INTERVAL = int(os.getenv("OCR_WORKER_POLL_INTERVAL", "3"))
# FORCE_N_COLUMNS = int(os.getenv("OCR_FORCE_N_COLUMNS", "2"))

# # Initialize the unified OCR service once per worker process (model load once)
# def init_worker_service():
#     """
#     Initialize Paddle device and create UnifiedOCRService via factory.
#     This mirrors create_unified_service() behavior and centralizes model init.
#     """
#     # Control GPU usage through environment or factory default
#     use_gpu = os.getenv("OCR_USE_GPU", "1") not in ("0", "false", "False")
#     # If DET/REC model dirs are provided via env, pass them to factory; otherwise use default
#     det_dir = DET_MODEL_DIR if DET_MODEL_DIR else None
#     rec_dir = REC_MODEL_DIR if REC_MODEL_DIR else None

#     svc = create_unified_service(
#         det_model_dir=det_dir if det_dir else None,
#         rec_model_dir=rec_dir if rec_dir else None,
#         use_gpu=use_gpu,
#     )
#     return svc


# print("Initializing PaddleOCR pipeline for worker (this may take a while)...")
# unified_service = init_worker_service()
# print("PaddleOCR pipeline initialized in worker.")


# def process_job(job, n_columns: int = FORCE_N_COLUMNS):
#     """
#     Process a single job record (Job object from DB).
#     - Splits PDF or uses single image
#     - Calls unified_service.process_image on each page (numpy array)
#     - Saves per-page JSON and optional annotated PNG if job.annotate is truthy
#     - Writes final merged result.json under OUTPUT_ROOT/<job_id>/result.json
#     Returns: path to final result.json (string)
#     """
#     job_dir = Path(job.input_path).parent if job.input_path else INPUT_ROOT / job.job_id
#     images_dir = job_dir / "pages"
#     images_dir.mkdir(parents=True, exist_ok=True)

#     # Split PDF (if pdf) or handle single image path
#     if str(job.input_path).lower().endswith(".pdf"):
#         pages = split_pdf_to_images(job.input_path, str(images_dir))
#     else:
#         # single image file path (already on disk); keep as list
#         pages = [job.input_path]

#     page_results = []
#     # Prepare job output directory
#     output_dir = OUTPUT_ROOT / job.job_id
#     annotated_dir = output_dir / "annotated_pages"
#     output_dir.mkdir(parents=True, exist_ok=True)
#     annotated_dir.mkdir(parents=True, exist_ok=True)

#     for p in pages:
#         try:
#             # load_image returns a PIL.Image (utils.ocr_pdf)
#             pil = load_image(p)
#             # create numpy array from PIL (HxWxC, RGB)
#             np_img = np.array(pil)

#             # Call the core process_image exactly as before (no logic change)
#             res = unified_service.process_image(np_img, n_columns)

#             # Save per-page JSON beside the page image (same directory)
#             page_json_path = Path(p).with_suffix(".json")
#             with open(page_json_path, "w", encoding="utf-8") as f:
#                 json.dump(res, f, ensure_ascii=False, indent=2)

#             # Optionally produce annotated image (if job.annotate truthy)
#             # We draw annotations on the same PIL image we passed (so coords are consistent with process_image input)
#             try:
#                 annotate_flag = getattr(job, "annotate", False)
#             except Exception:
#                 annotate_flag = False

#             if annotate_flag and res.get("ordered_sequence"):
#                 try:
#                     annotated_bytes = annotate_image_bytes(pil, res["ordered_sequence"])
#                     # Save annotated bytes to annotated_dir, keep original page basename
#                     page_name = Path(p).stem
#                     annotated_path = annotated_dir / f"{page_name}_annotated.png"
#                     with open(annotated_path, "wb") as out_img:
#                         out_img.write(annotated_bytes)
#                     # attach annotated path to result
#                     res["annotated_path"] = str(annotated_path)
#                 except Exception:
#                     # Annotation failure shouldn't break whole job; record error
#                     res["annotation_error"] = traceback.format_exc()

#             page_results.append(res)
#             print(f"Processed page: {p}")
#         except Exception as e:
#             print("Error processing page", p, e)
#             traceback.print_exc()
#             # Append an error entry for this page so final result shows failure for that page
#             page_results.append({"page": str(p), "error": str(e)})

#     # Merge results into a single JSON
#     final_path = output_dir / "result.json"
#     merged = {
#         "job_id": job.job_id,
#         "pages": page_results,
#         "meta": {
#             "processed_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
#             "worker_pid": os.getpid(),
#         },
#     }
#     with open(final_path, "w", encoding="utf-8") as f:
#         json.dump(merged, f, ensure_ascii=False, indent=2)

#     return str(final_path)


# def worker_loop(poll_interval: int = POLL_INTERVAL):
#     """
#     Main worker loop: polls DB for pending jobs and processes them sequentially.
#     """
#     print("OCR background worker started — polling every", poll_interval, "seconds")
#     init_db()
#     while True:
#         db = SessionLocal()
#         try:
#             # pick pending jobs
#             pending = db.query(Job).filter(Job.status == JobStatus.PENDING).all()
#             if not pending:
#                 db.close()
#                 time.sleep(poll_interval)
#                 continue
#             for job in pending:
#                 try:
#                     print("Picking job", job.job_id)
#                     job.status = JobStatus.RUNNING
#                     db.add(job)
#                     db.commit()

#                     output_path = process_job(job)

#                     job.status = JobStatus.DONE
#                     job.output_path = output_path
#                     db.add(job)
#                     db.commit()
#                     print("Job done", job.job_id, "->", output_path)
#                 except Exception as e:
#                     print("Job failed", job.job_id, e)
#                     traceback.print_exc()
#                     job.status = JobStatus.FAILED
#                     db.add(job)
#                     db.commit()
#         except Exception as e:
#             print("Worker loop error:", e)
#             traceback.print_exc()
#         finally:
#             db.close()
#         time.sleep(poll_interval)


# if __name__ == "__main__":
#     worker_loop()



# workers/ocr_background_worker.py
import sys
import os
import time
import json
import traceback
from pathlib import Path
import logging

# Optionally add local PaddleOCR repo to PYTHONPATH (adjust if required)
<<<<<<< Updated upstream
# sys.path.append(r"C:\Users\U6076861\OneDrive - Clarivate Analytics\Documents\proof\pr-bts-ocr-tool-python\software\PaddleOCR")
sys.path.append("/app/service/PaddleOCR")
=======
sys.path.append(r"C:\pr-ec2-ocr-engine-model\software\service\PaddleOCR")
# sys.path.append("/app/service/PaddleOCR")
>>>>>>> Stashed changes

# allow imports from repo root
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

# DB + utils
from utils.ocr_db import SessionLocal, Job, JobStatus, init_db
from utils.ocr_pdf import OcrPdf

# numpy & paddle
import numpy as np
import paddle

# PDF annotation library
import fitz  # PyMuPDF
from PIL import Image

# Import your UnifiedOCRService factory and helper annotation function
from ocr_engine.unified_service import create_unified_service, annotate_image_bytes
from workers.s3_ocr_background_worker import S3Client 

# Base paths (Phase1 uses repo-local data/ocr)
# Use environment override if provided, else default to ./data/ocr relative to repo root
BASE_DIR = Path(os.getenv("OCR_BASE_DIR", Path(__file__).resolve().parents[2] / "data" / "ocr"))
INPUT_ROOT = BASE_DIR / "inputs"
OUTPUT_ROOT = BASE_DIR / "outputs"
INPUT_ROOT.mkdir(parents=True, exist_ok=True)
OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

# Model paths: resolve relative to project (assumes repo root two levels up)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
print("Project root resolved to:", PROJECT_ROOT)

# Model dirs may be configured in create_unified_service; keep defaults there.
DET_MODEL_DIR = os.getenv("DET_MODEL_DIR", None)
REC_MODEL_DIR = os.getenv("REC_MODEL_DIR", None)

# Worker config
POLL_INTERVAL = int(os.getenv("OCR_WORKER_POLL_INTERVAL", "3"))
FORCE_N_COLUMNS = int(os.getenv("OCR_FORCE_N_COLUMNS", "2"))

class OcrBackgroundWorker:
    # Initialize the unified OCR service once per worker process (model load once)
    def __init__(self):
        self.s3Client = S3Client()
        print("Initializing PaddleOCR pipeline for worker (this may take a while)...")
        self.unified_service = self.init_worker_service()
        print("PaddleOCR pipeline initialized in worker.")
        self.logger = logging.getLogger(__name__)

    def init_worker_service(self):
        """
        Initialize Paddle device and create UnifiedOCRService via factory.
        This mirrors create_unified_service() behavior and centralizes model init.
        """
        # Control GPU usage through environment or factory default
        use_gpu = os.getenv("OCR_USE_GPU", "1") not in ("0", "false", "False")
        # If DET/REC model dirs are provided via env, pass them to factory; otherwise use default
        det_dir = DET_MODEL_DIR if DET_MODEL_DIR else None
        rec_dir = REC_MODEL_DIR if REC_MODEL_DIR else None

        svc = create_unified_service(
            det_model_dir=det_dir if det_dir else None,
            rec_model_dir=rec_dir if rec_dir else None,
            use_gpu=use_gpu,
        )
        return svc


    def create_annotated_pdf(self, original_pdf_path: str, page_image_paths: list, page_results: list, out_pdf_path: str):
        """
        Annotated PDF creator with FULL DEBUG LOGGING.
        Supports all PyMuPDF versions by trying shape.draw_polygon,
        then page.draw_polygon, then fallback line drawing.
        """

        print(f"[annotate_pdf] START original={original_pdf_path}")
        print(f"[annotate_pdf] Will write to {out_pdf_path}")

        # ---- Open PDF ----
        try:
            data = self.s3Client.download_file(original_pdf_path)

            if data is None:
                self.logger.error(f"Could not download {original_pdf_path} from S3")
                return None
            doc = fitz.open(stream=data, filetype="pdf")
            print(f"[annotate_pdf] PDF opened successfully: {doc.page_count} pages")
        except Exception as e:
            raise RuntimeError(f"[annotate_pdf] FAILED to open PDF: {e}")

        n_doc_pages = doc.page_count
        n_images = len(page_image_paths)
        n_results = len(page_results)

        print(f"[annotate_pdf] doc_pages={n_doc_pages} images={n_images} page_results={n_results}")

        n = min(n_doc_pages, n_images, n_results)

        # ---- Loop through pages ----
        for i in range(n):
            print(f"\n[annotate_pdf] ---- Processing page {i+1}/{n} ----")

            page = doc.load_page(i)
            page_rect = page.rect
            print(f"[annotate_pdf] page_rect={page_rect}")

            # Load page image
            try:
                img = Image.open(page_image_paths[i])
                img_w, img_h = img.size
                print(f"[annotate_pdf] loaded OCR image: {page_image_paths[i]} size={img_w}x{img_h}")
            except Exception as e:
                print(f"[annotate_pdf] WARNING: failed loading image for page {i}: {e}")
                continue

            # Scaling factors
            scale_x = page_rect.width / float(img_w)
            scale_y = page_rect.height / float(img_h)
            print(f"[annotate_pdf] scale_x={scale_x:.4f} scale_y={scale_y:.4f}")

            seq = page_results[i].get("ordered_sequence", []) or []
            print(f"[annotate_pdf] boxes_on_page={len(seq)}")

            if not seq:
                continue

            # Try shape first
            used_shape = False
            try:
                shape = page.new_shape()
                used_shape = True
                print("[annotate_pdf] Using shape drawing")
            except Exception as e:
                shape = None
                print(f"[annotate_pdf] shape.new_shape FAILED: {e}")

            polygons_drawn = 0

            # ---- Draw polygons ----
            for b in seq:
                poly = b.get("poly", [])
                poly = poly.tolist() if isinstance(poly, np.ndarray) else poly

                if not poly:
                    print("[annotate_pdf] skipped empty poly")
                    continue

                pts = [fitz.Point(float(x) * scale_x, float(y) * scale_y) for x, y in poly]

                drawn_here = False

                # 1) Try shape.draw_polygon
                if used_shape and hasattr(shape, "draw_polygon"):
                    print("[annotate_pdf] Trying shape.draw_polygon")
                    try:
                        shape.draw_polygon(pts)
                        shape.finish(color=(1,0,0), fill=None, width=1.0)
                        drawn_here = True
                    except Exception as e:
                        print(f"[annotate_pdf] shape.draw_polygon FAILED: {e}")

                # 2) Try page.draw_polygon
                if not drawn_here and hasattr(page, "draw_polygon"):
                    print("[annotate_pdf] Trying page.draw_polygon")
                    try:
                        page.draw_polygon([(p.x,p.y) for p in pts], color=(1,0,0), fill=None, width=1.0)
                        drawn_here = True
                    except Exception as e:
                        print(f"[annotate_pdf] page.draw_polygon FAILED: {e}")

                # 3) Fallback draw_line
                if not drawn_here:
                    print("[annotate_pdf] Fallback: drawing lines")
                    try:
                        for a, bpt in zip(pts, pts[1:] + pts[:1]):
                            page.draw_line((a.x, a.y), (bpt.x, bpt.y), color=(1, 0, 0), width=1.0)
                        drawn_here = True
                    except Exception as e:
                        print(f"[annotate_pdf] draw_line FAILED: {e}")

                if drawn_here:
                    polygons_drawn += 1

                # Label
                label = str(b.get("id", ""))
                if label:
                    try:
                        page.insert_text((pts[0].x, max(0, pts[0].y - 10)), label, fontsize=8, color=(0, 0, 1))
                    except Exception as e:
                        print(f"[annotate_pdf] label insert FAILED: {e}")

            print(f"[annotate_pdf] polygons_drawn={polygons_drawn}")

            # Commit shape if used
            if used_shape:
                try:
                    shape.commit()
                    print("[annotate_pdf] shape.commit OK")
                except Exception as e:
                    print(f"[annotate_pdf] shape.commit FAILED: {e}")

        # ---- Save final PDF ----
        try:
            pdf_bytes = doc.tobytes(garbage=4, deflate=True)
            self.s3Client.upload_file(out_pdf_path, pdf_bytes)
            print(f"[annotate_pdf] SAVED annotated PDF -> {out_pdf_path}")
        except Exception as e:
            print(f"[annotate_pdf] FAILED saving PDF: {e}")
        finally:
            doc.close()
            print("[annotate_pdf] CLOSED PDF")

    def process_job(self, job, n_columns: int = FORCE_N_COLUMNS):
        """
        Process a single job record (Job object from DB).
        - Splits PDF or uses single image
        - Calls unified_service.process_image on each page (numpy array)
        - Saves per-page JSON and optional annotated PNG if job.annotate is truthy
        - Writes final merged result.json under OUTPUT_ROOT/<job_id>/result.json
        Returns: path to final result.json (string)
        """
        
        images_dir = OUTPUT_ROOT / job.job_id / "pages"
        ocrPdf = OcrPdf()
        # Split PDF (if pdf) or handle single image path
        if str(job.input_path).lower().endswith(".pdf"):
            pages = ocrPdf.split_pdf_to_images(job.input_path, str(images_dir))
        else:
            # single image file path (already on disk); keep as list
            pages = [job.input_path]

        # read annotate flag once
        try:
            annotate_flag = getattr(job, "annotate", False)
        except Exception:
            annotate_flag = False

        page_results = []
        # Prepare job output directory
        output_dir = OUTPUT_ROOT / job.job_id
        annotated_dir = output_dir / "annotated_pages"
        output_dir.mkdir(parents=True, exist_ok=True)
        annotated_dir.mkdir(parents=True, exist_ok=True)

        for p in pages:
            try:
                # load_image returns a PIL.Image (utils.ocr_pdf)
                pil = ocrPdf.load_image(p)
                # create numpy array from PIL (HxWxC, RGB)
                np_img = np.array(pil)

                # Call the core process_image exactly as before (no logic change)
                res = self.unified_service.process_image(np_img, n_columns)

                # Save per-page JSON beside the page image (same directory)
                page_json_path = Path(p).with_suffix(".json")
                with open(page_json_path, "w", encoding="utf-8") as f:
                    json.dump(res, f, ensure_ascii=False, indent=2)

                if annotate_flag and res.get("ordered_sequence"):
                    try:
                        annotated_bytes = annotate_image_bytes(pil, res["ordered_sequence"])
                        # Save annotated bytes to annotated_dir, keep original page basename
                        page_name = Path(p).stem
                        annotated_path = annotated_dir / f"{page_name}_annotated.png"
                        with open(annotated_path, "wb") as out_img:
                            out_img.write(annotated_bytes)
                        # attach annotated path to result
                        res["annotated_path"] = str(annotated_path)
                    except Exception:
                        # Annotation failure shouldn't break whole job; record error
                        res["annotation_error"] = traceback.format_exc()

                page_results.append(res)
                print(f"Processed page: {p}")
            except Exception as e:
                print("Error processing page", p, e)
                traceback.print_exc()
                # Append an error entry for this page so final result shows failure for that page
                page_results.append({"page": str(p), "error": str(e)})

        # Merge results into a single JSON
        final_path = f"outputs/{job.job_id}/result.json"
        merged = {
            "job_id": job.job_id,
            "pages": page_results,
            "meta": {
                "processed_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "worker_pid": os.getpid(),
            },
        }

        # Create annotated PDF if original was a PDF and annotation was requested
        try:
            if str(job.input_path).lower().endswith(".pdf") and annotate_flag:
                try:
                    annotated_pdf_path =  f"outputs/{job.job_id}/annotated.pdf"
                    print("Creating annotated PDF for job", annotated_pdf_path)
                    self.create_annotated_pdf(str(job.input_path), pages, page_results, str(annotated_pdf_path))
                    merged["annotated_pdf"] = str(annotated_pdf_path)
                except Exception:
                    merged["annotated_pdf_error"] = traceback.format_exc()
        except Exception:
            merged["annotated_pdf_error_outer"] = traceback.format_exc()

        json_bytes = json.dumps(merged, ensure_ascii=False).encode("utf-8")
        self.s3Client.upload_file(final_path, json_bytes)

        return str(final_path)


    def worker_loop(self, poll_interval: int = POLL_INTERVAL):
        """
        Main worker loop: polls DB for pending jobs and processes them sequentially.
        """
        print("OCR background worker started — polling every", poll_interval, "seconds")
        init_db()
        while True:
            db = SessionLocal()
            try:
                # pick pending jobs
                pending = db.query(Job).filter(Job.status == JobStatus.PENDING).all()
                if not pending:
                    db.close()
                    time.sleep(poll_interval)
                    continue
                for job in pending:
                    try:
                        print("Picking job", job.job_id)
                        job.status = JobStatus.RUNNING
                        db.add(job)
                        db.commit()

                        output_path = self.process_job(job)

                        job.status = JobStatus.DONE
                        job.output_path = output_path
                        db.add(job)
                        db.commit()
                        print("Job done", job.job_id, "->", output_path)
                    except Exception as e:
                        print("Job failed", job.job_id, e)
                        traceback.print_exc()
                        job.status = JobStatus.FAILED
                        # record basic error message on Job if column exists
                        try:
                            job.error_message = str(e)
                        except Exception:
                            pass
                        db.add(job)
                        db.commit()
            except Exception as e:
                print("Worker loop error:", e)
                traceback.print_exc()
            finally:
                db.close()
            time.sleep(poll_interval)


if __name__ == "__main__":
    ocrBackgroundWorker = OcrBackgroundWorker()
    ocrBackgroundWorker.worker_loop()
