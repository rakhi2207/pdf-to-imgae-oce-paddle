# import sys
# import os
# import io
# import time
# from pathlib import Path
# from typing import Tuple, List, Dict

# # 1) local PaddleOCR path
# sys.path.append(
#     r"C:\Users\U6076861\OneDrive - Clarivate Analytics\Documents\proof\pr-bts-ocr-tool-python\software\PaddleOCR"
# )

# from fastapi import FastAPI, UploadFile, File, HTTPException
# from fastapi.responses import JSONResponse
# from PIL import Image
# import numpy as np
# import logging

# # v3.3.1 pipeline
# from paddleocr import PaddleOCR

# # ---------- CONFIG ----------
# PROJECT_ROOT = Path(__file__).parent
# MODEL_ROOT = PROJECT_ROOT / "models" / "official_models"

# DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")        # consider switching to mobile det for speed
# REC_MODEL_DIR = str(MODEL_ROOT / "en_PP-OCRv5_mobile_rec")    # mobile rec is OK
# USE_GPU = False   # set True if you have GPU and paddle configured
# MAX_IMAGE_SIDE = 1600   # downscale very large images to this longest side (configurable)
# # ----------------------------

# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger("ocr")

# app = FastAPI()
# ocr_engine = None
# model_load_time = None

# def resize_if_needed(pil_img: Image.Image, max_side: int) -> Tuple[Image.Image, float]:
#     """Resize large images keeping aspect ratio. Returns (img, scale_factor)."""
#     w, h = pil_img.size
#     long_side = max(w, h)
#     if long_side <= max_side:
#         return pil_img, 1.0
#     scale = max_side / float(long_side)
#     new_w = int(round(w * scale))
#     new_h = int(round(h * scale))
#     resized = pil_img.resize((new_w, new_h), resample=Image.LANCZOS)
#     return resized, scale

# def compact_result(raw_result) -> List[Dict]:
#     """
#     Convert predict output into compact JSON: list of {text, box: [[x,y]...], score}
#     This assumes the typical PaddleOCR pipeline output structure.
#     """
#     print(raw_result)
#     compact = []
#     # raw_result often: [{'data': [{'text': '...', 'confidence': 0.99, 'box': [[x,y],...], ...}, ...], 'some_meta': ...}, ...]
#     # we'll try to be defensive and find items that contain 'text' keys.
#     def walk(obj):
#         if isinstance(obj, dict):
#             if "text" in obj and ("box" in obj or "confidence" in obj or "score" in obj):
#                 # normalize keys
#                 text = obj.get("text", "")
#                 score = obj.get("confidence", obj.get("score", None))
#                 box = obj.get("box", obj.get("bbox", None))
#                 compact.append({"text": text, "score": float(score) if score is not None else None, "box": box})
#             else:
#                 for v in obj.values():
#                     walk(v)
#         elif isinstance(obj, (list, tuple)):
#             for item in obj:
#                 walk(item)
#     walk(raw_result)
#     return compact

# @app.on_event("startup")
# def load_models():
#     global ocr_engine, model_load_time
#     t0 = time.time()
#     logger.info("Loading PaddleOCR pipeline (this may take a while on CPU)...")
#     ocr_engine = PaddleOCR(
#         det_model_dir=DET_MODEL_DIR,
#         rec_model_dir=REC_MODEL_DIR,
#         cls_model_dir=None,
#         use_doc_orientation_classify=False,
#         use_angle_cls=False,
#         lang="en",
#     )
#     model_load_time = time.time() - t0
#     logger.info(f"Model loaded in {model_load_time:.2f}s")

# @app.get("/health")
# def health():
#     ready = ocr_engine is not None
#     return {"ready": ready, "model_load_time_s": model_load_time}

# @app.post("/ocr")
# async def ocr_endpoint(file: UploadFile = File(...)):
#     if ocr_engine is None:
#         raise HTTPException(status_code=503, detail="Model not loaded yet")

#     # Read and open image
#     start_total = time.time()
#     content = await file.read()
#     pil_img = Image.open(io.BytesIO(content)).convert("RGB")

#     # Resize if too big
#     pil_img, scale = resize_if_needed(pil_img, MAX_IMAGE_SIDE)

#     np_img = np.array(pil_img)  # HWC uint8
#     # Optionally convert RGB->BGR if you observe color issues:
#     # import cv2; np_img = cv2.cvtColor(np_img, cv2.COLOR_RGB2BGR)

#     # Run predict and measure
#     t0 = time.time()
#     raw = ocr_engine.predict(input=np_img)
#     t_predict = time.time() - t0

#     # Make compact JSON from raw result
#     t0b = time.time()
#     compact = compact_result(raw)
#     t_compact = time.time() - t0b

#     total = time.time() - start_total
#     logger.info(f"Request: predict={t_predict:.2f}s, compact={t_compact:.2f}s, total={total:.2f}s, scale={scale:.3f}")

#     return JSONResponse({
#         "timings": {"predict_s": t_predict, "postproc_s": t_compact, "total_s": total},
#         "scale": scale,
#         "result": compact
#     })

# """
# Unified OCR FastAPI app — truth-value-safe and compatible with v3/v5 pipelines.

# Fixes the "truth value of an array with more than one element is ambiguous" error
# by avoiding boolean checks on numpy arrays and using explicit length/is-none checks.
# """

# import sys
# import os
# import io
# import time
# from pathlib import Path
# from typing import Any, Dict, List

# # Adjust to your local PaddleOCR clone path
# sys.path.append(
#     r"C:\Users\U6076861\OneDrive - Clarivate Analytics\Documents\proof\pr-bts-ocr-tool-python\software\PaddleOCR"
# )

# from fastapi import FastAPI, UploadFile, File, HTTPException
# from fastapi.responses import JSONResponse
# from PIL import Image
# import numpy as np
# from sklearn.cluster import KMeans

# from paddleocr import PaddleOCR

# # ---------- CONFIG ----------
# PROJECT_ROOT = Path(__file__).parent
# MODEL_ROOT = PROJECT_ROOT / "models" / "official_models"

# # You said you are using v5 — keep these if correct (must match inference.yaml Global.model_name)
# DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")        # <-- v5 server det (slow on CPU)
# REC_MODEL_DIR = str(MODEL_ROOT / "en_PP-OCRv5_mobile_rec")     # <-- v5 mobile rec (ok)
# CLS_MODEL_DIR = None

# USE_GPU = False
# MAX_IMAGE_SIDE = 1200
# FORCE_N_COLUMNS = 2

# app = FastAPI(title="Unified OCR Service (v3/v5 safe)")

# ocr_engine: PaddleOCR = None
# model_load_time_s: float = None
# unified_service = None

# # ---------- Helpers ----------
# def resize_if_needed(pil_img: Image.Image, max_side: int) -> (Image.Image, float):
#     w, h = pil_img.size
#     long_side = max(w, h)
#     if long_side <= max_side:
#         return pil_img, 1.0
#     scale = max_side / float(long_side)
#     new_w = int(round(w * scale))
#     new_h = int(round(h * scale))
#     resized = pil_img.resize((new_w, new_h), resample=Image.LANCZOS)
#     return resized, scale

# def safe_float(v) -> float:
#     try:
#         return float(v)
#     except Exception:
#         return float("nan")

# # ---------- UnifiedOCRService ----------
# class UnifiedOCRService:
#     def __init__(self, pipeline: PaddleOCR):
#         self.ocr = pipeline

#     @staticmethod
#     def sort_boxes_basic(boxes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
#         return sorted(boxes, key=lambda b: (b["y_center"], b["x_min"]))

#     def detect_columns(self, boxes: List[Dict[str, Any]], n_columns: int = 2) -> Dict[str, Any]:
#         # explicit checks to avoid ambiguous truth-value tests
#         if boxes is None or len(boxes) == 0 or len(boxes) < n_columns:
#             return {
#                 "columns": {0: boxes or []},
#                 "cluster_centers": [(0, boxes[0]["x_min"])] if boxes and len(boxes) > 0 else [],
#                 "labels": [0] * (len(boxes) if boxes else 0)
#             }

#         X = np.array([[b["x_min"]] for b in boxes])
#         kmeans = KMeans(n_clusters=n_columns, random_state=42, n_init=10)
#         labels = kmeans.fit_predict(X)
#         centers = sorted([(i, c[0]) for i, c in enumerate(kmeans.cluster_centers_)], key=lambda x: x[1])

#         column_boxes = {}
#         for i, center_info in enumerate(centers):
#             cluster_id = center_info[0]
#             # zip boxes and labels safely (both are lists of same length)
#             column_boxes[i] = [b for b, lbl in zip(boxes, labels) if int(lbl) == int(cluster_id)]

#         return {"columns": column_boxes, "cluster_centers": centers, "labels": labels.tolist()}

#     def cluster_rows(self, boxes: List[Dict[str, Any]], row_tolerance_ratio: float = 0.6) -> List[Dict[str, Any]]:
#         if boxes is None or len(boxes) == 0:
#             return []
#         boxes_sorted = sorted(boxes, key=lambda b: b["y_center"])
#         heights = []
#         for b in boxes_sorted:
#             poly = b.get("poly")
#             # Avoid `if poly:` — explicit checks only
#             if poly is None:
#                 continue
#             # poly may be numpy array or list; convert to list
#             poly_list = poly.tolist() if isinstance(poly, np.ndarray) else poly
#             if len(poly_list) == 0:
#                 continue
#             ys = [float(p[1]) for p in poly_list]
#             heights.append(max(ys) - min(ys))
#         if not heights:
#             return boxes_sorted
#         avg_height = float(np.mean(heights))
#         row_tolerance = avg_height * row_tolerance_ratio

#         grouped_rows = []
#         current_row = [boxes_sorted[0]]
#         for b in boxes_sorted[1:]:
#             if abs(b["y_center"] - current_row[-1]["y_center"]) < row_tolerance:
#                 current_row.append(b)
#             else:
#                 grouped_rows.append(current_row)
#                 current_row = [b]
#         grouped_rows.append(current_row)
#         for row in grouped_rows:
#             row.sort(key=lambda x: x["x_min"])
#         return [b for row in grouped_rows for b in row]

#     def process_image(self, image_array: np.ndarray, n_columns: int = 2) -> Dict[str, Any]:
#         # 1) call v3/v5 pipeline predict
#         raw_results = self.ocr.predict(input=image_array)
#         page = {}
#         if isinstance(raw_results, (list, tuple)) and len(raw_results) > 0:
#             page = raw_results[0]
#         elif isinstance(raw_results, dict):
#             page = raw_results
#         else:
#             page = {}

#         # 2) extract recognized texts and polygons robustly (v3/v5 common keys)
#         rec_texts = page.get("rec_texts") or page.get("texts") or page.get("texts_candidates") or []
#         rec_polys = page.get("rec_polys") or page.get("polys") or page.get("polygons") or []

#         raw_data: List[Dict[str, Any]] = []
#         # zip stops at the shortest sequence
#         for i, (text, poly) in enumerate(zip(rec_texts, rec_polys)):
#             # explicit safety checks for poly
#             if poly is None:
#                 continue
#             # If poly is numpy array, convert to list
#             poly_list = poly.tolist() if isinstance(poly, np.ndarray) else poly
#             if len(poly_list) == 0:
#                 continue
#             xs = [float(p[0]) for p in poly_list]
#             ys = [float(p[1]) for p in poly_list]
#             raw_data.append({
#                 "id": int(i + 1),
#                 "text": str(text),
#                 "x_min": float(min(xs)),
#                 "y_center": float(np.mean(ys)),
#                 "poly": [[float(x), float(y)] for x, y in poly_list]
#             })

#         if len(raw_data) == 0:
#             return {
#                 "raw_boxes": [],
#                 "sorted_boxes": [],
#                 "ordered_sequence": [],
#                 "total_boxes": 0,
#                 "columns_detected": 1
#             }

#         sorted_boxes = sorted(raw_data, key=lambda b: (b["y_center"], b["x_min"]))

#         # columns detection (force n_columns when requested)
#         if n_columns == 1 or len(sorted_boxes) < 2:
#             left_boxes = sorted_boxes
#             right_boxes = []
#             detected_columns = 1
#         else:
#             X = np.array([[b["x_min"]] for b in sorted_boxes])
#             kmeans = KMeans(n_clusters=2, random_state=42, n_init=10)
#             labels = kmeans.fit_predict(X)
#             centers = sorted([(i, c[0]) for i, c in enumerate(kmeans.cluster_centers_)], key=lambda x: x[1])
#             left_cluster, right_cluster = int(centers[0][0]), int(centers[1][0])
#             left_boxes = [b for b, lbl in zip(sorted_boxes, labels) if int(lbl) == left_cluster]
#             right_boxes = [b for b, lbl in zip(sorted_boxes, labels) if int(lbl) == right_cluster]
#             detected_columns = 2

#         # sort within columns (explicit length checks)
#         left_boxes = sorted(left_boxes, key=lambda b: (b["y_center"], b["x_min"]))
#         right_boxes = sorted(right_boxes, key=lambda b: (b["y_center"], b["x_min"])) if len(right_boxes) > 0 else []

#         # row clustering - safe variant
#         def _cluster_rows_local(boxes):
#             if boxes is None or len(boxes) == 0:
#                 return []
#             boxes_sorted = sorted(boxes, key=lambda b: b["y_center"])
#             # compute avg height in a safe way
#             heights = []
#             for b in boxes_sorted:
#                 poly = b.get("poly")
#                 if poly is None:
#                     continue
#                 poly_list = poly.tolist() if isinstance(poly, np.ndarray) else poly
#                 if len(poly_list) == 0:
#                     continue
#                 ys = [float(p[1]) for p in poly_list]
#                 heights.append(max(ys) - min(ys))
#             if len(heights) == 0:
#                 return boxes_sorted
#             avg_height = float(np.mean(heights))
#             row_tol = avg_height * 0.6
#             grouped = []
#             curr = [boxes_sorted[0]]
#             for b in boxes_sorted[1:]:
#                 if abs(b["y_center"] - curr[-1]["y_center"]) < row_tol:
#                     curr.append(b)
#                 else:
#                     grouped.append(curr)
#                     curr = [b]
#             grouped.append(curr)
#             for row in grouped:
#                 row.sort(key=lambda x: x["x_min"])
#             return [b for row in grouped for b in row]

#         left_sorted = _cluster_rows_local(left_boxes)
#         right_sorted = _cluster_rows_local(right_boxes)

#         ordered_sequence = left_sorted + right_sorted

#         return {
#             "raw_boxes": raw_data,
#             "sorted_boxes": sorted_boxes,
#             "ordered_sequence": ordered_sequence,
#             "total_boxes": len(raw_data),
#             "columns_detected": int(detected_columns)
#         }

# # ---------- Startup ----------
# @app.on_event("startup")
# def startup_load_model():
#     global ocr_engine, model_load_time_s, unified_service
#     t0 = time.time()

#     if not Path(DET_MODEL_DIR).exists():
#         print(f"Warning: DET_MODEL_DIR does not exist: {DET_MODEL_DIR}")
#     if not Path(REC_MODEL_DIR).exists():
#         print(f"Warning: REC_MODEL_DIR does not exist: {REC_MODEL_DIR}")

#     print("Loading PaddleOCR pipeline (may take a while on CPU)...")
#     ocr_engine = PaddleOCR(
#         det_model_dir=DET_MODEL_DIR,
#         rec_model_dir=REC_MODEL_DIR,
#         cls_model_dir=CLS_MODEL_DIR,
#         use_doc_orientation_classify=False,
#         use_angle_cls=False,
#         lang="en",
#         # use_gpu=USE_GPU,
#         det_limit_side_len=2200,
#         # rec=False
#     )
#     model_load_time_s = time.time() - t0
#     print(f"PaddleOCR loaded in {model_load_time_s:.2f}s")
#     unified_service = UnifiedOCRService(ocr_engine)

# @app.get("/health")
# def health():
#     return {"ready": ocr_engine is not None, "model_load_time_s": model_load_time_s}

# # ---------- Endpoints ----------
# @app.post("/ocr")
# async def ocr_endpoint(file: UploadFile = File(...), n_columns: int = FORCE_N_COLUMNS):
#     if ocr_engine is None:
#         raise HTTPException(status_code=503, detail="Model not loaded")

#     start_total = time.time()
#     contents = await file.read()
#     pil = Image.open(io.BytesIO(contents)).convert("RGB")
#     pil, scale = resize_if_needed(pil, MAX_IMAGE_SIDE)
#     np_img = np.array(pil)

#     try:
#         processed = unified_service.process_image(np_img, n_columns=n_columns)
#     except Exception as e:
#         # return more informative error (avoid revealing sensitive internals in prod)
#         raise HTTPException(status_code=500, detail=f"Processing error: {repr(e)}")

#     total = time.time() - start_total
#     return JSONResponse({
#         "timings": {"total_s": total},
#         "scale": scale,
#         **processed
#     })

# @app.post("/ocr_debug")
# async def ocr_debug(file: UploadFile = File(...)):
#     if ocr_engine is None:
#         raise HTTPException(status_code=503, detail="Model not loaded")
#     contents = await file.read()
#     pil = Image.open(io.BytesIO(contents)).convert("RGB")
#     pil, scale = resize_if_needed(pil, MAX_IMAGE_SIDE)
#     np_img = np.array(pil)

#     t0 = time.time()
#     raw = ocr_engine.predict(input=np_img)
#     t_predict = time.time() - t0

#     # summarizer
#     def summarize(obj, maxchars=800):
#         import numpy as _np
#         def small(x):
#             try:
#                 r = repr(x)
#                 return r if len(r) <= maxchars else r[:maxchars] + "...(truncated)"
#             except Exception:
#                 return str(type(x).__name__)
#         if isinstance(obj, dict):
#             return {"type": "dict", "keys": list(obj.keys()), "sample": {k: small(obj[k]) for k in list(obj.keys())[:5]}}
#         if isinstance(obj, (list, tuple)):
#             return {"type": "list", "len": len(obj), "samples": [small(x) for x in obj[:5]]}
#         if isinstance(obj, _np.ndarray):
#             return {"type": "ndarray", "shape": obj.shape, "dtype": str(obj.dtype)}
#         return {"type": type(obj).__name__, "repr": small(obj)}

#     return JSONResponse({
#         "timings": {"predict_s": t_predict},
#         "scale": scale,
#         "raw_summary": summarize(raw),
#         "first_item_summary": summarize(raw[0]) if isinstance(raw, (list, tuple)) and len(raw) > 0 else None
#     })


"""
Unified OCR FastAPI app with annotation & save endpoints.

- Uses PaddleOCR.predict (v3/v5 compatible)
- Mobile models by default (fast on CPU)
- Endpoints:
  POST /ocr             -> returns processed OCR structure (no saving)
  POST /ocr_annotate     -> runs OCR, saves annotated image + JSON outputs, returns file paths
  POST /ocr_debug       -> returns a short summary of raw pipeline output
  GET  /health          -> readiness & model load time
"""

import sys
import os
import io
import json
import time
from pathlib import Path
from typing import Any, Dict, List

# add your local PaddleOCR repo path (adjust)
sys.path.append(
    r"C:\Users\U6076861\OneDrive - Clarivate Analytics\Documents\proof\pr-bts-ocr-tool-python\software\PaddleOCR"
)

from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.responses import JSONResponse
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from sklearn.cluster import KMeans

from paddleocr import PaddleOCR

# ---------- CONFIG ----------
PROJECT_ROOT = Path(__file__).parent
MODEL_ROOT = PROJECT_ROOT / "models" / "official_models"

# DEFAULT: mobile models (you said you are using mobile; adjust if needed)
DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")        # <-- v5 server det (slow on CPU)
REC_MODEL_DIR = str(MODEL_ROOT / "en_PP-OCRv5_mobile_rec") 
CLS_MODEL_DIR = None

USE_GPU = False
MAX_IMAGE_SIDE = 800
FORCE_N_COLUMNS = 2

# output dirs
OUTPUT_ROOT = PROJECT_ROOT / "output"
ANNOTATED_DIR = OUTPUT_ROOT / "annotated"
JSON_DIR = OUTPUT_ROOT / "json"

# ---------- APP ----------
app = FastAPI(title="Unified OCR + Annotate Service")
ocr_engine: PaddleOCR = None
model_load_time_s: float = None
unified_service = None

# ---------- Helpers ----------
def resize_if_needed(pil_img: Image.Image, max_side: int) -> (Image.Image, float):
    w, h = pil_img.size
    long_side = max(w, h)
    if long_side <= max_side:
        return pil_img, 1.0
    scale = max_side / float(long_side)
    new_w = int(round(w * scale))
    new_h = int(round(h * scale))
    resized = pil_img.resize((new_w, new_h), resample=Image.LANCZOS)
    return resized, scale

def ensure_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)

# ---------- Annotation & save utilities (as requested) ----------
def annotate_and_save_image_from_sequence(
    image_pil: Image.Image,
    sequence: List[Dict[str, Any]],
    out_path: str
) -> str:
    """
    Draw polygons and index numbers on the original-space PIL image and save to out_path.
    sequence: list of boxes with 'poly' field (list of [x,y])
    """
    out_path = Path(out_path)
    ensure_dir(out_path.parent)

    img = image_pil.convert("RGB")
    draw = ImageDraw.Draw(img)
    # try load default font; it's fine if None
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None

    for i, b in enumerate(sequence):
        poly = b.get("poly", []) or []
        # ensure poly is a list of pairs
        poly_list = poly.tolist() if isinstance(poly, np.ndarray) else poly
        xy = [(int(round(x)), int(round(y))) for x, y in poly_list]
        if len(xy) >= 3:
            draw.polygon(xy, outline="red")
        if len(xy) > 0:
            x0, y0 = xy[0]
            # draw label slightly above first poly point
            text_pos = (x0, max(0, y0 - 12))
            draw.text(text_pos, str(i + 1), fill="blue", font=font)

    img.save(out_path)
    return str(out_path)

def save_results_json(out_dir: str, results: Dict[str, Any]) -> None:
    out_dir = Path(out_dir)
    ensure_dir(out_dir)
    with open(out_dir / "raw_boxes.json", "w", encoding="utf-8") as f:
        json.dump(results.get("raw_boxes", []), f, indent=2, ensure_ascii=False)
    with open(out_dir / "sorted_boxes.json", "w", encoding="utf-8") as f:
        json.dump(results.get("sorted_boxes", []), f, indent=2, ensure_ascii=False)
    with open(out_dir / "ordered_sequence.json", "w", encoding="utf-8") as f:
        json.dump(results.get("ordered_sequence", []), f, indent=2, ensure_ascii=False)

# ---------- UnifiedOCRService ----------
class UnifiedOCRService:
    def __init__(self, pipeline: PaddleOCR):
        self.ocr = pipeline

    def process_image(self, image_array: np.ndarray, n_columns: int = 2) -> Dict[str, Any]:
        raw_results = self.ocr.predict(input=image_array)
        page = {}
        if isinstance(raw_results, (list, tuple)) and len(raw_results) > 0:
            page = raw_results[0]
        elif isinstance(raw_results, dict):
            page = raw_results
        else:
            page = {}

        rec_texts = page.get("rec_texts") or page.get("texts") or page.get("texts_candidates") or []
        rec_polys = page.get("rec_polys") or page.get("polys") or page.get("polygons") or []

        raw_data: List[Dict[str, Any]] = []
        for i, (text, poly) in enumerate(zip(rec_texts, rec_polys)):
            if poly is None:
                continue
            poly_list = poly.tolist() if isinstance(poly, np.ndarray) else poly
            if len(poly_list) == 0:
                continue
            xs = [float(p[0]) for p in poly_list]
            ys = [float(p[1]) for p in poly_list]
            raw_data.append({
                "id": int(i + 1),
                "text": str(text),
                "x_min": float(min(xs)),
                "y_center": float(np.mean(ys)),
                "poly": [[float(x), float(y)] for x, y in poly_list]
            })

        if len(raw_data) == 0:
            return {
                "raw_boxes": [],
                "sorted_boxes": [],
                "ordered_sequence": [],
                "total_boxes": 0,
                "columns_detected": 1
            }

        sorted_boxes = sorted(raw_data, key=lambda b: (b["y_center"], b["x_min"]))

        if n_columns == 1 or len(sorted_boxes) < 2:
            left_boxes = sorted_boxes
            right_boxes = []
            detected_columns = 1
        else:
            X = np.array([[b["x_min"]] for b in sorted_boxes])
            kmeans = KMeans(n_clusters=2, random_state=42, n_init=10)
            labels = kmeans.fit_predict(X)
            centers = sorted([(i, c[0]) for i, c in enumerate(kmeans.cluster_centers_)], key=lambda x: x[1])
            left_cluster, right_cluster = int(centers[0][0]), int(centers[1][0])
            left_boxes = [b for b, lbl in zip(sorted_boxes, labels) if int(lbl) == left_cluster]
            right_boxes = [b for b, lbl in zip(sorted_boxes, labels) if int(lbl) == right_cluster]
            detected_columns = 2

        left_boxes = sorted(left_boxes, key=lambda b: (b["y_center"], b["x_min"]))
        right_boxes = sorted(right_boxes, key=lambda b: (b["y_center"], b["x_min"])) if len(right_boxes) > 0 else []

        def _cluster_rows_local(boxes):
            if boxes is None or len(boxes) == 0:
                return []
            boxes_sorted = sorted(boxes, key=lambda b: b["y_center"])
            heights = []
            for b in boxes_sorted:
                poly = b.get("poly")
                if poly is None:
                    continue
                poly_list = poly.tolist() if isinstance(poly, np.ndarray) else poly
                if len(poly_list) == 0:
                    continue
                ys = [float(p[1]) for p in poly_list]
                heights.append(max(ys) - min(ys))
            if len(heights) == 0:
                return boxes_sorted
            avg_height = float(np.mean(heights))
            row_tol = avg_height * 0.6
            grouped = []
            curr = [boxes_sorted[0]]
            for b in boxes_sorted[1:]:
                if abs(b["y_center"] - curr[-1]["y_center"]) < row_tol:
                    curr.append(b)
                else:
                    grouped.append(curr)
                    curr = [b]
            grouped.append(curr)
            for row in grouped:
                row.sort(key=lambda x: x["x_min"])
            return [b for row in grouped for b in row]

        left_sorted = _cluster_rows_local(left_boxes)
        right_sorted = _cluster_rows_local(right_boxes)

        ordered_sequence = left_sorted + right_sorted

        return {
            "raw_boxes": raw_data,
            "sorted_boxes": sorted_boxes,
            "ordered_sequence": ordered_sequence,
            "total_boxes": len(raw_data),
            "columns_detected": int(detected_columns)
        }

# ---------- Startup: load model ----------
@app.on_event("startup")
def startup_load_model():
    global ocr_engine, model_load_time_s, unified_service
    t0 = time.time()

    print(f"Using DET_MODEL_DIR={DET_MODEL_DIR}")
    print(f"Using REC_MODEL_DIR={REC_MODEL_DIR}")

    if not Path(DET_MODEL_DIR).exists():
        print(f"Warning: DET_MODEL_DIR does not exist: {DET_MODEL_DIR}")
    if not Path(REC_MODEL_DIR).exists():
        print(f"Warning: REC_MODEL_DIR does not exist: {REC_MODEL_DIR}")

    print("Loading PaddleOCR pipeline (may take a while on CPU)...")
    ocr_engine = PaddleOCR(
        det_model_dir=DET_MODEL_DIR,
        rec_model_dir=REC_MODEL_DIR,
        cls_model_dir=CLS_MODEL_DIR,
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_angle_cls=False,
        lang="en",
        # use_gpu=USE_GPU,
        det_limit_side_len=2200,
        # rec=False
    )
    model_load_time_s = time.time() - t0
    print(f"PaddleOCR loaded in {model_load_time_s:.2f}s")
    unified_service = UnifiedOCRService(ocr_engine)

@app.get("/health")
def health():
    return {"ready": ocr_engine is not None, "model_load_time_s": model_load_time_s}

# ---------- Endpoints ----------
@app.post("/ocr")
async def ocr_endpoint(file: UploadFile = File(...), n_columns: int = FORCE_N_COLUMNS):
    if ocr_engine is None:
        raise HTTPException(status_code=503, detail="Model not loaded")

    start_total = time.time()
    contents = await file.read()
    pil = Image.open(io.BytesIO(contents)).convert("RGB")
    pil, scale = resize_if_needed(pil, MAX_IMAGE_SIDE)
    np_img = np.array(pil)

    try:
        processed = unified_service.process_image(np_img, n_columns=n_columns)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {repr(e)}")

    total = time.time() - start_total
    return JSONResponse({
        "timings": {"total_s": total},
        "scale": scale,
        **processed
    })

@app.post("/ocr_annotate")
async def ocr_annotate(
    file: UploadFile = File(...),
    n_columns: int = FORCE_N_COLUMNS,
    out_basename: str = Form(None)
):
    """
    Run OCR and save annotated image + JSON outputs.
    - out_basename: optional base filename (no extension). If not provided, timestamp-based name is used.
    """
    if ocr_engine is None:
        raise HTTPException(status_code=503, detail="Model not loaded")

    start_total = time.time()
    contents = await file.read()
    pil_orig = Image.open(io.BytesIO(contents)).convert("RGB")

    # Work on a resized copy for prediction but keep original for annotation (original-space)
    pil_for_pred, scale = resize_if_needed(pil_orig.copy(), MAX_IMAGE_SIDE)
    np_img = np.array(pil_for_pred)

    try:
        processed = unified_service.process_image(np_img, n_columns=n_columns)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {repr(e)}")

    # If we resized for prediction, we must map polygons back to original coordinate space
    scale_inv = 1.0 / scale if scale != 0 else 1.0
    # map poly coordinates back to original image scale
    def scale_back_sequence(seq):
        scaled = []
        for b in seq:
            poly = b.get("poly", [])
            # poly is in resized image coords; scale back to original image coords
            poly_list = poly if not isinstance(poly, np.ndarray) else poly.tolist()
            poly_back = [[float(x) * scale_inv, float(y) * scale_inv] for x, y in poly_list]
            nb = dict(b)  # shallow copy
            nb["poly"] = poly_back
            scaled.append(nb)
        return scaled

    # adjust sequences
    raw_boxes_scaled = scale_back_sequence(processed.get("raw_boxes", []))
    sorted_boxes_scaled = scale_back_sequence(processed.get("sorted_boxes", []))
    ordered_sequence_scaled = scale_back_sequence(processed.get("ordered_sequence", []))

    # save outputs
    ts = int(time.time())
    base_name = out_basename.strip() if out_basename else f"ocr_{ts}"
    annotated_path = ANNOTATED_DIR / f"{base_name}.jpg"
    json_out_dir = JSON_DIR / base_name

    ensure_dir(ANNOTATED_DIR)
    ensure_dir(JSON_DIR)

    # annotate on original image (original-space)
    try:
        saved_img_path = annotate_and_save_image_from_sequence(pil_orig, ordered_sequence_scaled, str(annotated_path))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Annotation error: {repr(e)}")

    # save json results
    try:
        save_results_json(str(json_out_dir), {
            "raw_boxes": raw_boxes_scaled,
            "sorted_boxes": sorted_boxes_scaled,
            "ordered_sequence": ordered_sequence_scaled
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Save JSON error: {repr(e)}")

    total = time.time() - start_total
    return JSONResponse({
        "timings": {"total_s": total},
        "scale": scale,
        "annotated_image": str(saved_img_path),
        "json_dir": str(json_out_dir),
        "total_boxes": processed.get("total_boxes", 0),
        **processed
    })

@app.post("/ocr_debug")
async def ocr_debug(file: UploadFile = File(...)):
    if ocr_engine is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    contents = await file.read()
    pil = Image.open(io.BytesIO(contents)).convert("RGB")
    pil, scale = resize_if_needed(pil, MAX_IMAGE_SIDE)
    np_img = np.array(pil)

    t0 = time.time()
    raw = ocr_engine.predict(input=np_img)
    t_predict = time.time() - t0

    def summarize(obj, maxchars=800):
        import numpy as _np
        def small(x):
            try:
                r = repr(x)
                return r if len(r) <= maxchars else r[:maxchars] + "...(truncated)"
            except Exception:
                return str(type(x).__name__)
        if isinstance(obj, dict):
            return {"type": "dict", "keys": list(obj.keys()), "sample": {k: small(obj[k]) for k in list(obj.keys())[:5]}}
        if isinstance(obj, (list, tuple)):
            return {"type": "list", "len": len(obj), "samples": [small(x) for x in obj[:5]]}
        if isinstance(obj, _np.ndarray):
            return {"type": "ndarray", "shape": obj.shape, "dtype": str(obj.dtype)}
        return {"type": type(obj).__name__, "repr": small(obj)}

    return JSONResponse({
        "timings": {"predict_s": t_predict},
        "scale": scale,
        "raw_summary": summarize(raw),
        "first_item_summary": summarize(raw[0]) if isinstance(raw, (list, tuple)) and len(raw) > 0 else None
    })
