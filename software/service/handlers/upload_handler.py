import json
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
        job_dir = f"input/{job_id}_{filename}"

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
            
    def get_job_info(self, job_id: str):
        """
            Get job status. If job is DONE and has an output_path, includes a result_url to download.
        """
        db = SessionLocal()
        try:
            job = db.query(Job).filter(Job.job_id == job_id).one_or_none()
        finally:
            db.close()

        if not job:
            raise HTTPException(status_code=404, detail="job not found")

        result_url = None
        if job.output_path:
        # Provide a friendly result URL that points to the API result endpoint
            result_url = f"/v2/ocr/result/{job_id}"
        
        return {
            "job_id": job.job_id,
            "status": job.status.value,
            "output_path": job.output_path or None,
            "annotate": getattr(job, "annotate", False),
            "result_url": result_url,
        }
    
    async def getResultJsonFromS3(self, jobId: str):
        """Fetching Result json form s3"""
        try:
            jobData = self.get_job_info(jobId)

            if jobData["status"] != JobStatus.DONE.value or not jobData["output_path"]:
                raise HTTPException(status_code=400, detail="Job not completed or no output available")
            
            result_data = await self.s3_client.download_file(jobData["output_path"])
            if result_data is None:
                raise HTTPException(status_code=500, detail="Failed to download result from S3")

            result_json = json.loads(result_data.decode("utf-8"))

            return result_json
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error fetching result: {str(e)}")
<<<<<<< Updated upstream
            
=======
        
    def getWhiteOutFile(self, jobId: str, fig_type: FigTextType):
        """Fetching Whiteout file form s3"""
        try:
            jobData = self.get_job_info(jobId)

            if jobData["status"] != JobStatus.DONE.value or not jobData["output_path"] or jobData["extraction_type"] != fig_type:
                raise HTTPException(status_code=400, detail="Job not completed or no output available")

            result_data = self.s3_client.get_presigned_url(jobData["output_path"])
            if result_data is None:
                raise HTTPException(status_code=500, detail="Failed to download whiteout file from S3")

            return {"output_url": result_data}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error fetching whiteout file: {str(e)}")
        

    async def getFigTextZip(self, file: UploadFile = File(...), fig_type: FigTextType = Query(..., description="Select extraction type")):
        filename = file.filename or ""
        safe_name = self._safe_filename(filename)
        lower = safe_name.lower()
        is_pdf = lower.endswith(".pdf")
        is_image = file.content_type.startswith("image/") or lower.endswith((".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".gif"))

        if not (is_pdf or is_image):
            raise HTTPException(status_code=400, detail="Only PDF or image files accepted")
        

        # Create job and job folder
        job_id = str(uuid.uuid4())
        job_dir = f"input/different_extraction/{job_id}_{filename}"

        #Upload file to S3
        self.s3_client.upload_file(job_dir, await file.read())

        # Create DB job entry (pending)
        db = SessionLocal()
        try:
            job = Job(
                job_id=job_id,
                status=JobStatus.PENDING,
                extraction_type=fig_type,
                input_path=str(job_dir),
                output_path="",
            )
            db.add(job)
            db.commit()
        finally:
            db.close()

        # Return 202 Accepted with Location header to poll job status
        headers = {"Location": f"/v2/ocr/job/{job_id}"}
        return JSONResponse({"job_id": job_id}, status_code=202, headers=headers)
>>>>>>> Stashed changes
