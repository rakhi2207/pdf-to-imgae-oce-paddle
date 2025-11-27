# # routes/ocr_jobs.py
# import uuid
# import shutil
# from fastapi import APIRouter, UploadFile, File, HTTPException
# from fastapi.responses import JSONResponse
# from pathlib import Path

# from utils.ocr_db import SessionLocal, init_db, Job, JobStatus

# # Use same /data/ocr/inputs path
# BASE_DIR = Path("/data/ocr")
# INPUT_ROOT = BASE_DIR / "inputs"
# INPUT_ROOT.mkdir(parents=True, exist_ok=True)

# router = APIRouter()

# # initialize DB when router imported (safe)
# init_db()

# @router.post("/upload")
# async def upload_file(file: UploadFile = File(...)):
#     # Accept PDF or image
#     if not (file.filename.lower().endswith(".pdf") or file.content_type.startswith("image/")):
#         raise HTTPException(status_code=400, detail="Only PDF or image files accepted")

#     job_id = str(uuid.uuid4())
#     job_dir = INPUT_ROOT / job_id
#     job_dir.mkdir(parents=True, exist_ok=True)

#     file_path = job_dir / file.filename
#     # Save file to disk
#     with file_path.open("wb") as f:
#         shutil.copyfileobj(file.file, f)

#     # Create DB job entry (pending)
#     db = SessionLocal()
#     job = Job(job_id=job_id, status=JobStatus.PENDING, input_path=str(file_path), output_path="")
#     db.add(job)
#     db.commit()
#     db.close()

#     return JSONResponse({"job_id": job_id})

# @router.get("/job/{job_id}")
# def get_job(job_id: str):
#     db = SessionLocal()
#     job = db.query(Job).filter(Job.job_id == job_id).one_or_none()
#     db.close()
#     if not job:
#         raise HTTPException(status_code=404, detail="job not found")
#     return {"job_id": job.job_id, "status": job.status.value, "output_path": job.output_path}



# routes/ocr_jobs.py
import os
import uuid
import shutil
from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from fastapi.responses import JSONResponse, FileResponse
from pathlib import Path
from typing import Optional

from utils.ocr_db import SessionLocal, init_db, Job, JobStatus

router = APIRouter()

# Configurable base dir (use env OCR_BASE_DIR or default to repo_root/data/ocr)
BASE_DIR = Path(os.getenv("OCR_BASE_DIR", Path(__file__).resolve().parents[2] / "data" / "ocr"))
INPUT_ROOT = BASE_DIR / "inputs"
OUTPUT_ROOT = BASE_DIR / "outputs"
INPUT_ROOT.mkdir(parents=True, exist_ok=True)
OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

# initialize DB when router imported (safe for Phase-1)
init_db()


def _safe_filename(name: str) -> str:
    """
    Return a sanitized filename (strip path parts, keep only name).
    We avoid additional sanitization here (like unicode or length checks)
    but you can extend this function if needed.
    """
    return Path(name).name


@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    annotate: Optional[bool] = Form(False),
):
    """
    Upload a PDF or image and create an asynchronous OCR job.
    - annotate: optional form boolean flag; when true worker will produce annotated pages.
    Returns 202 Accepted and Location header pointing to job status endpoint.
    """
    # Basic validation: accept PDF or images by extension or content-type
    filename = file.filename or ""
    safe_name = _safe_filename(filename)
    lower = safe_name.lower()
    is_pdf = lower.endswith(".pdf")
    is_image = file.content_type.startswith("image/") or lower.endswith((".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".gif"))

    if not (is_pdf or is_image):
        raise HTTPException(status_code=400, detail="Only PDF or image files accepted")

    # Create job and job folder
    job_id = str(uuid.uuid4())
    job_dir = INPUT_ROOT / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Save the uploaded file with a safe name inside the job folder
    # We keep original extension but canonicalize the name to avoid path traversal
    file_path = job_dir / safe_name
    try:
        with file_path.open("wb") as f:
            shutil.copyfileobj(file.file, f)
    finally:
        # close the upload file to free resources
        await file.close()

    # Create DB job entry (pending)
    db = SessionLocal()
    try:
        job = Job(
            job_id=job_id,
            status=JobStatus.PENDING,
            input_path=str(file_path),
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


@router.get("/job/{job_id}")
def get_job(job_id: str):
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


@router.get("/result/{job_id}")
def get_result(job_id: str):
    """
    Serve the final result.json for a completed job if available.
    Falls back to 404 if not present.
    """
    output_dir = OUTPUT_ROOT / job_id
    result_file = output_dir / "result.json"
    if not result_file.exists():
        raise HTTPException(status_code=404, detail="result not found")

    # Return the JSON file as file download (client can fetch and parse)
    return FileResponse(path=str(result_file), filename="result.json", media_type="application/json")
