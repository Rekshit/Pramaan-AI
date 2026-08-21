from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from risk_detection import detect_risks
import json

load_dotenv()

llm = ChatGoogleGenerativeAI(
    model="gemini-3.6-flash",
    
)


def analyze_risk(risk):

    prompt = f"""
You are an expert contract risk analysis assistant.

Analyze ONLY the following contract clause.

Risk Category:
{risk["category"]}

Detected Keyword:
{risk["matched_keyword"]}

Contract Clause:
{risk["clause"]}

Return ONLY valid JSON.

Use exactly this structure:

{{
    "category": "Termination",
    "severity": "Low",
    "why_risky": "Explain why the clause may be risky.",
    "potential_impact": "Explain the possible impact on the user.",
    "recommended_action": "Give a practical recommended action."
}}

Rules:

1. severity MUST be exactly one of:
   "Low", "Medium", "High"

2. Do not invent information.

3. Base your analysis only on the provided contract clause.

4. Keep each explanation concise and easy to understand.

5. If there is insufficient information, clearly mention that.

6. Do not use Markdown.

7. Do not include ```json.

8. Return ONLY the JSON object.
"""

    response = llm.invoke(prompt)

    try:

        content = response.content

        if isinstance(content, list):
            content = "".join(
                item.get("text", "")
                if isinstance(item, dict)
                else str(item)
                for item in content
            )

        result = json.loads(content)

        return result

    except json.JSONDecodeError:

        print("Gemini returned invalid JSON:")
        print(content)

        return {
            "category": risk["category"],
            "severity": "Unknown",
            "why_risky": "Unable to parse AI analysis.",
            "potential_impact": "",
            "recommended_action": ""
        }


if __name__ == "__main__":

    with open("contract.txt", "r", encoding="utf-8") as file:
        contract_text = file.read()

    risks = detect_risks(contract_text)

    print("\n===== FINAL CONTRACT RISK ANALYSIS =====\n")

    for risk in risks:

        result = analyze_risk(risk)

        print(json.dumps(result, indent=4, ensure_ascii=False))

        print("\n" + "=" * 70 + "\n")