from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware

import fitz
import re


# Create FastAPI application

app = FastAPI(
    title="Pramaan AI",
    description="Smart Contract Analysis API"
)


# Allow the HTML frontend to connect

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# Store uploaded contract text temporarily

contracts = {}


# ---------------------------------
# CLEAN THE EXTRACTED TEXT
# ---------------------------------

def clean_text(text):

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


# ---------------------------------
# CREATE CONTRACT SUMMARY
# ---------------------------------

def create_summary(text):

    sentences = re.split(
        r"(?<=[.!?])\s+",
        text
    )

    useful_sentences = []

    for sentence in sentences:

        if len(sentence.strip()) > 30:

            useful_sentences.append(
                sentence.strip()
            )

    summary = " ".join(
        useful_sentences[:5]
    )

    if summary == "":

        summary = (
            "The contract was uploaded successfully, "
            "but enough readable text was not found "
            "to create a detailed summary."
        )

    return summary


# ---------------------------------
# DETECT CONTRACT RISKS
# ---------------------------------

def detect_risks(text):

    text_lower = text.lower()

    risks = []


    if (
        "automatic renewal" in text_lower
        or
        "automatically renew" in text_lower
        or
        "auto-renew" in text_lower
    ):

        risks.append({

            "title":
            "Automatic Renewal Clause",

            "severity":
            "Medium",

            "description":
            "The contract may renew automatically. "
            "Check the cancellation deadline.",

            "recommendation":
            "Review the renewal date and notice period."
        })


    if (
        "unlimited liability" in text_lower
        or
        "unlimited liabilities" in text_lower
    ):

        risks.append({

            "title":
            "Unlimited Liability",

            "severity":
            "High",

            "description":
            "The contract may create unlimited "
            "financial responsibility.",

            "recommendation":
            "Consider asking for a reasonable "
            "liability limit."
        })


    if (
        "non-compete" in text_lower
        or
        "non compete" in text_lower
    ):

        risks.append({

            "title":
            "Non-Compete Restriction",

            "severity":
            "Medium",

            "description":
            "The agreement may restrict future "
            "employment or business activities.",

            "recommendation":
            "Check the duration, location, "
            "and scope of the restriction."
        })


    if (
        "penalty" in text_lower
        or
        "penalties" in text_lower
        or
        "liquidated damages" in text_lower
    ):

        risks.append({

            "title":
            "Penalty or Damages Clause",

            "severity":
            "Medium",

            "description":
            "The contract contains a possible "
            "penalty or damages requirement.",

            "recommendation":
            "Check when the charge applies "
            "and whether there is a maximum amount."
        })


    if (
        "without notice" in text_lower
        or
        "immediate termination" in text_lower
    ):

        risks.append({

            "title":
            "Immediate Termination",

            "severity":
            "High",

            "description":
            "The contract may allow termination "
            "without advance notice.",

            "recommendation":
            "Review the situations that allow "
            "immediate termination."
        })


    if len(risks) == 0:

        risks.append({

            "title":
            "No Common High-Risk Pattern Found",

            "severity":
            "Low",

            "description":
            "The basic analysis did not detect "
            "common risk keywords.",

            "recommendation":
            "Review the complete contract before signing."
        })


    return risks


# ---------------------------------
# FIND KEY OBLIGATIONS
# ---------------------------------

def find_obligations(text):

    text_lower = text.lower()

    obligations = []


    checks = [

        (
            "Payment Terms",
            [
                "payment",
                "fee",
                "salary",
                "compensation"
            ]
        ),

        (
            "Notice Requirements",
            [
                "notice period",
                "written notice",
                "notice"
            ]
        ),

        (
            "Confidentiality",
            [
                "confidential",
                "confidentiality"
            ]
        ),

        (
            "Termination",
            [
                "termination",
                "terminate"
            ]
        ),

        (
            "Contract Duration",
            [
                "effective date",
                "term of this agreement",
                "contract period"
            ]
        )

    ]


    for name, keywords in checks:

        for keyword in keywords:

            position = text_lower.find(
                keyword
            )

            if position != -1:

                start = max(
                    0,
                    position - 80
                )

                end = min(
                    len(text),
                    position + 250
                )

                detail = clean_text(
                    text[start:end]
                )

                obligations.append({

                    "name":
                    name,

                    "detail":
                    detail

                })

                break


    if len(obligations) == 0:

        obligations.append({

            "name":
            "Contract Review",

            "detail":
            "No common obligation section "
            "was automatically identified."
        })


    return obligations


# ---------------------------------
# CALCULATE RISK SCORE
# ---------------------------------

def calculate_risk_score(risks):

    score = 10


    for risk in risks:

        if risk["severity"] == "High":

            score += 25

        elif risk["severity"] == "Medium":

            score += 15

        else:

            score += 5


    if score > 100:

        score = 100


    if score < 35:

        level = "Low"

    elif score < 65:

        level = "Medium"

    else:

        level = "High"


    return score, level


# ---------------------------------
# TEST BACKEND
# ---------------------------------

@app.get("/")

def home():

    return {

        "message":
        "Pramaan AI backend is running successfully"

    }


# ---------------------------------
# ANALYZE PDF
# ---------------------------------

@app.post("/analyze")

async def analyze_contract(

    contract_type: str = Form(...),

    file: UploadFile = File(...)

):

    if not file.filename.lower().endswith(
        ".pdf"
    ):

        raise HTTPException(

            status_code=400,

            detail=
            "Please upload a PDF file."

        )


    file_data = await file.read()


    if len(file_data) > 20 * 1024 * 1024:

        raise HTTPException(

            status_code=400,

            detail=
            "The maximum file size is 20 MB."

        )


    try:

        pdf = fitz.open(

            stream=file_data,

            filetype="pdf"

        )


        page_count = len(pdf)


        extracted_text = ""


        for page in pdf:

            extracted_text += (
                page.get_text()
                + "\n"
            )


    except Exception:

        raise HTTPException(

            status_code=400,

            detail=
            "The uploaded file is not a valid PDF."

        )


    extracted_text = clean_text(
        extracted_text
    )


    if len(extracted_text) < 30:

        raise HTTPException(

            status_code=400,

            detail=
            "No readable text was found in this PDF. "
            "Please use a text-based PDF."

        )


    summary = create_summary(
        extracted_text
    )


    risks = detect_risks(
        extracted_text
    )


    obligations = find_obligations(
        extracted_text
    )


    risk_score, risk_level = (
        calculate_risk_score(
            risks
        )
    )


    contracts[file.filename] = (
        extracted_text
    )


    return {

        "success":
        True,

        "file_name":
        file.filename,

        "contract_type":
        contract_type,

        "pages":
        page_count,

        "summary":
        summary,

        "risk_score":
        risk_score,

        "risk_level":
        risk_level,

        "risks":
        risks,

        "obligations":
        obligations

    }