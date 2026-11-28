
from functools import lru_cache
from uuid import uuid4

from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document

from app.core.config import settings
from app.services.chroma_service import get_or_create_collection


@lru_cache(maxsize=1)
def get_embedding_model():
    return HuggingFaceEmbeddings(
        model_name=settings.embedding_model,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True}
    )


def store_document_chunks(
    chunks: list[Document],
    document_id: str
) -> int:
    if not chunks:
        raise ValueError("No document chunks were provided.")

    collection = get_or_create_collection()

    embedding_model = get_embedding_model()

    texts = [
        chunk.page_content
        for chunk in chunks
    ]

    embeddings = embedding_model.embed_documents(texts)

    ids = []
    metadatas = []

    for index, chunk in enumerate(chunks):
        ids.append(f"{document_id}_{index}_{uuid4().hex[:8]}")

        metadata = {
            key: value
            for key, value in chunk.metadata.items()
            if isinstance(value, (str, int, float, bool))
        }

        metadata["document_id"] = document_id
        metadata["chunk_index"] = index
        metadata["chunk_text"] = chunk.page_content

        metadatas.append(metadata)

    collection.add(
        ids=ids,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return len(ids)


def delete_document_chunks(document_id: str) -> None:
    collection = get_or_create_collection()

    collection.delete(
        where={"document_id": document_id}
    )


def search_document_chunks(
    query: str,
    document_id: str,
    top_k: int = 5
) -> list[dict]:

    if not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k < 1 or top_k > 20:
        raise ValueError("top_k must be between 1 and 20.")

    collection = get_or_create_collection()

    if collection.count() == 0:
        return []

    embedding_model = get_embedding_model()

    query_embedding = embedding_model.embed_query(query)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where={"document_id": document_id},
        include=["metadatas", "distances"]
    )

    matches = []

    result_metadatas = results.get("metadatas") or [[]]
    result_distances = results.get("distances") or [[]]

    for metadata, distance in zip(
        result_metadatas[0],
        result_distances[0]
    ):
        if metadata:
            matches.append({
                "text": metadata.get("chunk_text", ""),
                "metadata": {
                    key: value
                    for key, value in metadata.items()
                    if key != "chunk_text"
                },
                "distance": distance
            })

    return matches
