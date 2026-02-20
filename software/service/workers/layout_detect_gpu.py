import os
import json
from PIL import Image
import cv2
from pathlib import Path

import sys
# sys.path.append("/app/service/PaddleOCR")
sys.path.append(r"C:\pr-ec2-ocr-engine-model\software\service\PaddleOCR")
import paddle
from paddleocr import PPStructureV3


class LayoutDetectGPU:

    def __init__(self):
        self.OUTPUT_DIR   = Path("layout_output_table_formula-1")       
        self.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        print("Model loaded.\n")
        paddle.device.set_device("gpu")
        print("\nLoading PP-Structure layout model (GPU)…")

        model = PPStructureV3(
             text_detection_model_name="PP-OCRv5_server_det",
            use_doc_orientation_classify=False, # Use use_doc_orientation_classify to enable/disable document orientation classification model
            use_doc_unwarping=False,    # Use use_doc_unwarping to enable/disable document unwarping module
            use_textline_orientation=False, # Use use_textline_orientation to enable/disable textline orientation classification model
            device="gpu:0"
                    # GPU mode does NOT use MKLDNN
        )
        self.model = model

    
    def get_json_of_image(self, INPUT_IMAGE, job_id: str, json_index: int):
        print("Getting Json for image")
        output = self.model.predict(INPUT_IMAGE)
        output_path = os.path.join(self.OUTPUT_DIR, f"{job_id}")
        for test in output:
            path = os.path.join(output_path, f"page_{json_index:04d}.json")
            # res.print() # Print the structured prediction output
            test.save_to_json(save_path=path) ## Save the current image's structured result in JSON format
            # print("testing", test.to_dict())



