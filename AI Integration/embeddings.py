from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings

load_dotenv()

embeddings = GoogleGenerativeAIEmbeddings(
    model="models/gemini-embedding-001"
)


def create_embeddings(documents):
    return embeddings.embed_documents(documents)


def create_query_embedding(query):
    return embeddings.embed_query(query)