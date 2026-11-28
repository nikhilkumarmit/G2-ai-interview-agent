
from functools import lru_cache
from urllib.parse import urlparse

import chromadb

from app.core.config import settings


@lru_cache(maxsize=1)
def get_chroma_client():
    parsed_url = urlparse(settings.chroma_url)

    if parsed_url.scheme not in ("http", "https"):
        raise ValueError("CHROMA_URL must start with http:// or https://")

    if not parsed_url.hostname:
        raise ValueError("CHROMA_URL must contain a valid hostname.")

    port = parsed_url.port or (
        443 if parsed_url.scheme == "https" else 8000
    )

    return chromadb.HttpClient(
        host=parsed_url.hostname,
        port=port,
        ssl=(parsed_url.scheme == "https")
    )


def check_chromadb() -> bool:
    client = get_chroma_client()
    client.heartbeat()
    return True


def get_or_create_collection(
    collection_name: str = "interview_documents"
):
    client = get_chroma_client()

    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"}
    )
