import os
import json
import hashlib
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types


# ============================================================
# PRAMAAN AI - GEMINI SERVICE
# OCR TXT -> GEMINI -> STRUCTURED CONTRACT ANALYSIS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

OUTPUT_DIR = BASE_DIR / "output"
ANALYSIS_DIR = BASE_DIR / "analysis"

OUTPUT_DIR.mkdir(exist_ok=True)
ANALYSIS_DIR.mkdir(exist_ok=True)


# ============================================================
# LOAD ENVIRONMENT VARIABLES
# ============================================================

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise RuntimeError(
        "GEMINI_API_KEY not found.\n"
        "Create a .env file and add:\n"
        "GEMINI_API_KEY=your_key"
    )


# ============================================================
# GEMINI CLIENT
# ============================================================

client = genai.Client(api_key=GEMINI_API_KEY)

MODEL_NAME = "gemini-2.5-flash"


# ============================================================
# STRUCTURED OUTPUT SCHEMA
# ============================================================

RESULT_SCHEMA = {
    "type": "object",

    "properties": {

        # ----------------------------------------------------
        # SUMMARY
        # ----------------------------------------------------

        "summary": {
            "type": "string",
            "description": (
                "A concise 2-3 sentence, user-focused summary. "
                "Explain what the user is agreeing to, the contract duration, "
                "and the most important concern if one exists."
            )
        },

        # ----------------------------------------------------
        # RISK SCORE
        # ----------------------------------------------------

        "risk_score": {
            "type": "integer",
            "description": (
                "Overall contract risk score from 0 to 100. "
                "0-30 Low, 31-60 Medium, 61-100 High."
            )
        },

        "risk_level": {
            "type": "string",
            "description": (
                "Must be exactly one of: Low, Medium, High."
            )
        },

        # ----------------------------------------------------
        # GENERAL RISKS
        # ----------------------------------------------------

        "risks": {
            "type": "array",
            "items": {
                "type": "string"
            },
            "description": (
                "Maximum 5 biggest overall risks. "
                "Do not repeat detailed financial, termination, "
                "or liability points unless they are especially important."
            )
        },

        # ----------------------------------------------------
        # OBLIGATIONS
        # ----------------------------------------------------

        "obligations": {
            "type": "array",
            "items": {
                "type": "string"
            },
            "description": (
                "Maximum 5 most important actions or responsibilities "
                "the user must perform under the contract."
            )
        },

        # ----------------------------------------------------
        # IMPORTANT CLAUSES
        # ----------------------------------------------------

        "important_clauses": {
            "type": "array",
            "items": {
                "type": "string"
            },
            "description": (
                "Maximum 5 clauses worth reading carefully. "
                "Mention section number when available. "
                "Do not duplicate the detailed risk sections."
            )
        },

        # ----------------------------------------------------
        # FINANCIAL RISKS
        # ----------------------------------------------------

        "financial_risks": {
            "type": "array",
            "items": {
                "type": "string"
            },
            "description": (
                "Maximum 4 financial concerns including fees, "
                "penalties, taxes, late charges, refunds, "
                "price increases or unexpected costs."
            )
        },

        # ----------------------------------------------------
        # TERMINATION
        # ----------------------------------------------------

        "termination_risks": {
            "type": "array",
            "items": {
                "type": "string"
            },
            "description": (
                "Maximum 4 concerns involving termination, "
                "cancellation, automatic renewal or post-termination duties."
            )
        },

        # ----------------------------------------------------
        # LIABILITY
        # ----------------------------------------------------

        "liability_risks": {
            "type": "array",
            "items": {
                "type": "string"
            },
            "description": (
                "Maximum 4 concerns involving liability caps, "
                "damages, indemnity, warranties or responsibility for losses."
            )
        },

        # ----------------------------------------------------
        # DEADLINES
        # ----------------------------------------------------

        "key_deadlines": {
            "type": "array",
            "items": {
                "type": "string"
            },
            "description": (
                "Maximum 5 important dates, deadlines, "
                "notice periods or time limits."
            )
        },

        # ----------------------------------------------------
        # QUESTIONS
        # ----------------------------------------------------

        "recommended_questions": {
            "type": "array",

            "items": {

                "type": "object",

                "properties": {

                    "question": {
                        "type": "string",
                        "description": (
                            "A natural question a normal user would ask. "
                            "Maximum 15 words."
                        )
                    },

                    "answer": {
                        "type": "string",
                        "description": (
                            "A direct answer based strictly on the contract. "
                            "Maximum 30 words."
                        )
                    }
                },

                "required": [
                    "question",
                    "answer"
                ]
            },

            "description": (
                "Exactly 5 practical questions with short answers."
            )
        }
    },

    "required": [
        "summary",
        "risk_score",
        "risk_level",
        "risks",
        "obligations",
        "important_clauses",
        "financial_risks",
        "termination_risks",
        "liability_risks",
        "key_deadlines",
        "recommended_questions"
    ]
}


# ============================================================
# FILE HASH
# ============================================================

def calculate_file_hash(file_path):
    """
    Creates SHA-256 hash of OCR text.

    Same contract text -> same hash
    Different contract -> different hash
    """

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as f:

        while True:

            chunk = f.read(1024 * 1024)

            if not chunk:
                break

            sha256.update(chunk)

    return sha256.hexdigest()


# ============================================================
# CACHE PATH
# ============================================================

def get_analysis_path(file_hash):

    return ANALYSIS_DIR / f"{file_hash}.json"


# ============================================================
# LOAD CACHED ANALYSIS
# ============================================================

def load_cached_analysis(file_hash):

    analysis_path = get_analysis_path(file_hash)

    if not analysis_path.exists():
        return None

    try:

        with open(
            analysis_path,
            "r",
            encoding="utf-8"
        ) as f:

            data = json.load(f)

        print("\nCached Gemini analysis found.")
        print(f"Cache file: {analysis_path}")
        print("No Gemini API call required.")

        return data

    except Exception as e:

        print(f"Could not read cached analysis: {e}")

        return None


# ============================================================
# SAVE ANALYSIS
# ============================================================

def save_analysis(file_hash, data):

    analysis_path = get_analysis_path(file_hash)

    with open(
        analysis_path,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            data,
            f,
            indent=4,
            ensure_ascii=False
        )

    print("\nGemini analysis saved.")
    print(f"Saved to: {analysis_path}")


# ============================================================
# CONTRACT ANALYSIS
# ============================================================

def analyze_contract(text_file):

    text_file = Path(text_file)

    if not text_file.exists():

        raise FileNotFoundError(
            f"Contract text file not found: {text_file}"
        )

    print("\n")
    print("=" * 70)
    print("PRAMAAN AI - GEMINI CONTRACT ANALYSIS")
    print("=" * 70)

    print(f"Text file: {text_file.name}")


    # ========================================================
    # HASH
    # ========================================================

    file_hash = calculate_file_hash(text_file)

    print(f"Contract hash: {file_hash}")


    # ========================================================
    # CACHE CHECK
    # ========================================================

    cached_result = load_cached_analysis(file_hash)

    if cached_result:

        print("Using previously generated Gemini result.")

        return cached_result


    # ========================================================
    # READ OCR TEXT
    # ========================================================

    print("\nReading OCR text...")

    with open(
        text_file,
        "r",
        encoding="utf-8"
    ) as f:

        contract_text = f.read()


    # Remove excessive blank lines
    contract_text = "\n".join(
        line.strip()
        for line in contract_text.splitlines()
        if line.strip()
    )


    if not contract_text.strip():

        raise ValueError(
            "OCR text file is empty. "
            "Gemini analysis cannot be performed."
        )


    print(
        f"Contract text length: "
        f"{len(contract_text)} characters"
    )


    # ========================================================
    # GEMINI PROMPT
    # ========================================================

    prompt = f"""
You are Pramaan AI, an AI-powered contract intelligence assistant.

Your task is to analyze the contract provided below and convert it
into a concise, clear and useful dashboard for a normal user.

The user may not have legal knowledge.

Your job is NOT to provide a legal opinion.

Your job is to identify what the contract says, what the user must do,
what could create risk, and what the user should pay attention to.

============================================================
CORE RULES
============================================================

1. Analyze ONLY the contract text provided.

2. NEVER invent facts.

3. NEVER assume a clause exists if it is not present.

4. Do not use general legal knowledge as a substitute for missing
   contract information.

5. If the contract does not provide enough information, say:
   "The contract does not specify this."

6. Use simple language.

7. Be concise.

8. Think about the ENTIRE contract before producing the result.

9. Prioritize information that could materially affect the user.

10. Do not repeat the same fact unnecessarily across sections.

11. Every section must have a different purpose.

12. Use exact contract facts whenever available.

13. Preserve exact amounts, percentages, dates, durations,
    notice periods and section numbers.

14. Do not exaggerate risks.

15. Do not label a normal contractual obligation as a risk
    unless there is something potentially unfavorable about it.

============================================================
SECTION PURPOSES
============================================================

SUMMARY:
Explain:
- What the user is agreeing to.
- The basic duration or purpose.
- The biggest concern, if one exists.

Do not waste space repeating company names or generic contract details.

RISKS:
Show the 5 biggest overall concerns.

These should answer:
"What could go wrong for the user?"

Do not simply repeat every financial or termination clause.

OBLIGATIONS:
Show what the user must actually do.

Examples:
- Pay fees.
- Provide information.
- Give notice.
- Meet deadlines.
- Maintain compliance.

IMPORTANT CLAUSES:
Show clauses the user should read carefully.

Each item should contain:
Clause name + section number when available + why it matters.

FINANCIAL RISKS:
Focus ONLY on money.

Examples:
- Fees
- Taxes
- Penalties
- Late charges
- Additional costs
- Refund restrictions
- Price increases
- Payment obligations

TERMINATION RISKS:
Focus ONLY on:
- Cancellation
- Termination
- Automatic renewal
- Notice periods
- Post-termination obligations

LIABILITY RISKS:
Focus ONLY on:
- Liability caps
- Damages exclusions
- Indemnity
- Warranties
- Responsibility for losses
- Third-party claims

KEY DEADLINES:
Focus ONLY on dates and time limits.

Include:
- Effective dates
- Payment deadlines
- Notice periods
- Acceptance periods
- Renewal deadlines
- Other important time limits

============================================================
OUTPUT LENGTH
============================================================

SUMMARY:
Exactly 2-3 short sentences.

RISKS:
Maximum 5 items.

OBLIGATIONS:
Maximum 5 items.

IMPORTANT CLAUSES:
Maximum 5 items.

FINANCIAL RISKS:
Maximum 4 items.

TERMINATION RISKS:
Maximum 4 items.

LIABILITY RISKS:
Maximum 4 items.

KEY DEADLINES:
Maximum 5 items.

Each list item should normally be ONE short sentence.

Avoid paragraphs inside list items.

============================================================
RISK SCORE
============================================================

Give one overall score from 0 to 100.

0-30 = Low
31-60 = Medium
61-100 = High

The score must reflect the actual contract risk.

Consider factors such as:

- Financial exposure
- Automatic renewal
- Difficult termination
- Long notice periods
- Liability imbalance
- Low liability caps
- Broad indemnification
- Significant penalties
- One-sided obligations
- Unclear or missing protections
- Significant user responsibilities
- Unfavorable payment conditions

Do NOT increase the score simply because the contract is long.

Do NOT decrease the score simply because the contract looks professional.

The score must be consistent with the risks identified.

============================================================
RECOMMENDED QUESTIONS
============================================================

Generate EXACTLY 5 questions.

These questions should feel like questions a NORMAL USER would
actually type into an AI assistant.

Good examples:

"What happens if I cancel early?"

"Can the contract renew automatically?"

"How much do I have to pay?"

"Can the provider increase the fees?"

"What happens if something goes wrong?"

Avoid overly formal questions.

BAD:
"Can the limitation of liability be renegotiated to provide
additional protection against significant provider errors?"

GOOD:
"Can the liability cap be negotiated?"

QUESTION RULES:

- Exactly 5 questions.
- Maximum 15 words each.
- Prefer 8-12 words.
- Natural conversational wording.
- Directly relevant to this contract.
- No complicated legal wording.

Each question MUST have an answer.

ANSWER RULES:

- Maximum 30 words.
- Prefer 15-25 words.
- Direct and specific.
- Based ONLY on the contract.
- Mention exact amounts, dates or sections when useful.
- Do not say "check the contract" if the answer is available.
- If information is unavailable, say:
  "The contract does not specify this."

============================================================
DUPLICATION CONTROL
============================================================

Avoid repeating the same fact in several sections.

For example:

If automatic renewal is the main termination issue:

RISKS:
Mention the risk briefly.

TERMINATION:
Explain the actual renewal rule and notice period.

KEY DEADLINES:
Give the exact 90-day deadline.

IMPORTANT CLAUSES:
Identify the renewal clause.

Do NOT copy the exact same sentence into all four sections.

============================================================
FINANCIAL CALCULATIONS
============================================================

If the contract provides enough information to calculate a total,
calculate it carefully.

Example:

Implementation fee = INR 2,40,000
Monthly fee = INR 35,000
12 months = INR 4,20,000
Total = INR 6,60,000

Never invent missing taxes, discounts or charges.

If taxes are unspecified, say "plus applicable taxes" rather than
calculating them.

============================================================
OCR TEXT HANDLING
============================================================

The contract text may come from OCR.

Therefore:

- Ignore obvious OCR noise where the intended wording is clear.
- Do not invent missing words.
- Preserve important numbers carefully.
- Be especially careful with:
  - Dates
  - Amounts
  - Percentages
  - Section numbers
  - Notice periods
  - Contract durations

If an important number is unclear because of OCR,
do not confidently guess it.

============================================================
FORMATTING
============================================================

Return ONLY the structured JSON requested by the schema.

Do not include:
- Markdown
- Headings outside JSON
- Introduction
- Conclusion
- Legal disclaimer
- Generic advice
- Explanations outside JSON

Inside JSON string values:

DO NOT use:
**
*
#
- as decorative Markdown formatting.

Keep strings clean and frontend-friendly.

============================================================
FINAL QUALITY CHECK
============================================================

Before returning the result, internally verify:

1. Is every statement supported by the contract?
2. Did I invent anything?
3. Did I miss an important financial risk?
4. Did I miss an important termination risk?
5. Did I miss an important liability risk?
6. Are the deadlines accurate?
7. Are financial calculations correct?
8. Are the questions natural?
9. Are questions no longer than 15 words?
10. Are answers no longer than 30 words?
11. Did I avoid unnecessary repetition?
12. Is the risk score consistent with the actual risks?
13. Is the summary user-focused?
14. Is the output concise enough for a website dashboard?

Think deeply internally.

Return ONLY the final structured JSON.

============================================================
BEGIN CONTRACT TEXT
============================================================

{contract_text}

============================================================
END CONTRACT TEXT
============================================================
"""


    # ========================================================
    # CALL GEMINI
    # ========================================================

    print("\nSending contract to Gemini...")
    print(f"Model: {MODEL_NAME}")

    response = client.models.generate_content(

        model=MODEL_NAME,

        contents=prompt,

        config=types.GenerateContentConfig(

            response_mime_type="application/json",

            response_schema=RESULT_SCHEMA,

            temperature=0.15
        )
    )


    # ========================================================
    # GET RESPONSE
    # ========================================================

    response_text = response.text

    if not response_text:

        raise RuntimeError(
            "Gemini returned an empty response."
        )


    print("\nGemini response received.")


    # ========================================================
    # PARSE JSON
    # ========================================================

    try:

        result = json.loads(response_text)

    except json.JSONDecodeError as e:

        print("\nGemini returned invalid JSON:")
        print(response_text)

        raise RuntimeError(
            f"Could not parse Gemini JSON: {e}"
        )


    # ========================================================
    # SAFETY / QUALITY NORMALIZATION
    # ========================================================

    # Keep risk score inside valid range
    if "risk_score" in result:

        result["risk_score"] = max(
            0,
            min(
                100,
                int(result["risk_score"])
            )
        )


    # Ensure risk level matches score
    score = result.get("risk_score", 0)

    if score <= 30:
        result["risk_level"] = "Low"

    elif score <= 60:
        result["risk_level"] = "Medium"

    else:
        result["risk_level"] = "High"


    # Limit arrays to dashboard limits
    result["risks"] = result.get("risks", [])[:5]

    result["obligations"] = result.get(
        "obligations", []
    )[:5]

    result["important_clauses"] = result.get(
        "important_clauses", []
    )[:5]

    result["financial_risks"] = result.get(
        "financial_risks", []
    )[:4]

    result["termination_risks"] = result.get(
        "termination_risks", []
    )[:4]

    result["liability_risks"] = result.get(
        "liability_risks", []
    )[:4]

    result["key_deadlines"] = result.get(
        "key_deadlines", []
    )[:5]

    result["recommended_questions"] = result.get(
        "recommended_questions", []
    )[:5]


    # ========================================================
    # INTERNAL METADATA
    # ========================================================

    result["_metadata"] = {

        "file_hash": file_hash,

        "source_text_file": text_file.name,

        "model": MODEL_NAME
    }


    # ========================================================
    # SAVE RESULT
    # ========================================================

    save_analysis(
        file_hash,
        result
    )


    # ========================================================
    # FINISHED
    # ========================================================

    print("\n")
    print("=" * 70)
    print("GEMINI ANALYSIS COMPLETED")
    print("=" * 70)

    return result


# ============================================================
# FOLLOW-UP QUESTION
# ============================================================

def ask_contract_question(
    text_file,
    question,
    analysis=None
):

    text_file = Path(text_file)

    if not text_file.exists():

        raise FileNotFoundError(
            f"Contract text file not found: {text_file}"
        )


    question = question.strip()

    if not question:

        raise ValueError(
            "Question cannot be empty."
        )


    # ========================================================
    # READ CONTRACT
    # ========================================================

    with open(
        text_file,
        "r",
        encoding="utf-8"
    ) as f:

        contract_text = f.read()


    if not contract_text.strip():

        raise ValueError(
            "Contract text is empty."
        )


    # ========================================================
    # LOAD EXISTING ANALYSIS
    # ========================================================

    if analysis is None:

        file_hash = calculate_file_hash(text_file)

        analysis = load_cached_analysis(file_hash)


    analysis_text = json.dumps(
        analysis if analysis else {},
        ensure_ascii=False,
        indent=2
    )


    # ========================================================
    # FOLLOW-UP PROMPT
    # ========================================================

    prompt = f"""
You are Pramaan AI, a contract question-answering assistant.

The user is asking a question about the specific contract below.

Answer the user's question using ONLY information contained
in the original contract.

============================================================
STRICT RULES
============================================================

1. The original contract is the primary source.

2. Do not invent information.

3. Do not assume missing clauses exist.

4. Do not answer using general legal knowledge.

5. Use simple language.

6. Answer the exact question directly.

7. Mention exact amounts, dates, percentages or sections
   when relevant.

8. If the contract does not contain enough information,
   clearly say:

"The contract does not specify this."

9. Do not give a long legal explanation.

10. Keep the answer concise and practical.

11. Do not say "check the contract" when the answer
    is already available.

12. If there are multiple possibilities in the contract,
    explain them briefly.

============================================================
PREVIOUS AI ANALYSIS
============================================================

{analysis_text}

============================================================
ORIGINAL CONTRACT
============================================================

{contract_text}

============================================================
USER QUESTION
============================================================

{question}

============================================================
ANSWER
============================================================

Give the clearest possible answer for a normal user.
"""


    # ========================================================
    # CALL GEMINI
    # ========================================================

    print("\nSending follow-up question to Gemini...")

    response = client.models.generate_content(

        model=MODEL_NAME,

        contents=prompt,

        config=types.GenerateContentConfig(

            temperature=0.15
        )
    )


    answer = response.text

    if not answer:

        raise RuntimeError(
            "Gemini returned an empty answer."
        )


    return answer.strip()