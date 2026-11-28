from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Column, String, Integer, DateTime

from app.db.base import Base


def current_time():
    return datetime.now(timezone.utc)


class Document(Base):
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))

    document_type = Column(String(30), nullable=False)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)

    mime_type = Column(String(100), nullable=True)
    file_size = Column(Integer, nullable=False)

    chunk_count = Column(Integer, nullable=False, default=0)
    status = Column(String(30), nullable=False, default="uploaded")

    created_at = Column(
        DateTime(timezone=True),
        default=current_time,
        nullable=False
    )