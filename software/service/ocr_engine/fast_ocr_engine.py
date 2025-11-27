import numpy as np
from paddleocr import PaddleOCR
from PIL import Image
from sklearn.cluster import KMeans

class FastOCREngine:
    def __init__(self, det, rec, cls=None, use_gpu=False):
        self.ocr = PaddleOCR(
            det_model_dir=det,
            rec_model_dir=rec,
            cls_model_dir=cls,
            lang="en",
            use_gpu=use_gpu,
            use_angle_cls=False,
            det_limit_side_len=2200,
            det_limit_type="max",
        )

    def process(self, image_path):
        image = np.array(Image.open(image_path).convert("RGB"))
        result = self.ocr.ocr(image, cls=False)

        boxes = []
        for idx, (poly, textinfo) in enumerate(result[0]):
            text = textinfo[0]
            xs = [p[0] for p in poly]
            ys = [p[1] for p in poly]
            boxes.append({
                "id": idx+1,
                "text": text,
                "x_min": float(min(xs)),
                "y_center": float(np.mean(ys)),
                "poly": [[float(x), float(y)] for x, y in poly]
            })

        boxes_sorted = sorted(boxes, key=lambda b: (b["y_center"], b["x_min"]))

        return {
            "raw_boxes": boxes,
            "sorted_boxes": boxes_sorted,
            "total_boxes": len(boxes)
        }
