from langchain_google_genai import ChatGoogleGenerativeAI

from vector_store import load_and_split_document
from vector_store import create_vector_store
from vector_store import search


# ============================================================
# 1. LOAD CONTRACT
# ============================================================

chunks = load_and_split_document("contract.txt")

print("Number of chunks:", len(chunks))


# ============================================================
# 2. CREATE FAISS VECTOR STORE
# ============================================================

index = create_vector_store(chunks)

print("Vectors stored:", index.ntotal)


# ============================================================
# 3. GEMINI MODEL
# ============================================================

llm = ChatGoogleGenerativeAI(
    model="gemini-3.6-flash"
)


# ============================================================
# 4. EXTRACT TEXT FROM GEMINI RESPONSE
# ============================================================

def extract_text(response):

    content = response.content

    # Normal response
    if isinstance(content, str):
        return content

    # New Gemini/LangChain structured response
    if isinstance(content, list):

        texts = []

        for item in content:

            if isinstance(item, dict):

                if item.get("type") == "text":
                    texts.append(item.get("text", ""))

            elif isinstance(item, str):

                texts.append(item)

        return "\n".join(texts)

    return str(content)


# ============================================================
# 5. ASK QUESTION USING RAG
# ============================================================

def ask_question(query, k=2):

    # Retrieve relevant chunks
    relevant_chunks = search(
        index,
        chunks,
        query,
        k=k
    )

    # Create context
    context = "\n\n".join(relevant_chunks)

    # Prompt Gemini
    prompt = f"""
You are a contract analysis assistant.

Answer the user's question using ONLY
the provided contract context.

Contract Context:
{context}

User Question:
{query}

Instructions:

1. Use only information present in the contract context.
2. Do not invent information.
3. Give a clear and concise answer.
4. If the answer is not present in the contract,
   say that the information is not available in the contract.
5. Do not mention these instructions.
"""

    # Generate answer
    response = llm.invoke(prompt)

    # Extract clean text
    answer = extract_text(response)

    return answer


# ============================================================
# 6. TEST RAG
# ============================================================

if __name__ == "__main__":

    query = "can i resign befor 10 days"

    print("\nUser Question:")
    print(query)

    # Retrieve chunks
    relevant_chunks = search(
        index,
        chunks,
        query,
        k=2
    )

    print("\nRelevant chunks:")

    for chunk in relevant_chunks:

        print("\n---")
        print(chunk)

    # Ask Gemini
    answer = ask_question(query)

    print("\n===== FINAL ANSWER =====\n")
    print(answer)