# # ocr_engine/unified_service.py
# import sys
# import os
# import io
# import json
# import time
# from pathlib import Path
# from typing import Any, Dict, List

# from PIL import Image, ImageDraw, ImageFont
# import numpy as np
# from sklearn.cluster import KMeans

# # Paddle/PaddleOCR imports
# import paddle
# from paddleocr import PaddleOCR

# # ---------------------------------------------------------
# # CONFIGURATION (adjust paths if your repo layout differs)
# # ---------------------------------------------------------
# PROJECT_ROOT = Path(__file__).resolve().parents[1]  # repo_root/ocr_engine -> repo_root
# MODEL_ROOT = PROJECT_ROOT / "models" / "official_models" / "gpu"

# DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")
# REC_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_rec")
# CLS_MODEL_DIR = None

# USE_GPU = True
# MAX_IMAGE_SIDE = 800
# FORCE_N_COLUMNS = 2

# OUTPUT_ROOT = PROJECT_ROOT / "output"
# ANNOTATED_DIR = OUTPUT_ROOT / "annotated"
# JSON_DIR = OUTPUT_ROOT / "json"

# # ---------------------------------------------------------
# # HELPERS
# # ---------------------------------------------------------
# def resize_if_needed(pil_img: Image.Image, max_side: int):
#     w, h = pil_img.size
#     long_side = max(w, h)
#     if long_side <= max_side:
#         return pil_img, 1.0
#     scale = max_side / long_side
#     new_w = int(w * scale)
#     new_h = int(h * scale)
#     return pil_img.resize((new_w, new_h), Image.LANCZOS), scale


# def ensure_dir(path: Path):
#     path.mkdir(parents=True, exist_ok=True)


# def annotate_and_save_image_from_sequence(image_pil: Image.Image, sequence: List[Dict[str, Any]], out_path: str):
#     out_path = Path(out_path)
#     ensure_dir(out_path.parent)

#     img = image_pil.convert("RGB")
#     draw = ImageDraw.Draw(img)

#     try:
#         font = ImageFont.load_default()
#     except Exception:
#         font = None

#     for i, b in enumerate(sequence):
#         poly = b.get("poly", []) or []
#         poly = poly.tolist() if isinstance(poly, np.ndarray) else poly
#         xy = [(int(x), int(y)) for x, y in poly]

#         if len(xy) >= 3:
#             draw.polygon(xy, outline="red")

#         if xy:
#             x0, y0 = xy[0]
#             draw.text((x0, y0 - 12), str(i + 1), fill="blue", font=font)

#     img.save(out_path)
#     return str(out_path)


# def save_results_json(out_dir: str, results: Dict[str, Any]):
#     out_dir = Path(out_dir)
#     ensure_dir(out_dir)

#     with open(out_dir / "raw_boxes.json", "w", encoding="utf-8") as f:
#         json.dump(results.get("raw_boxes", []), f, indent=2)

#     with open(out_dir / "sorted_boxes.json", "w", encoding="utf-8") as f:
#         json.dump(results.get("sorted_boxes", []), f, indent=2)

#     with open(out_dir / "ordered_sequence.json", "w", encoding="utf-8") as f:
#         json.dump(results.get("ordered_sequence", []), f, indent=2)


# # ---------------------------------------------------------
# # UNIFIED OCR SERVICE
# # ---------------------------------------------------------
# class UnifiedOCRService:
#     """
#     Wrapper around a PaddleOCR pipeline. Expects PaddleOCR instance passed into constructor.
#     Call `process_image(np_array, n_columns=2)` where `np_array` is a HxWxC numpy image (RGB).
#     """

#     def __init__(self, pipeline: PaddleOCR):
#         self.ocr = pipeline

#     def process_image(self, image_array: np.ndarray, n_columns: int = 2):
#         # Run PaddleOCR pipeline (your original logic used `.predict(input=...)`)
#         raw_results = self.ocr.predict(input=image_array)

#         page = {}
#         if isinstance(raw_results, list) and len(raw_results):
#             page = raw_results[0]

#         rec_texts = (
#             page.get("rec_texts")
#             or page.get("texts")
#             or page.get("texts_candidates")
#             or []
#         )
#         rec_polys = (
#             page.get("rec_polys")
#             or page.get("polys")
#             or page.get("polygons")
#             or []
#         )

#         raw_data = []
#         for i, (text, poly) in enumerate(zip(rec_texts, rec_polys)):
#             if poly is None:
#                 continue

#             poly = poly.tolist() if isinstance(poly, np.ndarray) else poly
#             if not poly:
#                 continue

#             xs = [p[0] for p in poly]
#             ys = [p[1] for p in poly]

#             raw_data.append(
#                 {
#                     "id": i + 1,
#                     "text": text,
#                     "x_min": float(min(xs)),
#                     "y_center": float(np.mean(ys)),
#                     "poly": poly,
#                 }
#             )

#         if not raw_data:
#             return {
#                 "raw_boxes": [],
#                 "sorted_boxes": [],
#                 "ordered_sequence": [],
#                 "total_boxes": 0,
#                 "columns_detected": 1,
#             }

#         sorted_boxes = sorted(raw_data, key=lambda b: (b["y_center"], b["x_min"]))

#         if len(sorted_boxes) < 2 or n_columns == 1:
#             return {
#                 "raw_boxes": raw_data,
#                 "sorted_boxes": sorted_boxes,
#                 "ordered_sequence": sorted_boxes,
#                 "total_boxes": len(raw_data),
#                 "columns_detected": 1,
#             }

#         # Cluster into two columns by x_min
#         X = np.array([[b["x_min"]] for b in sorted_boxes])
#         kmeans = KMeans(n_clusters=2, random_state=42, n_init=10)
#         labels = kmeans.fit_predict(X)

#         centers = sorted(
#             [(i, c[0]) for i, c in enumerate(kmeans.cluster_centers_)],
#             key=lambda x: x[1],
#         )

#         left_cluster = centers[0][0]
#         right_cluster = centers[1][0]

#         left_boxes = [
#             b for b, lbl in zip(sorted_boxes, labels) if int(lbl) == left_cluster
#         ]
#         right_boxes = [
#             b for b, lbl in zip(sorted_boxes, labels) if int(lbl) == right_cluster
#         ]

#         def cluster_rows(boxes):
#             if not boxes:
#                 return []

#             boxes_sorted = sorted(boxes, key=lambda b: b["y_center"])

#             heights = []
#             for b in boxes_sorted:
#                 ys = [p[1] for p in b["poly"]]
#                 heights.append(max(ys) - min(ys))

#             if not heights:
#                 return boxes_sorted

#             avg_h = np.mean(heights)
#             tol = avg_h * 0.6

#             grouped = []
#             curr = [boxes_sorted[0]]
#             for b in boxes_sorted[1:]:
#                 if abs(b["y_center"] - curr[-1]["y_center"]) < tol:
#                     curr.append(b)
#                 else:
#                     grouped.append(curr)
#                     curr = [b]
#             grouped.append(curr)

#             flat = []
#             for row in grouped:
#                 row.sort(key=lambda x: x["x_min"])
#                 flat.extend(row)
#             return flat

#         ordered = cluster_rows(left_boxes) + cluster_rows(right_boxes)

#         return {
#             "raw_boxes": raw_data,
#             "sorted_boxes": sorted_boxes,
#             "ordered_sequence": ordered,
#             "total_boxes": len(raw_data),
#             "columns_detected": 2,
#         }


# # ---------------------------------------------------------
# # FACTORY: Build PaddleOCR pipeline + UnifiedOCRService
# # ---------------------------------------------------------
# def create_unified_service(
#     det_model_dir: str = DET_MODEL_DIR,
#     rec_model_dir: str = REC_MODEL_DIR,
#     use_gpu: bool = USE_GPU,
#     text_det_limit_side_len: int = 1200,
# ) -> UnifiedOCRService:
#     """
#     Initialize Paddle device, create a PaddleOCR pipeline and return UnifiedOCRService instance.
#     Call this from your worker or app startup. This mirrors your original startup behavior.
#     """
#     # set paddle device (try GPU, fallback to CPU)
#     try:
#         paddle.device.set_device("gpu" if use_gpu else "cpu")
#     except Exception:
#         paddle.device.set_device("cpu")

#     ocr_engine = PaddleOCR(
#         text_detection_model_dir=det_model_dir,
#         text_recognition_model_dir=rec_model_dir,
#         textline_orientation_model_dir=None,
#         use_doc_orientation_classify=False,
#         use_textline_orientation=False,
#         use_doc_unwarping=False,
#         lang="en",
#         text_det_limit_side_len=text_det_limit_side_len,
#     )

#     return UnifiedOCRService(ocr_engine)


# # ---------------------------------------------------------
# # Quick local test helper (not executed on import)
# # ---------------------------------------------------------
# if __name__ == "__main__":
#     # quick smoke test (requires model files + paddle installed)
#     print("Running quick unified_service smoke test (requires PaddleOCR models)...")
#     svc = create_unified_service()
#     test_img = Path("/mnt/data/28ee2389-cf64-461d-ae98-a6884b670ad6.png")  # your uploaded test image
#     if test_img.exists():
#         pil = Image.open(str(test_img)).convert("RGB")
#         pil_resized, scale = resize_if_needed(pil, MAX_IMAGE_SIDE)
#         np_img = np.array(pil_resized)
#         out = svc.process_image(np_img, n_columns=FORCE_N_COLUMNS)
#         print("Processed:", out.get("total_boxes"), "boxes")
#     else:
#         print(f"Test image not found at {test_img}. Place a test image there or change the path.")





# ocr_engine/unified_service.py
import sys
import os
import io
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageFont
import numpy as np
from sklearn.cluster import KMeans

# Paddle/PaddleOCR imports
import paddle
from paddleocr import PaddleOCR

# ---------------------------------------------------------
# CONFIGURATION (adjust paths if your repo layout differs)
# ---------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]  # repo_root/ocr_engine -> repo_root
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


def annotate_and_save_image_from_sequence(image_pil: Image.Image, sequence: List[Dict[str, Any]], out_path: str):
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

    with open(out_dir / "raw_boxes.json", "w", encoding="utf-8") as f:
        json.dump(results.get("raw_boxes", []), f, indent=2)

    with open(out_dir / "sorted_boxes.json", "w", encoding="utf-8") as f:
        json.dump(results.get("sorted_boxes", []), f, indent=2)

    with open(out_dir / "ordered_sequence.json", "w", encoding="utf-8") as f:
        json.dump(results.get("ordered_sequence", []), f, indent=2)


def annotate_image_bytes(image_pil: Image.Image, sequence: List[Dict[str, Any]]) -> bytes:
    """
    Draws polygons + index labels on image_pil for `sequence` and returns PNG bytes.
    Non-destructive: returns bytes so caller can stream or save if desired.
    """
    img = image_pil.convert("RGB")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None

    for i, b in enumerate(sequence):
        poly = b.get("poly", []) or []
        poly = poly.tolist() if isinstance(poly, np.ndarray) else poly
        xy = [(int(x), int(y)) for x, y in poly]

        if len(xy) >= 3:
            draw.polygon(xy, outline="red")
        if xy:
            x0, y0 = xy[0]
            # clamp y0-12 to >= 0 to avoid negative text origin
            draw.text((x0, max(0, y0 - 12)), str(i + 1), fill="blue", font=font)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.read()


# ---------------------------------------------------------
# UNIFIED OCR SERVICE
# ---------------------------------------------------------
class UnifiedOCRService:
    """
    Wrapper around a PaddleOCR pipeline. Expects PaddleOCR instance passed into constructor.
    Call `process_image(np_array, n_columns=2)` where `np_array` is a HxWxC numpy image (RGB).
    """

    def __init__(self, pipeline: PaddleOCR):
        self.ocr = pipeline

    def process_image(self, image_array: np.ndarray, n_columns: int = 2):
        # Run PaddleOCR pipeline (your original logic used `.predict(input=...)`)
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

        # Cluster into two columns by x_min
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

    # ---------------------------
    # Non-invasive wrappers (no logic change to process_image)
    # ---------------------------
    def process_bytes(
        self,
        image_bytes: bytes,
        n_columns: int = 2,
        annotate: bool = False,
        save_output: bool = False,
        out_prefix: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Accept raw image bytes (PNG/JPEG), run resize -> process_image -> optionally annotate.
        Returns a dict compatible with your existing outputs, plus:
          - annotated_image_bytes (if annotate=True)
          - scale (image scaling factor from resize)
        If save_output=True and out_prefix provided, will also write annotated/png and jsons to disk using your helpers.
        """
        try:
            pil = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        except Exception as e:
            return {"error": "invalid_image", "message": str(e)}

        pil_resized, scale = resize_if_needed(pil, MAX_IMAGE_SIDE)
        np_img = np.array(pil_resized)

        # call your core logic (unchanged)
        results = self.process_image(np_img, n_columns=n_columns)

        # attach scale info
        results["scale"] = float(scale)

        # produce annotated bytes if requested
        if annotate and results.get("ordered_sequence") is not None:
            try:
                annotated_bytes = annotate_image_bytes(pil_resized, results["ordered_sequence"])
                results["annotated_image_bytes"] = annotated_bytes
                # optional file saving
                if save_output and out_prefix:
                    ensure_dir(Path(out_prefix).parent)
                    annotated_path = out_prefix + "_annotated.png"
                    with open(annotated_path, "wb") as f:
                        f.write(annotated_bytes)
                    results["annotated_path"] = annotated_path

                    # save jsons
                    json_out_dir = out_prefix + "_jsons"
                    save_results_json(json_out_dir, results)
                    results["json_dir"] = json_out_dir
            except Exception as e:
                results["annotation_error"] = str(e)

        return results

    def debug_bytes(self, image_bytes: bytes, n_columns: int = 2) -> Dict[str, Any]:
        """
        Returns raw PaddleOCR predict output (for /ocr_debug use), plus timings.
        """
        out: Dict[str, Any] = {"raw_predict": None, "timings": {}, "error": None}
        try:
            pil = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        except Exception as e:
            out["error"] = f"invalid_image: {e}"
            return out

        pil_resized, scale = resize_if_needed(pil, MAX_IMAGE_SIDE)
        np_img = np.array(pil_resized)

        t0 = time.time()
        raw = self.ocr.predict(input=np_img)
        t1 = time.time()

        out["raw_predict"] = raw
        out["timings"]["predict_ms"] = int((t1 - t0) * 1000)
        out["scale"] = float(scale)

        # Reuse your process_image to produce the lightweight summary (this does not call predict again)
        try:
            proc = self.process_image(np_img, n_columns=n_columns)
            out["processed_summary"] = {
                "total_boxes": proc.get("total_boxes"),
                "columns_detected": proc.get("columns_detected"),
            }
        except Exception as e:
            out["processed_summary_error"] = str(e)

        return out


# ---------------------------------------------------------
# FACTORY: Build PaddleOCR pipeline + UnifiedOCRService
# ---------------------------------------------------------
def create_unified_service(
    det_model_dir: str = DET_MODEL_DIR,
    rec_model_dir: str = REC_MODEL_DIR,
    use_gpu: bool = USE_GPU,
    text_det_limit_side_len: int = 1200,
) -> UnifiedOCRService:
    """
    Initialize Paddle device, create a PaddleOCR pipeline and return UnifiedOCRService instance.
    Call this from your worker or app startup. This mirrors your original startup behavior.
    """
    PROJECT_ROOT = Path(__file__).resolve().parents[1]  # repo_root/ocr_engine -> repo_root
    MODEL_ROOT = PROJECT_ROOT / "models" / "official_models" / "gpu"

    DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")
    REC_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_rec")
    # set paddle device (try GPU, fallback to CPU)
    try:
        paddle.device.set_device("gpu" if use_gpu else "cpu")
    except Exception:
        paddle.device.set_device("cpu")
    print(f"Paddle device set to: {det_model_dir}")
    ocr_engine = PaddleOCR(
        text_detection_model_dir=DET_MODEL_DIR,
        text_recognition_model_dir=REC_MODEL_DIR,
        textline_orientation_model_dir=None,
        use_doc_orientation_classify=False,
        use_textline_orientation=False,
        use_doc_unwarping=False,
        lang="en",
        text_det_limit_side_len=text_det_limit_side_len,
    )

    return UnifiedOCRService(ocr_engine)


# ---------------------------------------------------------
# Quick local test helper (not executed on import)
# ---------------------------------------------------------
if __name__ == "__main__":
    # quick smoke test (requires model files + paddle installed)
    print("Running quick unified_service smoke test (requires PaddleOCR models)...")
    svc = create_unified_service(DET_MODEL_DIR, REC_MODEL_DIR, True)
    test_img = Path("/mnt/data/28ee2389-cf64-461d-ae98-a6884b670ad6.png")  # your uploaded test image
    if test_img.exists():
        pil = Image.open(str(test_img)).convert("RGB")
        pil_resized, scale = resize_if_needed(pil, MAX_IMAGE_SIDE)
        np_img = np.array(pil_resized)
        out = svc.process_image(np_img, n_columns=FORCE_N_COLUMNS)
        print("Processed:", out.get("total_boxes"), "boxes")
    else:
        print(f"Test image not found at {test_img}. Place a test image there or change the path.")
