from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Column,
    String,
    Text,
    DateTime,
    ForeignKey,
    JSON,
    Integer,
    UniqueConstraint
)

from app.db.base import Base


def current_time():
    return datetime.now(timezone.utc)


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4())
    )

    target_role = Column(String(150), nullable=False)

    resume_document_id = Column(
        String(36),
        ForeignKey("documents.id"),
        nullable=True
    )

    job_description_document_id = Column(
        String(36),
        ForeignKey("documents.id"),
        nullable=True
    )

    status = Column(String(30), nullable=False, default="created")
    current_stage = Column(String(50), nullable=False, default="intro")

    questions = Column(JSON, nullable=False, default=list)

    created_at = Column(
        DateTime(timezone=True),
        default=current_time,
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=current_time,
        onupdate=current_time,
        nullable=False
    )


class InterviewAnswer(Base):
    __tablename__ = "interview_answers"

    id = Column(Integer, primary_key=True, autoincrement=True)

    session_id = Column(
        String(36),
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    question_index = Column(Integer, nullable=False)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    stage = Column(String(50), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        default=current_time,
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "session_id",
            "question_index",
            name="uq_interview_question_answer"
        ),
    )