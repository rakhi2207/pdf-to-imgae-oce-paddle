import sys
import os
import io
import json
import time
from pathlib import Path
from typing import Any, Dict, List

# ---------------------------------------------------------
# CHANGE #1 — DOCKER PATH (instead of your Windows path)
# ---------------------------------------------------------
sys.path.append("/app/PaddleOCR")

from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.responses import JSONResponse
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from sklearn.cluster import KMeans

# ---------------------------------------------------------
# CHANGE #2 — GPU DEVICE (safe for AWS GPU environments)
# ---------------------------------------------------------
import paddle
paddle.device.set_device("gpu")

from paddleocr import PaddleOCR

PROJECT_ROOT = Path(__file__).parent
MODEL_ROOT = PROJECT_ROOT / "models" / "official_models" / "gpu"

DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")
REC_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_rec")
CLS_MODEL_DIR = None

USE_GPU = True
MAX_IMAGE_SIDE = 800
FORCE_N_COLUMNS = 2

OUTPUT_ROOT = PROJECT_ROOT / "output"
ANNOTATED_DIR = OUTPUT_ROOT / "annotated"
JSON_DIR = OUTPUT_ROOT / "json"

app = FastAPI(title="Unified OCR + Annotate Service (GPU)")
ocr_engine: PaddleOCR = None
model_load_time_s: float = None
unified_service = None


# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------
def resize_if_needed(pil_img: Image.Image, max_side: int):
    w, h = pil_img.size
    long_side = max(w, h)
    if long_side <= max_side:
        return pil_img, 1.0
    scale = max_side / long_side
    new_w = int(w * scale)
    new_h = int(h * scale)
    return pil_img.resize((new_w, new_h), Image.LANCZOS), scale


def ensure_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)


def annotate_and_save_image_from_sequence(image_pil, sequence, out_path):
    out_path = Path(out_path)
    ensure_dir(out_path.parent)

    img = image_pil.convert("RGB")
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.load_default()
    except:
        font = None

    for i, b in enumerate(sequence):
        poly = b.get("poly", []) or []
        poly = poly.tolist() if isinstance(poly, np.ndarray) else poly
        xy = [(int(x), int(y)) for x, y in poly]

        if len(xy) >= 3:
            draw.polygon(xy, outline="red")

        if xy:
            x0, y0 = xy[0]
            draw.text((x0, y0 - 12), str(i + 1), fill="blue", font=font)

    img.save(out_path)
    return str(out_path)


def save_results_json(out_dir: str, results: Dict[str, Any]):
    out_dir = Path(out_dir)
    ensure_dir(out_dir)

    with open(out_dir / "raw_boxes.json", "w") as f:
        json.dump(results.get("raw_boxes", []), f, indent=2)

    with open(out_dir / "sorted_boxes.json", "w") as f:
        json.dump(results.get("sorted_boxes", []), f, indent=2)

    with open(out_dir / "ordered_sequence.json", "w") as f:
        json.dump(results.get("ordered_sequence", []), f, indent=2)


# ---------------------------------------------------------
# OCR SERVICE
# ---------------------------------------------------------
class UnifiedOCRService:
    def __init__(self, pipeline: PaddleOCR):
        self.ocr = pipeline

    def process_image(self, image_array: np.ndarray, n_columns: int = 2):
        raw_results = self.ocr.predict(input=image_array)

        page = {}
        if isinstance(raw_results, list) and len(raw_results):
            page = raw_results[0]

        rec_texts = (
            page.get("rec_texts")
            or page.get("texts")
            or page.get("texts_candidates")
            or []
        )
        rec_polys = (
            page.get("rec_polys")
            or page.get("polys")
            or page.get("polygons")
            or []
        )

        raw_data = []
        for i, (text, poly) in enumerate(zip(rec_texts, rec_polys)):
            if poly is None:
                continue

            poly = poly.tolist() if isinstance(poly, np.ndarray) else poly
            if not poly:
                continue

            xs = [p[0] for p in poly]
            ys = [p[1] for p in poly]

            raw_data.append(
                {
                    "id": i + 1,
                    "text": text,
                    "x_min": float(min(xs)),
                    "y_center": float(np.mean(ys)),
                    "poly": poly,
                }
            )

        if not raw_data:
            return {
                "raw_boxes": [],
                "sorted_boxes": [],
                "ordered_sequence": [],
                "total_boxes": 0,
                "columns_detected": 1,
            }

        sorted_boxes = sorted(raw_data, key=lambda b: (b["y_center"], b["x_min"]))

        if len(sorted_boxes) < 2 or n_columns == 1:
            return {
                "raw_boxes": raw_data,
                "sorted_boxes": sorted_boxes,
                "ordered_sequence": sorted_boxes,
                "total_boxes": len(raw_data),
                "columns_detected": 1,
            }

        X = np.array([[b["x_min"]] for b in sorted_boxes])
        kmeans = KMeans(n_clusters=2, random_state=42, n_init=10)
        labels = kmeans.fit_predict(X)

        centers = sorted(
            [(i, c[0]) for i, c in enumerate(kmeans.cluster_centers_)],
            key=lambda x: x[1],
        )

        left_cluster = centers[0][0]
        right_cluster = centers[1][0]

        left_boxes = [
            b for b, lbl in zip(sorted_boxes, labels) if int(lbl) == left_cluster
        ]
        right_boxes = [
            b for b, lbl in zip(sorted_boxes, labels) if int(lbl) == right_cluster
        ]

        def cluster_rows(boxes):
            if not boxes:
                return []

            boxes_sorted = sorted(boxes, key=lambda b: b["y_center"])

            heights = []
            for b in boxes_sorted:
                ys = [p[1] for p in b["poly"]]
                heights.append(max(ys) - min(ys))

            if not heights:
                return boxes_sorted

            avg_h = np.mean(heights)
            tol = avg_h * 0.6

            grouped = []
            curr = [boxes_sorted[0]]
            for b in boxes_sorted[1:]:
                if abs(b["y_center"] - curr[-1]["y_center"]) < tol:
                    curr.append(b)
                else:
                    grouped.append(curr)
                    curr = [b]
            grouped.append(curr)

            flat = []
            for row in grouped:
                row.sort(key=lambda x: x["x_min"])
                flat.extend(row)
            return flat

        ordered = cluster_rows(left_boxes) + cluster_rows(right_boxes)

        return {
            "raw_boxes": raw_data,
            "sorted_boxes": sorted_boxes,
            "ordered_sequence": ordered,
            "total_boxes": len(raw_data),
            "columns_detected": 2,
        }


# ---------------------------------------------------------
# STARTUP
# ---------------------------------------------------------
@app.on_event("startup")
def startup_load_model():
    global ocr_engine, model_load_time_s, unified_service
    t0 = time.time()

    print("Loading PaddleOCR on GPU…")

    ocr_engine = PaddleOCR(
        text_detection_model_dir=DET_MODEL_DIR,
        text_recognition_model_dir=REC_MODEL_DIR,
        textline_orientation_model_dir=None,
        use_doc_orientation_classify=False,
        use_textline_orientation=False,
        use_doc_unwarping=False,
        lang="en",
        text_det_limit_side_len=1200,
    )

    model_load_time_s = time.time() - t0
    unified_service = UnifiedOCRService(ocr_engine)

    print(f"Model loaded in {model_load_time_s:.2f}s")


# ---------------------------------------------------------
# ENDPOINTS
# ---------------------------------------------------------

@app.get("/health")
def health():
    return {"ready": ocr_engine is not None, "model_load_time_s": model_load_time_s}


@app.post("/ocr")
async def ocr_endpoint(file: UploadFile = File(...), n_columns: int = FORCE_N_COLUMNS):

    contents = await file.read()
    pil = Image.open(io.BytesIO(contents)).convert("RGB")
    pil, scale = resize_if_needed(pil, MAX_IMAGE_SIDE)
    np_img = np.array(pil)

    start = time.time()
    processed = unified_service.process_image(np_img, n_columns)
    total = time.time() - start

    return { "timings": {"total_s": total}, "scale": scale, **processed }


@app.post("/ocr_annotate")
async def ocr_annotate(
    file: UploadFile = File(...), 
    n_columns: int = FORCE_N_COLUMNS, 
    out_basename: str = Form(None)
):
    contents = await file.read()
    pil_orig = Image.open(io.BytesIO(contents)).convert("RGB")

    pil_pred, scale = resize_if_needed(pil_orig.copy(), MAX_IMAGE_SIDE)
    np_img = np.array(pil_pred)

    processed = unified_service.process_image(np_img, n_columns)

    inv = 1.0 / scale if scale else 1.0

    def scale_back(seq):
        out = []
        for b in seq:
            poly = b["poly"]
            poly = poly.tolist() if isinstance(poly, np.ndarray) else poly
            poly2 = [[x * inv, y * inv] for x, y in poly]
            nb = dict(b)
            nb["poly"] = poly2
            out.append(nb)
        return out

    raw_s = scale_back(processed["raw_boxes"])
    sorted_s = scale_back(processed["sorted_boxes"])
    ordered_s = scale_back(processed["ordered_sequence"])

    ts = int(time.time())
    name = out_basename or f"ocr_{ts}"

    annotated_path = ANNOTATED_DIR / f"{name}.jpg"
    json_out_dir = JSON_DIR / name

    ensure_dir(ANNOTATED_DIR)
    ensure_dir(JSON_DIR)

    annotate_and_save_image_from_sequence(pil_orig, ordered_s, annotated_path)

    save_results_json(json_out_dir, {
        "raw_boxes": raw_s,
        "sorted_boxes": sorted_s,
        "ordered_sequence": ordered_s
    })

    return {
        "scale": scale,
        "annotated_image": str(annotated_path),
        "json_dir": str(json_out_dir),
        "total_boxes": processed["total_boxes"],
        **processed
    }


@app.post("/ocr_debug")
async def ocr_debug(file: UploadFile = File(...)):
    contents = await file.read()

    pil = Image.open(io.BytesIO(contents)).convert("RGB")
    pil, scale = resize_if_needed(pil, MAX_IMAGE_SIDE)
    np_img = np.array(pil)

    t0 = time.time()
    raw = ocr_engine.predict(input=np_img)
    t_predict = time.time() - t0

    def summarize(obj):
        if isinstance(obj, dict):
            return {"dict_keys": list(obj.keys())}
        if isinstance(obj, list):
            return {"list_len": len(obj)}
        return str(type(obj))

    return {
        "predict_s": t_predict,
        "scale": scale,
        "raw_summary": summarize(raw)
    }
