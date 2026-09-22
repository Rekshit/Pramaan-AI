import os
import json
import hashlib
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

# ============================================================
# PRAMAAN AI - GEMINI SERVICE
# OCR TXT -> GEMINI -> STRUCTURED DOCUMENT ANALYSIS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
ANALYSIS_DIR = BASE_DIR / "analysis"
OUTPUT_DIR.mkdir(exist_ok=True)
ANALYSIS_DIR.mkdir(exist_ok=True)

load_dotenv()

primary_key = os.getenv("GEMINI_API_KEY", "").strip()
rotating_keys = [
    key.strip()
    for key in os.getenv("GEMINI_API_KEYS", "").split(",")
    if key.strip()
]

API_KEYS = []
for key in [primary_key] + rotating_keys:
    if key and key not in API_KEYS:
        API_KEYS.append(key)

if not API_KEYS:
    raise RuntimeError(
        "No Gemini API key found. Add GEMINI_API_KEY to .env or optionally GEMINI_API_KEYS=key1,key2,key3."
    )

MODEL_NAME = "gemini-3.6-flash"
_current_key_index = 0


def create_client(api_key):
    if not api_key:
        raise RuntimeError("Gemini API key is missing or empty.")
    return genai.Client(api_key=api_key)


def rotate_api_key():
    global _current_key_index
    if len(API_KEYS) <= 1:
        return False
    _current_key_index = (_current_key_index + 1) % len(API_KEYS)
    print(f"[GEMINI] Rotating to API key {_current_key_index + 1}/{len(API_KEYS)}")
    return True


def is_key_rotation_error(exc):
    message = str(exc).upper()
    if any(marker in message for marker in ("429", "RESOURCE_EXHAUSTED", "RATE_LIMIT", "QUOTA")):
        return True

    for attr in ("status_code", "code"):
        value = getattr(exc, attr, None)
        if value is not None:
            try:
                if int(value) == 429:
                    return True
            except (TypeError, ValueError):
                pass

    return False


def _is_temporary_service_error(exc):
    message = str(exc).upper()
    if any(marker in message for marker in ("503", "UNAVAILABLE", "HIGH DEMAND", "TEMPORARILY UNAVAILABLE")):
        return True

    for attr in ("status_code", "code"):
        value = getattr(exc, attr, None)
        if value is not None:
            try:
                if int(value) in (500, 502, 503, 504):
                    return True
            except (TypeError, ValueError):
                pass

    return False


def _build_thinking_config():
    try:
        return types.ThinkingConfig(thinking_budget=0)
    except Exception:
        return None


def _build_generate_config(**kwargs):
    config_kwargs = dict(kwargs)
    thinking_config = _build_thinking_config()
    if thinking_config is not None:
        config_kwargs["thinking_config"] = thinking_config

    try:
        return types.GenerateContentConfig(**config_kwargs)
    except TypeError:
        config_kwargs.pop("thinking_config", None)
        return types.GenerateContentConfig(**config_kwargs)


def _get_finish_reason(gemini_response):
    try:
        candidates = getattr(gemini_response, "candidates", None) or []
        if candidates:
            return getattr(candidates[0], "finish_reason", None)
    except Exception:
        pass
    return None


def _generate_with_key_rotation(contents, config, operation_name, max_service_attempts=3):
    if not API_KEYS:
        raise RuntimeError("All configured Gemini API keys are unavailable or exhausted.")

    last_error = None
    rotation_triggered = False

    while True:
        key_index = _current_key_index
        print(f"[GEMINI] {operation_name}: using API key {key_index + 1}/{len(API_KEYS)}")

        client = create_client(API_KEYS[key_index])
        try:
            for service_attempt in range(1, max_service_attempts + 1):
                try:
                    return client.models.generate_content(
                        model=MODEL_NAME,
                        contents=contents,
                        config=config,
                    )
                except Exception as exc:
                    last_error = exc
                    print(f"[GEMINI] {operation_name} API error: {type(exc).__name__}: {exc}")

                    if is_key_rotation_error(exc):
                        rotation_triggered = True
                        break

                    if _is_temporary_service_error(exc) and service_attempt < max_service_attempts:
                        wait_seconds = 2 * service_attempt
                        print(f"[GEMINI] {operation_name} temporary service error. Retrying in {wait_seconds}s...")
                        time.sleep(wait_seconds)
                        continue

                    raise
        finally:
            try:
                client.close()
            except Exception:
                pass

        if rotation_triggered:
            if len(API_KEYS) <= 1:
                raise RuntimeError(f"{operation_name} failed after trying all configured Gemini API keys.")
            rotate_api_key()
            rotation_triggered = False
            continue

        if last_error is not None:
            raise RuntimeError(f"{operation_name} failed: {last_error}")

        raise RuntimeError(f"{operation_name} failed without a usable Gemini response.")


RESULT_SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {
            "type": "string",
            "description": "Document category such as Loan Application, Court Summons, Legal Notice, Property/Land Record, Mortgage Document, Agreement, Financial Document, Government Document, or Other Official Document."
        },
        "summary": {
            "type": "string",
            "description": "Exactly 2-3 short sentences explaining the document and the most important concern."
        },
        "risk_score": {
            "type": "integer",
            "description": "Overall practical risk score from 0 to 100. 0-30 Low, 31-60 Medium, 61-100 High."
        },
        "risk_level": {
            "type": "string",
            "description": "Exactly one of: Low, Medium, High."
        },
        "risks": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Maximum 3 concise risk items."
        },
        "financial_risks": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Maximum 3 concise money-related concerns."
        },
        "important_clauses": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Maximum 3 important clauses or conditions."
        },
        "obligations": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Maximum 3 obligations or required actions."
        },
        "key_deadlines": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Maximum 3 dates or deadlines."
        },
        "recommended_questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "answer": {"type": "string"}
                },
                "required": ["question", "answer"]
            },
            "description": "Exactly 4 practical questions with short answers."
        }
    },
    "required": [
        "document_type",
        "summary",
        "risk_score",
        "risk_level",
        "risks",
        "financial_risks",
        "important_clauses",
        "obligations",
        "key_deadlines",
        "recommended_questions"
    ]
}


def calculate_file_hash(file_path):
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            sha256.update(chunk)
    return sha256.hexdigest()


def get_analysis_path(file_hash):
    return ANALYSIS_DIR / f"{file_hash}.json"


def _coerce_compatible_analysis(data):
    if not isinstance(data, dict):
        return None

    normalized = dict(data)

    required_fields = [
        "summary",
        "risk_score",
        "risk_level",
        "risks",
        "financial_risks",
        "important_clauses",
        "obligations",
        "key_deadlines",
        "recommended_questions",
    ]

    for field in required_fields:
        if field not in normalized:
            print(f"[GEMINI] Cached analysis rejected: missing '{field}'.")
            return None

    normalized.setdefault("document_type", "Other Official Document")
    normalized.setdefault("risk_level", "Low")

    if not isinstance(normalized.get("summary"), str) or not normalized["summary"].strip():
        print("[GEMINI] Cached analysis rejected: summary is missing or empty.")
        return None

    questions = normalized.get("recommended_questions")
    if not isinstance(questions, list):
        print("[GEMINI] Cached analysis rejected: recommended_questions is not a list.")
        return None

    try:
        score = int(normalized.get("risk_score", 0))
        if score < 0 or score > 100:
            print("[GEMINI] Cached analysis rejected: risk_score out of range.")
            return None
    except (TypeError, ValueError):
        print("[GEMINI] Cached analysis rejected: risk_score is not numeric.")
        return None

    for key in ("risks", "financial_risks", "important_clauses", "obligations", "key_deadlines"):
        if not isinstance(normalized.get(key), list):
            print(f"[GEMINI] Cached analysis rejected: '{key}' is not a list.")
            return None

    if not isinstance(normalized.get("document_type"), str):
        normalized["document_type"] = "Other Official Document"

    return normalized


def _is_valid_analysis(data):
    return _coerce_compatible_analysis(data) is not None


def load_cached_analysis(file_hash):
    analysis_path = get_analysis_path(file_hash)
    if not analysis_path.exists():
        return None

    try:
        with open(analysis_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception as exc:
        print(f"[GEMINI] Could not read cached analysis: {exc}")
        return None

    normalized = _coerce_compatible_analysis(data)
    if normalized is None:
        print(f"[GEMINI] Ignoring invalid cached analysis: {analysis_path}")
        return None

    if normalized != data:
        print(f"[GEMINI] Compatible older analysis format detected for: {analysis_path}")

    print("\nCached Gemini analysis found.")
    print(f"Cache file: {analysis_path}")
    print("No Gemini API call required.")
    return normalized


def save_analysis(file_hash, data):
    analysis_path = get_analysis_path(file_hash)
    if not _is_valid_analysis(data):
        raise RuntimeError("Gemini returned incomplete structured analysis.")

    with open(analysis_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=4, ensure_ascii=False)

    print("\nGemini analysis saved.")
    print(f"Saved to: {analysis_path}")


def _build_analysis_prompt(document_text):
    return f"""
You are Pramaan AI, a document intelligence assistant.

Analyze the supplied document and return compact structured JSON.
The document may be a loan application, loan agreement, court summons,
legal notice, property document, Jamabandi/land record, mortgage document,
agreement, financial document, government document, official notice,
certificate, or other legal/official document.

Use the actual document type, not "contract" unless the document is truly a contract.

RULES:
1. Use ONLY the supplied OCR document.
2. Never invent facts.
3. If a fact is absent, use exactly: "The document does not specify this."
4. Ignore obvious OCR noise only when the wording is clear.
5. Explain summons/notices as what the document requires without assuming guilt.
6. Distinguish sanctioned amount, repayment, interest, penalties, and conditions when the document is about a loan.
7. Distinguish ownership, mortgage, charge, lien, encumbrance, and restriction only when supported by the document.
8. Keep the response concise and reliable.

OUTPUT SCHEMA:
{{
  "document_type": "...",
  "summary": "2-3 sentences",
  "risk_score": 0,
  "risk_level": "Low",
  "risks": [],
  "financial_risks": [],
  "important_clauses": [],
  "obligations": [],
  "key_deadlines": [],
  "recommended_questions": [
    {{"question": "...", "answer": "..."}},
    {{"question": "...", "answer": "..."}},
    {{"question": "...", "answer": "..."}},
    {{"question": "...", "answer": "..."}}
  ]
}}

CONSTRAINTS:
- summary: 2-3 sentences.
- risks: maximum 3 items.
- financial_risks: maximum 3 items.
- important_clauses: maximum 3 items.
- obligations: maximum 3 items.
- key_deadlines: maximum 3 items.
- recommended_questions: EXACTLY 4.
- question: maximum 15 words.
- answer: maximum 30 words.
- risk_score: 0-100.
- risk_level: Low/Medium/High.

DOCUMENT:
{document_text}

Return ONLY valid JSON. Do not add text before or after JSON.
""".strip()


def _build_emergency_analysis_prompt(document_text):
    return f"""
Return ONLY valid JSON matching this schema:
{{
  "document_type": "...",
  "summary": "2 sentences",
  "risk_score": 0,
  "risk_level": "Low",
  "risks": [],
  "financial_risks": [],
  "important_clauses": [],
  "obligations": [],
  "key_deadlines": [],
  "recommended_questions": [
    {{"question": "...", "answer": "..."}},
    {{"question": "...", "answer": "..."}},
    {{"question": "...", "answer": "..."}},
    {{"question": "...", "answer": "..."}}
  ]
}}

Keep it compact. Use only supported facts from the document. No invented data.
If a fact is missing, use "The document does not specify this."
Do not exceed 3 items in each list. Exactly 4 recommended_questions.
Use short, concrete sentences.

DOCUMENT:
{document_text}

Return only JSON.
""".strip()


def _extract_json_text(raw_text):
    if raw_text is None:
        return ""

    text = str(raw_text).strip()
    if not text:
        return ""

    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].lstrip()
        text = text.strip()

    return text


def _parse_structured_response(raw_text):
    text = _extract_json_text(raw_text)
    if not text:
        raise ValueError("Gemini returned an empty response.")

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            candidate = text[start:end + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass
        raise


def _normalize_analysis_result(data):
    if not isinstance(data, dict):
        raise ValueError("Gemini structured result is not a JSON object.")

    normalized = dict(data)
    normalized["document_type"] = str(normalized.get("document_type") or "Other Official Document").strip() or "Other Official Document"
    normalized["summary"] = str(normalized.get("summary") or "").strip()

    try:
        risk_score = int(normalized.get("risk_score", 0))
    except (TypeError, ValueError):
        risk_score = 0
    normalized["risk_score"] = max(0, min(100, risk_score))

    if normalized["risk_score"] <= 30:
        normalized["risk_level"] = "Low"
    elif normalized["risk_score"] <= 60:
        normalized["risk_level"] = "Medium"
    else:
        normalized["risk_level"] = "High"

    for key in ("risks", "financial_risks", "important_clauses", "obligations", "key_deadlines"):
        values = normalized.get(key, []) or []
        if not isinstance(values, list):
            values = []
        normalized[key] = [str(item) for item in values[:3]]

    questions = normalized.get("recommended_questions", []) or []
    if not isinstance(questions, list):
        questions = []

    cleaned_questions = []
    for item in questions[:4]:
        if isinstance(item, dict):
            question = str(item.get("question", "")).strip()
            answer = str(item.get("answer", "")).strip()
            if question and answer:
                cleaned_questions.append({"question": question, "answer": answer})
    normalized["recommended_questions"] = cleaned_questions
    return normalized


def analyze_contract(text_file):
    text_file = Path(text_file)
    if not text_file.exists():
        raise FileNotFoundError(f"Contract text file not found: {text_file}")

    print("\n")
    print("=" * 70)
    print("PRAMAAN AI - GEMINI DOCUMENT ANALYSIS")
    print("=" * 70)
    print(f"Text file: {text_file.name}")

    file_hash = calculate_file_hash(text_file)
    print(f"Document hash: {file_hash}")

    cached_result = load_cached_analysis(file_hash)
    if cached_result is not None:
        print("Using previously generated Gemini result.")
        return cached_result

    with open(text_file, "r", encoding="utf-8") as handle:
        document_text = handle.read()

    document_text = "\n".join(
        line.strip()
        for line in document_text.splitlines()
        if line.strip()
    )

    if not document_text.strip():
        raise ValueError("OCR text file is empty. Gemini analysis cannot be performed.")

    print(f"Document text length: {len(document_text)} characters")

    initial_prompt = _build_analysis_prompt(document_text)
    print("\nSending document to Gemini...")
    print(f"Model: {MODEL_NAME}")

    try:
        response = _generate_with_key_rotation(
            contents=initial_prompt,
            config=_build_generate_config(
                response_mime_type="application/json",
                response_schema=RESULT_SCHEMA,
                temperature=0.15,
                max_output_tokens=2500,
            ),
            operation_name="DOCUMENT ANALYSIS",
        )
    except Exception as exc:
        raise RuntimeError(f"Gemini document analysis failed: {exc}") from exc

    response_text = (getattr(response, "text", "") or "").strip()
    finish_reason = _get_finish_reason(response)
    print(f"[GEMINI] DOCUMENT ANALYSIS finish reason: {finish_reason}")

    if not response_text:
        raise RuntimeError("Gemini returned an empty response.")

    retry_used = False
    try:
        result = _parse_structured_response(response_text)
    except (ValueError, json.JSONDecodeError) as exc:
        print("\nGemini returned invalid JSON or incomplete structured output.")
        print(response_text)

        if finish_reason is not None and "MAX_TOKENS" in str(finish_reason).upper():
            retry_used = True
            print("[GEMINI] MAX_TOKENS detected. Retrying once with a compact emergency prompt.")
            emergency_prompt = _build_emergency_analysis_prompt(document_text)
            try:
                retry_response = _generate_with_key_rotation(
                    contents=emergency_prompt,
                    config=_build_generate_config(
                        response_mime_type="application/json",
                        response_schema=RESULT_SCHEMA,
                        temperature=0.15,
                        max_output_tokens=1800,
                    ),
                    operation_name="DOCUMENT ANALYSIS EMERGENCY RETRY",
                )
                retry_text = (getattr(retry_response, "text", "") or "").strip()
                print(f"[GEMINI] DOCUMENT ANALYSIS EMERGENCY RETRY finish reason: {_get_finish_reason(retry_response)}")
                if not retry_text:
                    raise RuntimeError("Gemini returned an empty response.")
                result = _parse_structured_response(retry_text)
            except Exception as retry_exc:
                raise RuntimeError("Gemini returned incomplete structured analysis after emergency retry.") from retry_exc
        else:
            raise RuntimeError("Gemini returned incomplete structured analysis.") from exc

    result = _normalize_analysis_result(result)
    if not _is_valid_analysis(result):
        raise RuntimeError("Gemini returned incomplete structured analysis.")

    result["_metadata"] = {
        "file_hash": file_hash,
        "source_text_file": text_file.name,
        "model": MODEL_NAME,
        "retry_used": retry_used,
    }

    save_analysis(file_hash, result)

    print("\n")
    print("=" * 70)
    print("GEMINI ANALYSIS COMPLETED")
    print("=" * 70)

    return result


def _build_followup_prompt(document_text, analysis_text, question):
    return f"""
You are Pramaan AI answering a follow-up question about one specific document.

Use the original OCR document as the primary source.
Use the saved Pramaan AI analysis as supporting context.

Do not invent facts. If the answer is not supported, say:
"The document does not specify this."

Answer the user's question directly and naturally.
Do not return JSON, headings, chain-of-thought, or generic legal advice.
For regular questions, answer in 2-5 complete sentences and around 150 words or less.
For requests like "explain in detail" or "tell me this in more detail", answer in 4-8 complete sentences and under 200 words.
Do not stop mid-sentence.

PREVIOUS PRAMAAN AI ANALYSIS:
{analysis_text}

ORIGINAL OCR DOCUMENT:
{document_text}

USER QUESTION:
{question}

FINAL ANSWER:
""".strip()


def _looks_like_json(text):
    stripped = text.strip()
    if not stripped:
        return False
    return stripped.startswith("{") or stripped.startswith("[") or stripped.startswith('"')


def ask_contract_question(text_file, question, analysis=None):
    total_start = time.perf_counter()

    text_file = Path(text_file)
    if not text_file.exists():
        raise FileNotFoundError(f"Contract text file not found: {text_file}")

    question = question.strip()
    if not question:
        raise ValueError("Question cannot be empty.")

    print("\n")
    print("=" * 70)
    print("PRAMAAN AI - GEMINI FOLLOW-UP QUESTION")
    print("=" * 70)
    print(f"Document: {text_file.name}")
    print(f"Question: {question}")

    read_start = time.perf_counter()
    with open(text_file, "r", encoding="utf-8") as handle:
        document_text = handle.read()
    read_time = time.perf_counter() - read_start

    print(f"[ASK] OCR text loaded in {read_time:.3f}s (disk)")
    print(f"[ASK] OCR text length: {len(document_text):,} characters")

    if not document_text.strip():
        raise ValueError("Contract text is empty.")

    analysis_start = time.perf_counter()
    if analysis is None:
        file_hash = calculate_file_hash(text_file)
        analysis = load_cached_analysis(file_hash)
    if analysis is None:
        analysis = {}
    analysis_text = json.dumps(analysis, ensure_ascii=False, separators=(",", ":"))
    analysis_time = time.perf_counter() - analysis_start

    print("[ASK] Previous Gemini analysis loaded and WILL be sent.")
    print(f"[ASK] Analysis preparation: {analysis_time:.3f}s")
    print(f"[ASK] Analysis JSON size: {len(analysis_text):,} characters")

    prompt_start = time.perf_counter()
    prompt = _build_followup_prompt(document_text, analysis_text, question)
    prompt_time = time.perf_counter() - prompt_start

    print(f"[ASK] Prompt prepared in {prompt_time:.3f}s")
    print(f"[ASK] Total prompt size: {len(prompt):,} characters")
    print("[ASK] Previous analysis JSON: SENT")
    print("[ASK] OCR document: SENT")
    print("[ASK] Sending request to Gemini...")

    api_start = time.perf_counter()
    response = None
    last_error = None
    max_service_attempts = 3

    for attempt in range(1, max_service_attempts + 1):
        try:
            response = _generate_with_key_rotation(
                contents=prompt,
                config=_build_generate_config(
                    temperature=0.1,
                    max_output_tokens=1100,
                    response_mime_type="text/plain",
                ),
                operation_name=f"FOLLOW-UP ATTEMPT {attempt}",
            )
            break
        except Exception as exc:
            last_error = exc
            message = str(exc).upper()
            if ("503" in message or "UNAVAILABLE" in message or "HIGH DEMAND" in message) and attempt < max_service_attempts:
                wait_seconds = 2 * attempt
                print(f"[ASK] Gemini temporarily unavailable. Retrying in {wait_seconds}s...")
                time.sleep(wait_seconds)
                continue
            raise

    if response is None:
        raise RuntimeError(f"Gemini follow-up failed: {last_error}")

    api_time = time.perf_counter() - api_start
    finish_reason = _get_finish_reason(response)
    print(f"[ASK] Gemini finish reason: {finish_reason}")

    response_text = (getattr(response, "text", "") or "").strip()
    if not response_text:
        raise RuntimeError("Gemini returned an empty follow-up answer.")

    retry_used = False
    max_tokens_triggered = finish_reason is not None and "MAX_TOKENS" in str(finish_reason).upper()
    if max_tokens_triggered:
        retry_used = True
        print("[ASK] MAX_TOKENS received; requesting one concise completion retry...")

        retry_prompt = _build_followup_prompt(
            document_text,
            analysis_text,
            question + "\nComplete the answer naturally. Do not stop mid-sentence."
        )

        retry_start = time.perf_counter()
        retry_response = _generate_with_key_rotation(
            contents=retry_prompt,
            config=_build_generate_config(
                temperature=0.05,
                max_output_tokens=1100,
                response_mime_type="text/plain",
            ),
            operation_name="FOLLOW-UP COMPLETION RETRY",
        )
        retry_time = time.perf_counter() - retry_start
        api_time += retry_time

        retry_finish_reason = _get_finish_reason(retry_response)
        print(f"[ASK] Gemini completion retry finish reason: {retry_finish_reason}")

        retry_text = (getattr(retry_response, "text", "") or "").strip()
        if retry_text:
            response_text = retry_text

        if retry_finish_reason is not None and "MAX_TOKENS" in str(retry_finish_reason).upper():
            print("[ASK] Retry also reached MAX_TOKENS. Returning the best available text.")

    if _looks_like_json(response_text):
        raise RuntimeError("Gemini returned JSON instead of a natural-language follow-up answer.")

    if response_text and response_text[-1] not in ".!?\n" and len(response_text) > 120:
        if max_tokens_triggered:
            raise RuntimeError("Gemini follow-up response appears to have been cut off mid-sentence.")

    total_time = time.perf_counter() - total_start
    other_time = max(0.0, total_time - read_time - analysis_time - prompt_time - api_time)

    print("\n")
    print("-" * 70)
    print("FOLLOW-UP PERFORMANCE")
    print("-" * 70)
    print(f"OCR text read/cache : {read_time:.3f}s")
    print(f"Analysis preparation : {analysis_time:.3f}s")
    print(f"Prompt preparation   : {prompt_time:.3f}s")
    print(f"Gemini API           : {api_time:.3f}s")
    print(f"Other processing     : {other_time:.3f}s")
    print(f"TOTAL                : {total_time:.3f}s")
    print(f"Prompt size          : {len(prompt):,} characters")
    print(f"Analysis size        : {len(analysis_text):,} characters")
    print(f"Answer length        : {len(response_text)} characters")
    print("Previous analysis    : SENT")
    print("OCR document         : SENT")
    print(f"Completion retry     : {'YES' if retry_used else 'NO'}")
    print("-" * 70)
    print(f"[ASK] Answer preview: {response_text[:200]}")

    return response_text


def ask_document_question(text_file, question, analysis=None):
    return ask_contract_question(text_file, question, analysis)
