# import sys
# import os
# import io
# import json
# import time
# from pathlib import Path
# from typing import Any, Dict, List

# # add your local PaddleOCR repo path (adjust)
# sys.path.append(
#     r"C:\Users\U6076861\OneDrive - Clarivate Analytics\Documents\proof\pr-bts-ocr-tool-python\software\PaddleOCR"
# )

# from fastapi import FastAPI, UploadFile, File, HTTPException, Form
# from fastapi.responses import JSONResponse
# from PIL import Image, ImageDraw, ImageFont
# import numpy as np
# from sklearn.cluster import KMeans

# from paddleocr import PaddleOCR
# PROJECT_ROOT = Path(__file__).parent
# MODEL_ROOT = PROJECT_ROOT / "models" / "official_models"

# # DEFAULT: mobile models (you said you are using mobile; adjust if needed)
# DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")        # <-- v5 server det (slow on CPU)
# REC_MODEL_DIR = str(MODEL_ROOT / "en_PP-OCRv5_mobile_rec") 
# ocr = PaddleOCR( use_doc_orientation_classify=False,
#         use_doc_unwarping=False,
#         use_angle_cls=False,
#         lang="en",
#         # use_gpu=USE_GPU,
#         det_limit_side_len=2200,)
# img = np.array(Image.open("face.jpg").convert("RGB"))
# t0 = time.time()
# res = ocr.predict(input=img)
# print("predict time:", time.time()-t0)
# print("result summary:", type(res), len(res) if isinstance(res, (list,tuple)) else "dict")



# # test_gpu_fast.py — use mobile models, GPU, warmup, measure second-run time
# import time, os
# from pathlib import Path
# import numpy as np
# from PIL import Image
# import sys
# import os
# import io
# import json
# import time

# sys.path.append(
#     r"C:\Users\U6076861\OneDrive - Clarivate Analytics\Documents\proof\pr-bts-ocr-tool-python\software\PaddleOCR"
# )
# import paddle

# # set device explicitly
# paddle.set_device("gpu:0")

# # UPDATE these to your local mobile model folders (absolute paths strongly preferred)
# PROJECT_ROOT = Path(__file__).parent
# MODEL_ROOT = PROJECT_ROOT / "models" / "official_models" / "gpu"

# # MAIN CHANGE: point to mobile det + mobile rec (NOT server_det)
# DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")        # <-- v5 server det (slow on CPU)
# REC_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_rec")    # <<--- change this to your mobile rec folder

# # Defensive check
# for p in (DET_MODEL_DIR, REC_MODEL_DIR):
#     if not Path(p).exists():
#         print("WARNING: model folder does not exist:", p)

# # Import after setting device
# from paddleocr import PaddleOCR

# # Instantiate pipeline — explicitly provide model dirs so it won't auto-load server/structure models
# ocr = PaddleOCR(
#     text_detection_model_dir=DET_MODEL_DIR,
#     text_recognition_model_dir=REC_MODEL_DIR,
#     textline_orientation_model_dir=None,
#     use_doc_orientation_classify=False,
#     use_textline_orientation=False,
#     use_doc_unwarping=False,
#     lang="en",
#     # use_gpu=True,
#     text_det_limit_side_len=1200,  # tune: 800..1600 -> smaller = faster
#     # rec=False  # keep recognition minimal if you prefer; set True if needed
# )

# img_path = "face.jpg"  # replace with your test image
# img = np.array(Image.open(img_path).convert("RGB"))

# print("Warmup predict (this may still include some kernel JIT/warm):")
# t0 = time.time()
# _ = ocr.predict(input=img)     # warmup
# print("warmup time: {:.3f}s".format(time.time() - t0))

# # small pause to allow any async init to finish
# time.sleep(0.3)

# print("Measured predict (do this after warmup):")
# t0 = time.time()
# res = ocr.predict(input=img)
# t1 = time.time() - t0
# print("predict time: {:.3f}s".format(t1))
# print("result summary:", type(res), len(res) if isinstance(res, (list, tuple)) else "dict")

import time, os
from pathlib import Path
import numpy as np
from PIL import Image
import sys
import os
import io
import json
import time

sys.path.append(
    r"C:\Users\U6076861\OneDrive - Clarivate Analytics\Documents\proof\pr-bts-ocr-tool-python\software\PaddleOCR"
)
# gpu_verify.py
import time, os, subprocess
import numpy as np
from pathlib import Path
from PIL import Image
import paddle

# ensure paddle uses GPU
print("paddle version:", paddle.__version__)
print("compiled_with_cuda:", paddle.device.is_compiled_with_cuda())
print("cuda device count:", paddle.device.cuda.device_count())
try:
    print("default device:", paddle.device.get_device())
except Exception as e:
    print("get_device() error:", e)

# helper to call nvidia-smi once
def nvidia_smi_snapshot():
    try:
        out = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.total,memory.used,utilization.gpu", "--format=csv,nounits,noheader"], universal_newlines=True)
        rows = [r.strip() for r in out.splitlines() if r.strip()]
        return rows
    except Exception as e:
        return [f"nvidia-smi error: {e}"]

print("nvidia-smi snapshot (before):", nvidia_smi_snapshot())

# set device explicitly
paddle.set_device("gpu:0")

# check memory allocated on device 0 (before model)
try:
    mem_before = paddle.device.cuda.memory_allocated(0)
    mem_reserved_before = paddle.device.cuda.memory_reserved(0)
    print("CUDA memory allocated (before):", mem_before)
    print("CUDA memory reserved  (before):", mem_reserved_before)
except Exception as e:
    print("cuda memory query error:", e)

# import and create pipeline (use your mobile model paths)
from paddleocr import PaddleOCR
PROJECT_ROOT = Path(__file__).parent
MODEL_ROOT = PROJECT_ROOT / "models" / "official_models" / "gpu"
# DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")        # <-- v5 server det (slow on CPU)
# REC_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_rec")    
TEXT_DET_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_det")         # update if needed
TEXT_REC_MODEL_DIR = str(MODEL_ROOT / "PP-OCRv5_server_rec")      # update if needed



print("Initializing PaddleOCR on GPU (this may take a few seconds)...")
t0 = time.time()
# ocr = PaddleOCR(
#     text_detection_model_dir=TEXT_DET_MODEL_DIR,
#     text_recognition_model_dir=TEXT_REC_MODEL_DIR,
#     use_textline_orientation=False,
#     lang="en",
#     use_gpu=True,
#     text_det_limit_side_len=1200,
#     rec=False
# )
ocr = PaddleOCR(
    text_detection_model_dir=TEXT_DET_MODEL_DIR,
    text_recognition_model_dir=TEXT_REC_MODEL_DIR,
    textline_orientation_model_dir=None,
    use_doc_orientation_classify=False,
    use_textline_orientation=False,
    use_doc_unwarping=False,
    lang="en",
    # use_gpu=True,
    text_det_limit_side_len=1200,  # tune: 800..1600 -> smaller = faster
    # rec=False  # keep recognition minimal if you prefer; set True if needed
)
print("init time:", time.time()-t0)
print("nvidia-smi after model load:", nvidia_smi_snapshot())

try:
    mem_after_init = paddle.device.cuda.memory_allocated(0)
    mem_reserved_after_init = paddle.device.cuda.memory_reserved(0)
    print("CUDA memory allocated (after init):", mem_after_init)
    print("CUDA memory reserved  (after init):", mem_reserved_after_init)
except Exception as e:
    print("cuda memory query after init error:", e)

# load image and warmup
img = np.array(Image.open("face.jpg").convert("RGB"))  # update path if needed
print("Running warmup predict...")
_ = ocr.predict(input=img)

print("nvidia-smi after warmup:", nvidia_smi_snapshot())
try:
    print("CUDA memory allocated (after warmup):", paddle.device.cuda.memory_allocated(0))
    print("CUDA memory reserved  (after warmup):", paddle.device.cuda.memory_reserved(0))
except Exception as e:
    print("cuda memory query after warmup error:", e)

# measured predict
t0 = time.time()
res = ocr.predict(input=img)
dur = time.time() - t0
print("Measured predict time (s):", dur)
print("nvidia-smi during/after predict:", nvidia_smi_snapshot())
try:
    print("CUDA memory allocated (after predict):", paddle.device.cuda.memory_allocated(0))
    print("CUDA memory reserved  (after predict):", paddle.device.cuda.memory_reserved(0))
except Exception as e:
    print("cuda memory query after predict error:", e)

print("result type:", type(res), "len:", len(res) if isinstance(res,(list,tuple)) else "dict")
