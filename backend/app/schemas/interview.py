from uuid import UUID
from typing import Optional

from pydantic import BaseModel, Field


class QuestionGenerationRequest(BaseModel):
    target_role: str = Field(min_length=2, max_length=150)
    resume_document_id: UUID
    job_description_document_id: UUID


class InterviewStartRequest(QuestionGenerationRequest):
    pass


class SubmitAnswerRequest(BaseModel):
    question_index: int = Field(ge=0)
    answer: str = Field(min_length=1, max_length=10000)


class EndInterviewRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)
