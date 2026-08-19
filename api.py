from pathlib import Path
import shutil

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from main import INPUT_DIR, process_pdf


app = FastAPI(
    title="Pramaan AI OCR API"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


def safe_pdf_filename(filename):

    name = Path(filename or "").name

    if not name.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF file."
        )

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file must have a filename."
        )

    return name


@app.get("/")
def home():

    return {
        "message": "Pramaan AI OCR backend is running"
    }


@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):

    filename = safe_pdf_filename(file.filename)

    if file.content_type not in (
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream"
    ):
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF file."
        )

    pdf_path = INPUT_DIR / filename

    with open(pdf_path, "wb") as saved_file:
        shutil.copyfileobj(file.file, saved_file)

    with open(pdf_path, "rb") as saved_file:
        if saved_file.read(4) != b"%PDF":
            pdf_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is not a valid PDF."
            )

    try:
        text_path = await run_in_threadpool(
            process_pdf,
            pdf_path
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"OCR processing failed: {exc}"
        ) from exc

    return {
        "success": True,
        "filename": filename,
        "text_file": Path(text_path).name
    }
