from fastapi import  UploadFile, File, HTTPException, Form
from typing import Optional
import uuid
from config.settings import get_settings
from utils.ocr_db import SessionLocal
from utils.s3 import S3Client
from utils.ocr_db import SessionLocal, Job, JobStatus
from fastapi.responses import JSONResponse
from pathlib import Path

class UploadHandler:

    def __init__(self):
        self.s3_client = S3Client()

        
    def _safe_filename(self, name: str) -> str:
        """
        Return a sanitized filename (strip path parts, keep only name).
        We avoid additional sanitization here (like unicode or length checks)
        but you can extend this function if needed.
        """
        return Path(name).name


    async def upload_handler(self, file: UploadFile = File(...),annotate: Optional[bool] = Form(False)):
        filename = file.filename or ""
        safe_name = self._safe_filename(filename)
        lower = safe_name.lower()
        is_pdf = lower.endswith(".pdf")
        is_image = file.content_type.startswith("image/") or lower.endswith((".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".gif"))

        if not (is_pdf or is_image):
            raise HTTPException(status_code=400, detail="Only PDF or image files accepted")

        # Create job and job folder
        job_id = str(uuid.uuid4())
        job_dir = f"input/{filename}_{job_id}"

        #Upload file to S3
        self.s3_client.upload_file(job_dir, await file.read())

        # Create DB job entry (pending)
        db = SessionLocal()
        try:
            job = Job(
                job_id=job_id,
                status=JobStatus.PENDING,
                input_path=str(job_dir),
                output_path="",
                annotate=bool(annotate),
            )
            db.add(job)
            db.commit()
        finally:
            db.close()

        # Return 202 Accepted with Location header to poll job status
        headers = {"Location": f"/v2/ocr/job/{job_id}"}
        return JSONResponse({"job_id": job_id}, status_code=202, headers=headers)