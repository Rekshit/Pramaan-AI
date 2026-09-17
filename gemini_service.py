import os
import json
import hashlib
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


# ============================================================
# LOAD ENVIRONMENT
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
#
# The frontend now uses ONLY four Detail Findings boxes:
# 1. Potential Risks
# 2. Financial Risks
# 3. Important Clauses
# 4. Obligations
#
# Each section is limited to 3 concise items.
# ============================================================

RESULT_SCHEMA = {
    "type": "object",
    "properties": {

        "summary": {
            "type": "string",
            "description": (
                "AI executive summary in exactly 2-3 concise sentences. "
                "Explain the document purpose, what it means for the user, "
                "and the most important concern or action."
            )
        },

        "risk_score": {
            "type": "integer",
            "description": (
                "Overall risk score from 0 to 100. "
                "0-30 Low, 31-60 Medium, 61-100 High."
            )
        },

        "risk_level": {
            "type": "string",
            "description": "Must be exactly Low, Medium, or High."
        },

        "risks": {
            "type": "array",
            "items": {"type": "string"},
            "description": (
                "Exactly up to 3 of the most important potential risks, "
                "written as short, user-friendly sentences."
            )
        },

        "financial_risks": {
            "type": "array",
            "items": {"type": "string"},
            "description": (
                "Exactly up to 3 important financial concerns, if present. "
                "Cover fees, loan amounts, interest, penalties, taxes, "
                "charges, payment obligations, refunds, price changes, "
                "or financial exposure. If genuinely not applicable, "
                "return an empty array."
            )
        },

        "important_clauses": {
            "type": "array",
            "items": {"type": "string"},
            "description": (
                "Exactly up to 3 important clauses, conditions, findings, "
                "or legal/document terms the user should pay attention to. "
                "Mention section/page/reference when available."
            )
        },

        "obligations": {
            "type": "array",
            "items": {"type": "string"},
            "description": (
                "Exactly up to 3 important actions, duties, restrictions, "
                "or responsibilities the user must follow."
            )
        },

        "key_deadlines": {
            "type": "array",
            "items": {"type": "string"},
            "description": (
                "Up to 3 important dates, deadlines, notice periods, "
                "payment dates, response periods, renewal dates, "
                "or other time limits. Return an empty array if none exist."
            )
        },

        "recommended_questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": (
                            "A natural question a normal user would ask "
                            "about this specific document. Maximum 15 words."
                        )
                    },
                    "answer": {
                        "type": "string",
                        "description": (
                            "A concise answer based strictly on the document. "
                            "Maximum 30 words."
                        )
                    }
                },
                "required": ["question", "answer"]
            },
            "description": "Exactly 4 practical questions with short answers."
        }
    },

    "required": [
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


# ============================================================
# FILE HASH
# ============================================================

def calculate_file_hash(file_path):
    """Creates SHA-256 hash of OCR text for analysis caching."""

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
# NORMALIZE RESULT
# ============================================================

def normalize_result(result, file_hash, text_file):

    # --------------------------------------------------------
    # Risk score
    # --------------------------------------------------------

    try:
        score = int(result.get("risk_score", 0))
    except (TypeError, ValueError):
        score = 0

    score = max(0, min(100, score))

    result["risk_score"] = score

    if score <= 30:
        result["risk_level"] = "Low"
    elif score <= 60:
        result["risk_level"] = "Medium"
    else:
        result["risk_level"] = "High"

    # --------------------------------------------------------
    # Required text fields
    # --------------------------------------------------------

    result["summary"] = str(
        result.get("summary", "")
    ).strip()

    # --------------------------------------------------------
    # Four frontend Detail Findings sections
    # --------------------------------------------------------

    result["risks"] = result.get("risks", [])[:3]

    result["financial_risks"] = result.get(
        "financial_risks", []
    )[:3]

    result["important_clauses"] = result.get(
        "important_clauses", []
    )[:3]

    result["obligations"] = result.get(
        "obligations", []
    )[:3]

    # --------------------------------------------------------
    # Important dates
    # --------------------------------------------------------

    result["key_deadlines"] = result.get(
        "key_deadlines", []
    )[:3]

    # --------------------------------------------------------
    # Exactly four AI questions
    # --------------------------------------------------------

    result["recommended_questions"] = result.get(
        "recommended_questions", []
    )[:4]

    # --------------------------------------------------------
    # Internal metadata
    # --------------------------------------------------------

    result["_metadata"] = {
        "file_hash": file_hash,
        "source_text_file": text_file.name,
        "model": MODEL_NAME
    }

    return result


# ============================================================
# CONTRACT / DOCUMENT ANALYSIS
# ============================================================

def analyze_contract(text_file):

    text_file = Path(text_file)

    if not text_file.exists():
        raise FileNotFoundError(
            f"Contract text file not found: {text_file}"
        )

    print("\n")
    print("=" * 70)
    print("PRAMAAN AI - GEMINI DOCUMENT ANALYSIS")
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

        # Do not change the cached result unnecessarily.
        # Return it directly so the existing pipeline remains stable.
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

    # Remove excessive blank lines.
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
You are Pramaan AI, an AI-powered document and contract intelligence
assistant.

Your task is to analyze the document provided below and create a concise,
accurate and useful dashboard for a normal person.

IMPORTANT:
The document may NOT always be a traditional contract.

It can be, for example:

1. A loan sanction/application document issued by a company or lender.
2. A court summons, notice, or legal communication issued to a person.
3. A land/property registry, ownership, sale, loan, mortgage, encumbrance,
   or related property document.

Therefore, FIRST understand what type of document this is and what it is
trying to communicate or establish.

Do NOT force every document into a contract structure.

============================================================
CORE PRINCIPLES
============================================================

1. Analyze ONLY the document text supplied below.

2. NEVER invent facts.

3. NEVER assume a clause, obligation, fee, date, ownership right,
   mortgage, lien, charge, penalty, court requirement, or restriction
   exists unless supported by the document.

4. Do not use general legal knowledge to fill missing information.

5. If the document does not specify something important, say:
   "The document does not specify this."

6. Use simple language suitable for a normal user.

7. Be concise and practical.

8. Understand the ENTIRE document before deciding what is important.

9. Prioritize facts that can materially affect the user's money,
   rights, responsibilities, property, deadlines, or legal position.

10. Do not exaggerate risk.

11. Do not label an ordinary requirement as a risk unless the document
    contains something potentially unfavorable or important.

12. Do not repeat the same fact unnecessarily.

13. Preserve exact:
    - amounts
    - interest rates
    - dates
    - percentages
    - durations
    - notice periods
    - reference numbers
    - section numbers
    - property details
    - names of relevant parties
    - loan terms

14. If OCR makes an important value unclear, do not confidently guess it.

============================================================
DOCUMENT-TYPE AWARE ANALYSIS
============================================================

The document can be any of the following or another document type.

------------------------------------------------------------
A. LOAN / SANCTION / FINANCIAL DOCUMENT
------------------------------------------------------------

Look carefully for:

- Sanctioned loan amount
- Disbursed amount
- Interest rate
- Fixed/floating rate
- EMI or repayment amount
- Tenure
- Processing fees
- Insurance
- Taxes
- Late-payment charges
- Prepayment / foreclosure charges
- Security or collateral
- Default conditions
- Conditions for disbursement
- Borrower obligations
- Guarantor obligations
- Consequences of default
- Important dates

Do not call the sanctioned loan itself a risk.

Identify actual financial or contractual concerns.

------------------------------------------------------------
B. COURT SUMMONS / NOTICE / LEGAL COMMUNICATION
------------------------------------------------------------

Do NOT treat the summons itself as a contract.

Identify:

- Court or authority
- Case/reference number
- Parties involved
- Why the person has been summoned or notified
- Required appearance or response
- Date and time
- Location
- Documents or actions required
- Consequences explicitly stated in the document
- Important instructions
- Any deadlines

The goal is to help the user understand what the document says
they need to do.

Do not invent legal consequences that are not written in the document.

------------------------------------------------------------
C. LAND / PROPERTY / REGISTRY / OWNERSHIP DOCUMENT
------------------------------------------------------------

Look carefully for:

- Current owner
- Previous owner, if stated
- Property identification
- Survey/plot/khasra details
- Area
- Registration details
- Sale/transfer information
- Mortgage
- Loan/security interest
- Lien
- Charge
- Encumbrance
- Restrictions
- Pending obligations
- Parties with rights or claims
- Dates
- Registration number
- Relevant authority
- Any indication that another party has an interest in the property

If a loan, mortgage, lien, charge or encumbrance is explicitly present,
highlight it clearly.

If the document does NOT establish whether the property is free from
encumbrances, do not claim that it is clear.

Use wording such as:
"The provided document does not establish whether the property is free
from other claims."

Do not decide legal ownership beyond what the document itself states.

============================================================
SUMMARY
============================================================

Write exactly 2-3 short sentences.

The summary should answer:

- What is this document?
- What does it mean for the user?
- What is the most important thing to notice?

Make the summary useful even if the user has no legal knowledge.

============================================================
DETAIL FINDINGS
============================================================

The frontend has EXACTLY FOUR Detail Findings boxes.

Generate information only for these four categories.

------------------------------------------------------------
1. POTENTIAL RISKS
------------------------------------------------------------

This answers:

"What could materially go wrong or deserves caution?"

Maximum 3 items.

Include only genuine risks, warnings, unfavorable conditions,
uncertainties, or important concerns supported by the document.

Do not repeat financial details unless they are genuinely a risk.

------------------------------------------------------------
2. FINANCIAL RISKS
------------------------------------------------------------

This answers:

"What money-related issues should the user understand?"

Maximum 3 items.

For financial/loan documents, consider:

- Interest
- Fees
- Penalties
- EMI
- Late charges
- Prepayment charges
- Additional costs
- Insurance
- Taxes
- Financial exposure

For property documents, consider:

- Existing loan/security interest
- Charges or liabilities
- Monetary obligations
- Stated consideration or payment obligations

For a court summons, this can be empty if the document does not contain
a meaningful financial issue.

Do NOT invent a financial risk just to fill the box.

------------------------------------------------------------
3. IMPORTANT CLAUSES
------------------------------------------------------------

This answers:

"Which terms, conditions or statements deserve careful attention?"

Maximum 3 items.

For contracts/loan documents, mention important clauses.

For summons/notices, mention important instructions or statements.

For property documents, mention important ownership, transfer,
registration, mortgage, charge or restriction information.

Mention section/page/reference numbers when available.

------------------------------------------------------------
4. OBLIGATIONS
------------------------------------------------------------

This answers:

"What does the user need to do, comply with, pay, attend, or provide?"

Maximum 3 items.

Examples:

- Make payments
- Provide documents
- Appear before an authority
- Respond by a date
- Follow a condition
- Maintain repayment requirements
- Complete registration requirements

Do not turn passive information into an obligation.

============================================================
IMPORTANT DATES
============================================================

Return a maximum of 3 important dates or time limits.

Prioritize:

- Payment dates
- Court appearance dates
- Response deadlines
- Effective dates
- Registration dates
- Renewal dates
- Notice periods
- Repayment deadlines
- Other important time limits

Each item should be one short sentence.

If no meaningful dates exist, return an empty array.

Never invent a date.

============================================================
RISK SCORE
============================================================

Give one overall score from 0 to 100.

0-30 = Low
31-60 = Medium
61-100 = High

The score represents the level of caution the user should have based
on the CONTENT OF THIS DOCUMENT.

For contracts/loans/property documents, consider:

- Financial exposure
- One-sided obligations
- Significant penalties
- Difficult conditions
- Existing liabilities
- Mortgage/lien/charge
- Unclear or missing protections
- Important restrictions
- Significant deadlines

For court summons/notices:

Do NOT automatically give a high score simply because the document
comes from a court.

Instead, assess the practical seriousness shown by the document itself,
including required appearance, deadlines, stated consequences, or
other material concerns.

For property documents:

Do NOT automatically give a high score because a property is involved.

A clearly documented ownership record is not itself a risk.

If the document indicates an existing mortgage, lien, charge,
encumbrance, or competing claim, treat that as materially important.

If the document is insufficient to establish whether the property is
free from claims, identify that uncertainty without inventing a claim.

The score must be consistent with the actual findings.

============================================================
RECOMMENDED AI QUESTIONS
============================================================

Generate EXACTLY 4 questions.

These are displayed as suggested questions in the Pramaan AI interface.

Questions must be:

- Natural
- User-focused
- Specific to THIS document
- Easy to understand
- Maximum 15 words
- Preferably 8-12 words

Choose the four most useful questions based on the document type.

Examples for a loan:

"What is my total repayment amount?"

"What interest rate and EMI does this loan have?"

"What happens if I repay the loan early?"

"What charges will I have to pay?"

Examples for a court summons:

"Why have I been summoned?"

"When and where do I need to appear?"

"What documents do I need to bring?"

"What deadline do I need to follow?"

Examples for property documents:

"Who is the current registered owner?"

"Is there an existing loan or mortgage on this property?"

"Are any charges or claims mentioned against the property?"

"What property details are recorded in this document?"

Do NOT blindly use these examples. Generate questions appropriate to
the actual document.

Each question MUST have an answer.

------------------------------------------------------------
ANSWER RULES
------------------------------------------------------------

Maximum 30 words.

Prefer 15-25 words.

Answer directly using ONLY the document.

Mention exact amounts, dates, names, sections or references when useful.

If the document does not contain the answer, say:

"The document does not specify this."

============================================================
OUTPUT LENGTH
============================================================

summary:
Exactly 2-3 short sentences.

risks:
Maximum 3 items.

financial_risks:
Maximum 3 items.

important_clauses:
Maximum 3 items.

obligations:
Maximum 3 items.

key_deadlines:
Maximum 3 items.

recommended_questions:
EXACTLY 4 items.

Keep every list item concise.

Normally use ONE short sentence per item.

Do not create paragraphs inside list items.

============================================================
DUPLICATION CONTROL
============================================================

Each of the four Detail Findings boxes has a different purpose.

Do not copy the same fact into every section.

Example:

If a loan has a 3% prepayment charge:

Potential Risks:
"Early repayment may result in an additional charge."

Financial Risks:
"Prepayment carries a 3% charge."

Important Clauses:
"Prepayment clause in Section X sets the applicable charge."

Do not repeat the exact same sentence.

Use the most useful wording for each section.

============================================================
FINANCIAL CALCULATIONS
============================================================

If the document provides enough information to calculate a value,
calculate it carefully.

Example:

Loan amount = INR 5,00,000
Monthly repayment = INR 12,000
Number of payments = 48

If the document explicitly provides all necessary values, calculations
may be performed.

Never invent missing values.

Never assume taxes, fees, interest or charges that are not stated.

If a calculation cannot be reliably completed, do not guess.

============================================================
OCR HANDLING
============================================================

The source text may come from OCR.

Therefore:

- Ignore obvious OCR noise when the intended wording is clear.
- Do not invent missing words.
- Preserve numbers carefully.
- Be especially careful with:
  - Dates
  - Amounts
  - Interest rates
  - Percentages
  - Section numbers
  - Case/reference numbers
  - Property identifiers
  - Loan amounts
  - Notice periods

If an important value is unclear because of OCR, explicitly avoid
making a confident claim about that value.

============================================================
MISSING INFORMATION
============================================================

Missing information is itself useful.

If the document does not provide something necessary to answer a
question, say so clearly.

Do NOT treat every missing item as a risk.

Only identify an omission as a concern when the absence materially
affects the user's understanding or decision.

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

Inside JSON string values, do not use decorative Markdown such as:

**
*
#
-

Keep all strings clean and frontend-friendly.

============================================================
FINAL QUALITY CHECK
============================================================

Before returning the JSON, internally verify:

1. Did I correctly understand what type of document this is?
2. Is every statement supported by the document?
3. Did I invent anything?
4. Did I identify the most important user-facing risks?
5. Did I identify genuine financial issues only?
6. Did I identify the most important clauses/instructions?
7. Did I identify actual user obligations?
8. Are the important dates accurate?
9. Are all amounts and percentages accurate?
10. Is the risk score consistent with the findings?
11. Are there exactly 4 recommended questions?
12. Are all questions natural and document-specific?
13. Are answers supported by the document?
14. Did I avoid unnecessary repetition?
15. Are the four Detail Findings sections concise?
16. Are there no more than 3 items in each Detail Findings section?
17. Are there no more than 3 important dates?
18. Is the summary exactly 2-3 short sentences?

Return ONLY the final structured JSON.

============================================================
BEGIN DOCUMENT TEXT
============================================================

{contract_text}

============================================================
END DOCUMENT TEXT
============================================================
"""

    # ========================================================
    # CALL GEMINI
    # ========================================================

    print("\nSending contract/document to Gemini...")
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
    # NORMALIZE
    # ========================================================

    result = normalize_result(
        result,
        file_hash,
        text_file
    )

    # ========================================================
    # SAVE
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
    # READ ORIGINAL OCR TEXT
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
You are Pramaan AI, a document and contract question-answering assistant.

The user is asking a question about the specific document below.

The document may be a contract, loan document, court summons, notice,
property/land document, registry, or another legal/financial document.

Answer the user's exact question using ONLY information contained
in the original document.

============================================================
STRICT RULES
============================================================

1. The original document is the primary source.

2. Do not invent information.

3. Do not assume missing clauses, obligations, ownership, mortgages,
   liens, charges, penalties, or legal consequences.

4. Do not use general legal knowledge to fill missing information.

5. Use simple language.

6. Answer the exact question directly.

7. Mention exact amounts, dates, percentages, names, reference numbers,
   property details or sections when relevant.

8. If the document does not contain enough information, clearly say:

"The document does not specify this."

9. Keep the answer concise and practical.

10. Do not say "check the document" when the answer is available.

11. If multiple possibilities are explicitly present in the document,
    explain them briefly.

12. Be especially careful with OCR errors involving numbers and dates.

13. Do not provide a legal opinion or invent legal consequences.

============================================================
PREVIOUS PRAMAAN AI ANALYSIS
============================================================

{analysis_text}

============================================================
ORIGINAL DOCUMENT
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
