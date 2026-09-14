import json
import os
import re
import shutil
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from main import INPUT_DIR, OUTPUT_DIR, process_pdf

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


def _parse_gemini_json_text(raw_text: str):
    cleaned = (raw_text or "").strip()

    if not cleaned:
        raise ValueError("Gemini returned an empty response.")

    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if match:
        cleaned = match.group(1)

    cleaned = cleaned.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
    if cleaned.lower().startswith("json"):
        cleaned = cleaned[4:].lstrip()

    return json.loads(cleaned)


def _coerce_list(value):
    if isinstance(value, list):
        return value
    if value is None:
        return []
    return [str(value)]


def _normalize_analysis(payload):
    if not isinstance(payload, dict):
        raise ValueError("Gemini response is not valid JSON.")

    normalized = {
        "summary": str(payload.get("summary") or "No summary was generated."),
        "risk_score": payload.get("risk_score", 0),
        "risk_level": str(payload.get("risk_level") or "Medium"),
        "risks": _coerce_list(payload.get("risks")),
        "obligations": _coerce_list(payload.get("obligations")),
        "important_clauses": _coerce_list(payload.get("important_clauses")),
        "financial_risks": _coerce_list(payload.get("financial_risks")),
        "termination_risks": _coerce_list(payload.get("termination_risks")),
        "liability_risks": _coerce_list(payload.get("liability_risks")),
        "key_deadlines": _coerce_list(payload.get("key_deadlines")),
    }

    try:
        normalized["risk_score"] = int(float(normalized["risk_score"]))
    except (TypeError, ValueError):
        normalized["risk_score"] = 0

    normalized["risk_score"] = max(0, min(100, normalized["risk_score"]))
    return normalized


def _get_gemini_model():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY is not configured. Add it to the .env file.",
        )

    try:
        import google.generativeai as genai
    except ImportError as exc:
        raise HTTPException(
            status_code=500,
            detail="The Gemini SDK is missing. Install google-generativeai in the project environment.",
        ) from exc

    genai.configure(api_key=api_key)
    return genai.GenerativeModel("gemini-2.5-flash")


def analyze_contract_text(contract_text: str):
    if not contract_text or not contract_text.strip():
        raise ValueError("OCR produced no usable text for contract analysis.")

    model = _get_gemini_model()
    prompt = (
        "You are reviewing a legal contract. Analyze the contract text below and return ONLY valid JSON with these exact keys: "
        "summary, risk_score, risk_level, risks, obligations, important_clauses, financial_risks, termination_risks, liability_risks, key_deadlines. "
        "The summary should be plain language. risk_score must be an integer from 0 to 100. risk_level must be one of Low, Medium, or High. "
        "For each list, output strings only. Keep the response concise but useful. Contract text:\n\n"
        f"{contract_text[:25000]}"
    )

    response = model.generate_content(prompt)
    raw_text = getattr(response, "text", "") or str(response)
    parsed = _parse_gemini_json_text(raw_text)
    return _normalize_analysis(parsed)


def answer_contract_question(question: str, contract_text: str):
    if not question or not question.strip():
        raise ValueError("A valid question is required.")

    if not contract_text or not contract_text.strip():
        raise ValueError("No contract text is available to answer questions.")

    model = _get_gemini_model()
    prompt = (
        "Answer using only the contract text below. If the information is not present in the contract, say clearly that the contract does not specify it and do not guess. "
        "Keep the answer brief, practical, and grounded in the text. Contract text:\n\n"
        f"{contract_text[:25000]}\n\nQuestion: {question}"
    )

    response = model.generate_content(prompt)
    return getattr(response, "text", "") or str(response)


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
        text_path = await run_in_threadpool(process_pdf, pdf_path)
        text_path = Path(text_path)

        if not text_path.exists():
            raise FileNotFoundError("OCR did not create a text file.")

        contract_text = text_path.read_text(encoding="utf-8", errors="replace")
        if not contract_text.strip():
            raise ValueError("OCR produced no readable text.")

        analysis = await run_in_threadpool(analyze_contract_text, contract_text)

        CURRENT_CONTRACT["filename"] = filename
        CURRENT_CONTRACT["text_path"] = str(text_path)
        CURRENT_CONTRACT["text"] = contract_text

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"OCR processing failed: {exc}",
        ) from exc

    response = {
        "success": True,
        "filename": filename,
        "text_file": text_path.name,
    }
    response.update(analysis)
    return response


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

    contract_text = CURRENT_CONTRACT.get("text") or ""
    if not contract_text.strip():
        raise HTTPException(
            status_code=400,
            detail="Please upload and analyze a contract before asking a question.",
        )

    try:
        answer = await run_in_threadpool(answer_contract_question, question, contract_text)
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

