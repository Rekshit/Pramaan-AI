from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    temperature=0
)


def summarize_contract(text):

    prompt = f"""
You are a contract analysis assistant.

Analyze the following contract and create a clear,
structured summary.

Include:

1. Contract Parties
2. Purpose of Contract
3. Duration
4. Payment Terms
5. Termination Conditions
6. Important Obligations
7. Important Restrictions
8. Key Points the user should know

Contract:
{text}

Do not invent information.
If a particular detail is not available,
write "Not specified in the contract."
"""

    response = llm.invoke(prompt)

    return response.content

if __name__ == "__main__":

    with open("contract.txt", "r", encoding="utf-8") as file:
        contract_text = file.read()

    summary = summarize_contract(contract_text)

    print("\n===== CONTRACT SUMMARY =====\n")
    print(summary)