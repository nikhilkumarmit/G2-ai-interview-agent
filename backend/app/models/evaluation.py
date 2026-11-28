from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    JSON
)

from app.db.base import Base


def current_time():
    return datetime.now(timezone.utc)


class InterviewEvaluation(Base):
    __tablename__ = "interview_evaluations"

    id = Column(Integer, primary_key=True, autoincrement=True)

    session_id = Column(
        String(36),
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True
    )

    report = Column(JSON, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        default=current_time,
        nullable=False
    )