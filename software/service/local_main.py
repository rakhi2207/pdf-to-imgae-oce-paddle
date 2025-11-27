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

# ---------- GPU plumbing (minimal) ----------
import paddle
# ensure paddle will use GPU device 0
paddle.set_device("gpu:0")

from paddleocr import PaddleOCR

PROJECT_ROOT = Path(__file__).parent
MODEL_ROOT = PROJECT_ROOT / "models" / "official_models" / "gpu"

# DEFAULT: (kept exactly as you had it)
DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")
REC_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_rec")
CLS_MODEL_DIR = None

# Minimal change: enable GPU
USE_GPU = True

MAX_IMAGE_SIDE = 800
FORCE_N_COLUMNS = 2

# output dirs
OUTPUT_ROOT = PROJECT_ROOT / "output"
ANNOTATED_DIR = OUTPUT_ROOT / "annotated"
JSON_DIR = OUTPUT_ROOT / "json"

# ---------- APP ----------
app = FastAPI(title="Unified OCR + Annotate Service (GPU)")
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

# ---------- Annotation & save utilities ----------
def annotate_and_save_image_from_sequence(
    image_pil: Image.Image,
    sequence: List[Dict[str, Any]],
    out_path: str
) -> str:
    out_path = Path(out_path)
    ensure_dir(out_path.parent)

    img = image_pil.convert("RGB")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None

    for i, b in enumerate(sequence):
        poly = b.get("poly", []) or []
        poly_list = poly.tolist() if isinstance(poly, np.ndarray) else poly
        xy = [(int(round(x)), int(round(y))) for x, y in poly_list]
        if len(xy) >= 3:
            draw.polygon(xy, outline="red")
        if len(xy) > 0:
            x0, y0 = xy[0]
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

    print("Loading PaddleOCR pipeline (may take a while on GPU)...")
    ocr_engine = PaddleOCR(
        text_detection_model_dir=DET_MODEL_DIR,
        text_recognition_model_dir=REC_MODEL_DIR,
        textline_orientation_model_dir=None,
        use_doc_orientation_classify=False,
        use_textline_orientation=False,
        use_doc_unwarping=False,
        lang="en",
        # use_gpu=True,
        text_det_limit_side_len=1200,  # tune: 800..1600 -> smaller = faster
        # rec=False  # keep recognition minimal if you prefer; set True if needed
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
    if ocr_engine is None:
        raise HTTPException(status_code=503, detail="Model not loaded")

    start_total = time.time()
    contents = await file.read()
    pil_orig = Image.open(io.BytesIO(contents)).convert("RGB")

    pil_for_pred, scale = resize_if_needed(pil_orig.copy(), MAX_IMAGE_SIDE)
    np_img = np.array(pil_for_pred)

    try:
        processed = unified_service.process_image(np_img, n_columns=n_columns)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {repr(e)}")

    scale_inv = 1.0 / scale if scale != 0 else 1.0
    def scale_back_sequence(seq):
        scaled = []
        for b in seq:
            poly = b.get("poly", [])
            poly_list = poly if not isinstance(poly, np.ndarray) else poly.tolist()
            poly_back = [[float(x) * scale_inv, float(y) * scale_inv] for x, y in poly_list]
            nb = dict(b)
            nb["poly"] = poly_back
            scaled.append(nb)
        return scaled

    raw_boxes_scaled = scale_back_sequence(processed.get("raw_boxes", []))
    sorted_boxes_scaled = scale_back_sequence(processed.get("sorted_boxes", []))
    ordered_sequence_scaled = scale_back_sequence(processed.get("ordered_sequence", []))

    ts = int(time.time())
    base_name = out_basename.strip() if out_basename else f"ocr_{ts}"
    annotated_path = ANNOTATED_DIR / f"{base_name}.jpg"
    json_out_dir = JSON_DIR / base_name

    ensure_dir(ANNOTATED_DIR)
    ensure_dir(JSON_DIR)

    try:
        saved_img_path = annotate_and_save_image_from_sequence(pil_orig, ordered_sequence_scaled, str(annotated_path))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Annotation error: {repr(e)}")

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
