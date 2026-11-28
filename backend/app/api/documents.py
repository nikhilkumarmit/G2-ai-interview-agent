
from pathlib import Path

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    Depends,
    HTTPException
)
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.document import Document as DocumentRecord

from app.services.document_service import (
    save_uploaded_file,
    process_document,
    delete_stored_file
)

from app.services.vector_service import (
    store_document_chunks,
    delete_document_chunks
)


router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    document_type: str = Form(...),
    db: Session = Depends(get_db)
):
    if document_type not in {"resume", "job_description"}:
        raise HTTPException(
            status_code=400,
            detail="document_type must be resume or job_description."
        )

    saved_file = None
    document_id = None

    try:
        # 1. Validate and save the original file.
        saved_file = await save_uploaded_file(file)
        document_id = saved_file["id"]

        # 2. Extract text and prepare chunks.
        processed = process_document(
            file_path=saved_file["file_path"],
            document_id=document_id,
            document_type=document_type,
            filename=saved_file["original_filename"]
        )

        chunks = processed["chunks"]

        if not chunks:
            raise ValueError(
                "No readable text chunks were created."
            )

        # 3. Store vectors and chunk metadata in ChromaDB.
        stored_count = store_document_chunks(
            chunks=chunks,
            document_id=document_id
        )

        # 4. Save document metadata in PostgreSQL.
        document_record = DocumentRecord(
            id=document_id,
            document_type=document_type,
            original_filename=saved_file["original_filename"],
            stored_filename=saved_file["stored_filename"],
            mime_type=saved_file["mime_type"],
            file_size=saved_file["file_size"],
            chunk_count=stored_count,
            status="processed"
        )

        db.add(document_record)
        db.commit()
        db.refresh(document_record)

        detected_sections = sorted({
            chunk.metadata.get("section", "general")
            for chunk in chunks
        })

        return {
            "success": True,
            "document_id": document_record.id,
            "filename": document_record.original_filename,
            "document_type": document_record.document_type,
            "file_size": document_record.file_size,
            "characters_extracted": processed["character_count"],
            "chunks_created": processed["chunk_count"],
            "chunks_stored": stored_count,
            "detected_sections": detected_sections,
            "preview": processed["extracted_text"][:500],
            "status": document_record.status,
            "message": "Document processed and stored successfully."
        }

    except HTTPException:
        db.rollback()
        raise

    except ValueError as error:
        db.rollback()

        if document_id:
            try:
                delete_document_chunks(document_id)
            except Exception:
                pass

        if saved_file:
            delete_stored_file(saved_file["stored_filename"])

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        db.rollback()

        if document_id:
            try:
                delete_document_chunks(document_id)
            except Exception:
                pass

        if saved_file:
            delete_stored_file(saved_file["stored_filename"])

        raise HTTPException(
            status_code=500,
            detail=f"Document processing failed: {str(error)}"
        )

    finally:
        await file.close()


@router.get("/{document_id}")
def get_document(
    document_id: str,
    db: Session = Depends(get_db)
):
    document = db.query(DocumentRecord).filter(
        DocumentRecord.id == document_id
    ).first()

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    return {
        "document_id": document.id,
        "filename": document.original_filename,
        "document_type": document.document_type,
        "file_size": document.file_size,
        "chunk_count": document.chunk_count,
        "status": document.status,
        "created_at": document.created_at.isoformat()
    }
