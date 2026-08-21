import faiss
import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter

from embeddings import embeddings


def load_and_split_document(file_path):

    with open(file_path, "r", encoding="utf-8") as file:
        text = file.read()

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50
    )

    chunks = splitter.split_text(text)

    return chunks


def create_vector_store(chunks):

    vectors = embeddings.embed_documents(chunks)

    vectors = np.array(
        vectors,
        dtype="float32"
    )

    dimension = vectors.shape[1]

    index = faiss.IndexFlatL2(dimension)

    index.add(vectors)

    return index


def search(index, chunks, query, k=2):

    query_vector = embeddings.embed_query(query)

    query_vector = np.array(
        [query_vector],
        dtype="float32"
    )

    distances, indices = index.search(
        query_vector,
        k
    )

    relevant_chunks = []

    for i in indices[0]:
        relevant_chunks.append(chunks[i])

    return relevant_chunks