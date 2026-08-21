import re


RISK_RULES = {

    "Termination": [
        r"termination",
        r"terminate",
        r"notice period"
    ],

    "Penalty": [
        r"penalty",
        r"liquidated damages",
        r"fine"
    ],

    "Non-Compete": [
        r"non-compete",
        r"non compete",
        r"restrict.*competition"
    ],

    "Confidentiality": [
        r"confidential",
        r"confidentiality",
        r"non-disclosure"
    ],

    "Liability": [
        r"liable",
        r"liability",
        r"indemnif",
        r"damages"
    ],

    "Auto-Renewal": [
        r"automatically renew",
        r"auto-renew",
        r"renewal"
    ]
}


def detect_risks(text):

    risks = []
    detected_categories = set()

    for category, patterns in RISK_RULES.items():

        # Find the first matching keyword for this category
        for pattern in patterns:

            match = re.search(
                pattern,
                text,
                re.IGNORECASE
            )

            if not match:
                continue

            # If this category was already detected,
            # don't create another risk
            if category in detected_categories:
                break

            start = max(0, match.start() - 150)
            end = min(len(text), match.end() + 250)

            clause = text[start:end].strip()

            risks.append({
                "category": category,
                "matched_keyword": match.group(),
                "clause": clause
            })

            detected_categories.add(category)

            break

    return risks


if __name__ == "__main__":

    with open("contract.txt", "r", encoding="utf-8") as file:
        contract_text = file.read()

    risks = detect_risks(contract_text)

    print("\n===== DETECTED RISKS =====\n")

    for i, risk in enumerate(risks, start=1):

        print(f"Risk {i}")
        print("Category:", risk["category"])
        print("Matched:", risk["matched_keyword"])
        print("Clause:", risk["clause"])
        print("-" * 60)

    print("Total risks detected:", len(risks))