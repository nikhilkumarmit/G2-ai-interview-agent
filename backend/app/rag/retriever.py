
from app.services.vector_service import search_document_chunks


def retrieve_document_evidence(
    query: str,
    document_id: str,
    expected_document_type: str,
    top_k: int = 5
) -> list[dict]:
    """
    Retrieve relevant chunks from one specific document.

    The document ID filter ensures that evidence from other
    uploaded documents cannot enter this retrieval result.
    """

    if not query.strip():
        raise ValueError("Retrieval query cannot be empty.")

    if not document_id.strip():
        raise ValueError("Document ID is required.")

    if expected_document_type not in {
        "resume",
        "job_description"
    }:
        raise ValueError("Unsupported document type.")

    results = search_document_chunks(
        query=query,
        document_id=document_id,
        top_k=top_k
    )

    verified_results = []

    for result in results:
        metadata = result.get("metadata", {})

        if metadata.get("document_id") != document_id:
            continue

        if metadata.get("document_type") != expected_document_type:
            continue

        text = result.get("text", "").strip()

        if not text:
            continue

        verified_results.append({
            "text": text,
            "document_id": document_id,
            "document_type": expected_document_type,
            "filename": metadata.get("filename", ""),
            "section": metadata.get("section", "general"),
            "chunk_index": metadata.get("chunk_index"),
            "distance": result.get("distance")
        })

    return verified_results


def format_evidence(results: list[dict]) -> str:
    """
    Format retrieved evidence while retaining its source metadata.
    """

    formatted_chunks = []

    for index, item in enumerate(results, start=1):
        formatted_chunks.append(
            f"""
[EVIDENCE {index}]
Document: {item['filename']}
Document type: {item['document_type']}
Section: {item['section']}
Chunk index: {item['chunk_index']}

Content:
{item['text']}
""".strip()
        )

    return "\n\n---\n\n".join(formatted_chunks)


def retrieve_interview_context(
    target_role: str,
    resume_document_id: str,
    job_description_document_id: str,
    top_k: int = 5
) -> dict:
    """
    Retrieve resume and job-description evidence independently.
    """

    if not target_role.strip():
        raise ValueError("Target role cannot be empty.")

    resume_results = retrieve_document_evidence(
        query=(
            f"Candidate skills, projects, technical experience "
            f"and education relevant to {target_role}"
        ),
        document_id=resume_document_id,
        expected_document_type="resume",
        top_k=top_k
    )

    job_description_results = retrieve_document_evidence(
        query=(
            f"Responsibilities, required skills, qualifications "
            f"and technologies for the {target_role} role"
        ),
        document_id=job_description_document_id,
        expected_document_type="job_description",
        top_k=top_k
    )

    return {
        "target_role": target_role,
        "resume_document_id": resume_document_id,
        "job_description_document_id": job_description_document_id,
        "resume_evidence": resume_results,
        "job_description_evidence": job_description_results,
        "resume_context": format_evidence(resume_results),
        "job_description_context": format_evidence(
            job_description_results
        ),
        "resume_chunks_retrieved": len(resume_results),
        "job_description_chunks_retrieved": len(
            job_description_results
        )
    }
