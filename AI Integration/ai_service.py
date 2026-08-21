from risk_detection import detect_risks
from risk_analyzer import analyze_risk


def analyze_contract(contract_text):

    risks = detect_risks(contract_text)

    analyzed_risks = []

    for risk in risks:

        analysis = analyze_risk(risk)

        analyzed_risks.append({
            "category": analysis["category"],
            "severity": analysis["severity"],
            "clause": risk["clause"],
            "why_risky": analysis["why_risky"],
            "potential_impact": analysis["potential_impact"],
            "recommended_action": analysis["recommended_action"]
        })

    return analyzed_risks


if __name__ == "__main__":

    with open("contract.txt", "r", encoding="utf-8") as file:
        contract_text = file.read()

    results = analyze_contract(contract_text)

    print("\n===== FINAL CONTRACT RISK ANALYSIS =====\n")

    for result in results:

        print(f"📌 {result['category']}")
        print(f"⚠️ Severity: {result['severity']}")
        print(f"Why risky: {result['why_risky']}")
        print(f"Potential impact: {result['potential_impact']}")
        print(f"Recommended action: {result['recommended_action']}")

        print("\n" + "=" * 70 + "\n")