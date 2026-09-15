import shutil
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from gemini_service import analyze_contract, ask_contract_question
from main import INPUT_DIR, process_pdf

load_dotenv()

app = FastAPI(
    title="Pramaan AI OCR API"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CURRENT_CONTRACT = {
    "filename": None,
    "text_path": None,
    "text": "",
    "analysis": None,
}


def safe_pdf_filename(filename):
    name = Path(filename or "").name

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file must have a filename.",
        )

    if not name.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF file.",
        )

    return name


@app.get("/")
def home():
    return {
        "message": "Pramaan AI OCR backend is running",
    }


@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    filename = safe_pdf_filename(file.filename)

    if file.content_type not in (
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
    ):
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF file.",
        )

    pdf_path = INPUT_DIR / filename

    with open(pdf_path, "wb") as saved_file:
        shutil.copyfileobj(file.file, saved_file)

    with open(pdf_path, "rb") as saved_file:
        if saved_file.read(4) != b"%PDF":
            pdf_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is not a valid PDF.",
            )

    try:
        process_result = await run_in_threadpool(process_pdf, pdf_path)
        if isinstance(process_result, tuple):
            text_path = process_result[0]
        else:
            text_path = process_result

        text_path = Path(text_path)

        if not text_path.exists():
            raise FileNotFoundError("OCR did not create a text file.")

        print("OCR text file:", text_path)

        contract_text = text_path.read_text(encoding="utf-8", errors="replace")
        if not contract_text.strip():
            raise ValueError("OCR produced no readable text.")

        print("Gemini analysis generated/loaded")
        analysis = await run_in_threadpool(analyze_contract, str(text_path))

        CURRENT_CONTRACT["filename"] = filename
        CURRENT_CONTRACT["text_path"] = str(text_path)
        CURRENT_CONTRACT["text"] = contract_text
        CURRENT_CONTRACT["analysis"] = analysis

        print("Returning analysis to frontend")

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"OCR processing failed: {exc}",
        ) from exc

    return {
        "success": True,
        "message": "Contract analyzed successfully.",
        "filename": filename,
        "text_file": text_path.name,
        "analysis": analysis,
    }


class AskRequest(BaseModel):
    question: str


@app.post("/ask")
async def ask_question(payload: AskRequest):
    question = (payload.question or "").strip()
    if not question:
        raise HTTPException(
            status_code=400,
            detail="Please provide a question.",
        )

    text_path = CURRENT_CONTRACT.get("text_path")
    if not text_path:
        raise HTTPException(
            status_code=400,
            detail="Please upload and analyze a contract before asking a question.",
        )

    try:
        answer = await run_in_threadpool(
            ask_contract_question,
            text_path,
            question,
            CURRENT_CONTRACT.get("analysis"),
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Gemini question answering failed: {exc}",
        ) from exc

    return {
        "success": True,
        "answer": answer,
    }

