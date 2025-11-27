# File: ocr_engine/unified_local_ocr.py
import os
import sys
from typing import Any, Dict, List, Tuple
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import cv2
import json

# ---------- CONFIG: adjust these paths ----------
# set path to your local PaddleOCR repo (3.3.1 source)
LOCAL_PADDLEOCR_PATH = r"C:\Users\U6076861\OneDrive - Clarivate Analytics\Documents\proof\pr-bts-ocr-tool-python\software\PaddleOCR"   # <-- REPLACE with your local clone path

# model folders (extracted inference files)
MODEL_ROOT = os.path.join(os.getcwd(), "models")
DET_MODEL_DIR = os.path.join(MODEL_ROOT, "ocr_det/PP-OCRv3_mobile_det")
REC_MODEL_DIR = os.path.join(MODEL_ROOT, "ocr_rec/en_PP-OCRv3_mobile_rec")
PP_STRUCTURE_DIR = os.path.join(MODEL_ROOT, "pp_structure/PP-DocLayout_plus-L")

# test image in your environment
TEST_IMAGE = "/mnt/data/row_clustered_numbered.jpg"
# -------------------------------------------------

# make local PaddleOCR importable
if LOCAL_PADDLEOCR_PATH not in sys.path:
    sys.path.insert(0, LOCAL_PADDLEOCR_PATH)

try:
    from paddleocr import PaddleOCR, PPStructure
except Exception as e:
    raise RuntimeError("Failed to import PaddleOCR/PPStructure from your local PaddleOCR path. "
                       "Ensure LOCAL_PADDLEOCR_PATH points to your PaddleOCR clone.") from e

from sklearn.cluster import KMeans

class UnifiedLocalOCR:
    def __init__(self,
                 det_model_dir: str = DET_MODEL_DIR,
                 rec_model_dir: str = REC_MODEL_DIR,
                 pp_structure_dir: str = PP_STRUCTURE_DIR,
                 max_width: int = 1500,
                 force_columns: int = 2,
                 use_gpu: bool = False):
        self.det_model_dir = det_model_dir
        self.rec_model_dir = rec_model_dir
        self.pp_structure_dir = pp_structure_dir
        self.max_width = int(max_width)
        self.force_columns = int(force_columns)
        self.use_gpu = bool(use_gpu)

        # PaddleOCR (local)
        self.ocr = PaddleOCR(
            use_angle_cls=False,
            lang="en",
            det_model_dir=self.det_model_dir,
            rec_model_dir=self.rec_model_dir,
            cls_model_dir=None,
            det_limit_side_len=2200,
            det_limit_type="max",
            use_doc_unwarping=False,
            use_doc_orientation_classify=False,
            use_gpu=self.use_gpu,
        )

        # PP-Structure for layout detection (only layout -- detection model loaded from repo)
        # The PPStructure wrapper will use internal default models unless we pass local model dir via environment or API.
        # If PaddleOCR's PPStructure class supports specifying local model dir, pass it. Otherwise ensure PP-Structure files
        # are available under your PaddleOCR repo infer folder or use paddledet Detector for publaynet.
        self.layout_detector = PPStructure(layout=True, ocr=False, use_gpu=self.use_gpu)

    # ---------- helpers ----------
    def _load_and_resize(self, image_input: Any) -> Tuple[Image.Image, float]:
        if isinstance(image_input, str):
            orig = Image.open(image_input).convert("RGB")
        elif isinstance(image_input, Image.Image):
            orig = image_input
        else:
            orig = Image.fromarray(image_input).convert("RGB")
        w, h = orig.size
        if w <= self.max_width:
            return orig, 1.0
        scale = self.max_width / float(w)
        resized = orig.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
        return resized, scale

    def _rescale_poly(self, poly: List[List[float]], scale: float) -> List[List[float]]:
        if scale == 1.0:
            return poly
        return [[float(x) / scale, float(y) / scale] for x, y in poly]

    # mask tables/figures by painting a grey rectangle (works on numpy RGB)
    def _mask_regions(self, image_rgb: np.ndarray, layout_result: List[Dict], mask_types=("Table", "Figure")) -> np.ndarray:
        img = image_rgb.copy()
        for region in layout_result:
            rtype = region.get("type") or region.get("layout") or region.get("type_name")
            # normalize names
            if not rtype:
                continue
            if rtype in mask_types:
                bbox = region.get("bbox") or region.get("box") or region.get("bbox_xyxy")
                if bbox and len(bbox) >= 4:
                    x1, y1, x2, y2 = map(int, bbox[:4])
                    img[y1:y2, x1:x2] = 220  # gray
        return img

    # column + row clustering same as your earlier logic
    def _cluster_columns(self, boxes: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
        if len(boxes) < 2 or self.force_columns == 1:
            return boxes, []
        X = np.array([[b["x_min"]] for b in boxes])
        kmeans = KMeans(n_clusters=2, random_state=42, n_init=1)
        labels = kmeans.fit_predict(X)
        centers = sorted([(i, c[0]) for i, c in enumerate(kmeans.cluster_centers_)], key=lambda x: x[1])
        left_c, right_c = centers[0][0], centers[1][0]
        left = [b for b, lbl in zip(boxes, labels) if lbl == left_c]
        right = [b for b, lbl in zip(boxes, labels) if lbl == right_c]
        return left, right

    def _cluster_rows(self, boxes: List[Dict], row_tolerance_ratio: float = 0.6) -> List[Dict]:
        if not boxes:
            return []
        boxes = sorted(boxes, key=lambda b: b["y_center"])
        heights = []
        for b in boxes:
            ys = [p[1] for p in b.get("poly", [])] or []
            if ys:
                heights.append(max(ys) - min(ys))
        if not heights:
            return boxes
        avg_h = float(np.mean(heights))
        tol = avg_h * row_tolerance_ratio
        grouped, current = [], [boxes[0]]
        for b in boxes[1:]:
            if abs(b["y_center"] - current[-1]["y_center"]) < tol:
                current.append(b)
            else:
                grouped.append(current)
                current = [b]
        grouped.append(current)
        # sort left->right in each row
        out = []
        for r in grouped:
            r.sort(key=lambda x: x["x_min"])
            out.extend(r)
        return out

    # ---------- main pipeline ----------
    def process_full(self, image_path: str, mask_tables: bool = False) -> Dict[str, Any]:
        # load + resize (for speed)
        resized_pil, scale = self._load_and_resize(image_path)
        resized_np = np.array(resized_pil)  # RGB
        # 1) layout detection (PP-Structure)
        # PPStructure expects RGB numpy or PIL
        layout_res = self.layout_detector(resized_np)  # returns list of regions (type/bbox)
        # 2) optional masking (if requested)
        if mask_tables:
            masked_np = self._mask_regions(resized_np, layout_res, mask_types=("Table", "Figure"))
        else:
            masked_np = resized_np
        # 3) run OCR on masked (or original) resized image
        try:
            ocr_res = self.ocr.ocr(masked_np, cls=False)
        except TypeError:
            ocr_res = self.ocr.ocr(masked_np)
        # ocr_res structure: [ [ [poly], (text, score) ], ... ] usually under ocr_res[0]
        if not ocr_res or not ocr_res[0]:
            return {"raw_boxes": [], "sorted_boxes": [], "ordered_sequence": [], "total_boxes": 0, "columns_detected": 0}

        raw_resized = []
        for idx, (poly, text_info) in enumerate(ocr_res[0]):
            text = text_info[0] if isinstance(text_info, (list, tuple)) and len(text_info) > 0 else text_info
            xs = [p[0] for p in poly]
            ys = [p[1] for p in poly]
            raw_resized.append({
                "id": idx + 1,
                "text": text,
                "x_min": float(min(xs)),
                "y_center": float(np.mean(ys)),
                "poly": [[float(x), float(y)] for x, y in poly]
            })
        # rescale polygons back to original coordinates
        raw_boxes = []
        for b in raw_resized:
            poly_orig = self._rescale_poly(b["poly"], scale)
            xs = [p[0] for p in poly_orig]
            ys = [p[1] for p in poly_orig]
            raw_boxes.append({
                "id": b["id"],
                "text": b["text"],
                "x_min": float(min(xs)) if xs else 0.0,
                "y_center": float(np.mean(ys)) if ys else 0.0,
                "poly": poly_orig
            })

        # ordering + clustering
        sorted_boxes = sorted(raw_boxes, key=lambda b: (b["y_center"], b["x_min"]))
        left, right = self._cluster_columns(sorted_boxes)
        left_sorted = self._cluster_rows(left)
        right_sorted = self._cluster_rows(right)
        ordered_sequence = left_sorted + right_sorted
        columns_detected = 1 if not right else 2

        return {
            "raw_boxes": raw_boxes,
            "sorted_boxes": sorted_boxes,
            "ordered_sequence": ordered_sequence,
            "total_boxes": len(raw_boxes),
            "columns_detected": columns_detected,
            "layout": layout_res  # layout result from PP-Structure on resized image (useful for debugging)
        }

    # annotate and save on original image (polygons must be original coords)
    def annotate_and_save(self, orig_image_path: str, sequence: List[Dict], out_path: str) -> str:
        img = Image.open(orig_image_path).convert("RGB")
        draw = ImageDraw.Draw(img)
        font = ImageFont.load_default()
        for i, b in enumerate(sequence):
            poly = b.get("poly", [])
            xy = [(int(round(x)), int(round(y))) for x, y in poly]
            if len(xy) >= 3:
                draw.polygon(xy, outline="red")
            if xy:
                x0, y0 = xy[0]
                draw.text((x0, max(0, y0 - 12)), str(i + 1), fill="blue", font=font)
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        img.save(out_path)
        return out_path

# -------------------------
# quick run example
# -------------------------
if __name__ == "__main__":
    # replace LOCAL_PADDLEOCR_PATH top of file and ensure models exist
    engine = UnifiedLocalOCR(use_gpu=False)
    res = engine.process_full(TEST_IMAGE, mask_tables=False)  # set True to grey-out tables/figures
    print("total_boxes:", res["total_boxes"], "columns:", res["columns_detected"])
    out = engine.annotate_and_save(TEST_IMAGE, res["ordered_sequence"], "unified_out/annotated.jpg")
    print("wrote:", out)
    # write JSON
    with open("unified_out/result.json", "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
