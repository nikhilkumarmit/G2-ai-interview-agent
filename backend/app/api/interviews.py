from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.db.session import get_db

from app.models.document import Document
from app.models.evaluation import InterviewEvaluation

from app.schemas.interview import (
    QuestionGenerationRequest,
    InterviewStartRequest,
    SubmitAnswerRequest,
    EndInterviewRequest
)

from app.services.question_service import generate_interview_questions

from app.services.interview_service import (
    create_interview_session,
    next_question,
    save_answer,
    end_interview,
    get_interview_or_raise,
    get_saved_answers
)

from app.services.evaluation_service import evaluate_interview, evaluate_live_interview
from app.services.report_pdf_service import build_interview_report_pdf


router = APIRouter(
    prefix="/interviews",
    tags=["Interviews"]
)


def validate_documents(
    db: Session,
    resume_document_id: str,
    job_description_document_id: str
):
    resume = db.query(Document).filter(
        Document.id == resume_document_id
    ).first()

    if not resume:
        raise HTTPException(status_code=404, detail="Resume document not found.")

    if resume.document_type != "resume":
        raise HTTPException(status_code=400, detail="The selected document is not a resume.")

    if resume.status != "processed":
        raise HTTPException(status_code=409, detail="Resume processing is not complete.")

    job_description = db.query(Document).filter(
        Document.id == job_description_document_id
    ).first()

    if not job_description:
        raise HTTPException(status_code=404, detail="Job description document not found.")

    if job_description.document_type != "job_description":
        raise HTTPException(status_code=400, detail="The selected document is not a job description.")

    if job_description.status != "processed":
        raise HTTPException(status_code=409, detail="Job description processing is not complete.")

    return resume, job_description


@router.post("/generate-questions")
def generate_questions(
    request: QuestionGenerationRequest,
    db: Session = Depends(get_db)
):
    validate_documents(
        db,
        str(request.resume_document_id),
        str(request.job_description_document_id)
    )

    try:
        result = generate_interview_questions(
            target_role=request.target_role,
            resume_document_id=str(request.resume_document_id),
            job_description_document_id=str(request.job_description_document_id)
        )
        return {"success": True, **result}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error))
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Question generation failed: {str(error)}"
        )


@router.post("/start")
def start_interview(
    request: InterviewStartRequest,
    db: Session = Depends(get_db)
):
    validate_documents(
        db,
        str(request.resume_document_id),
        str(request.job_description_document_id)
    )

    try:
        generated = generate_interview_questions(
            target_role=request.target_role,
            resume_document_id=str(request.resume_document_id),
            job_description_document_id=str(request.job_description_document_id)
        )

        result = create_interview_session(
            db=db,
            target_role=request.target_role,
            resume_document_id=str(request.resume_document_id),
            job_description_document_id=str(request.job_description_document_id),
            questions=generated["questions"]
        )
        return {"success": True, **result}

    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error))
    except RuntimeError as error:
        db.rollback()
        raise HTTPException(status_code=503, detail=str(error))
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Could not start interview: {str(error)}"
        )


@router.get("/{session_id}/next-question")
def get_next_question(
    session_id: str,
    db: Session = Depends(get_db)
):
    try:
        return next_question(db=db, session_id=session_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.post("/{session_id}/answers")
def submit_answer(
    session_id: str,
    request: SubmitAnswerRequest,
    db: Session = Depends(get_db)
):
    try:
        return save_answer(
            db=db,
            session_id=session_id,
            question_index=request.question_index,
            answer_text=request.answer
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except TimeoutError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))


@router.post("/{session_id}/end")
def close_interview(
    session_id: str,
    request: EndInterviewRequest,
    db: Session = Depends(get_db)
):
    try:
        result = end_interview(db=db, session_id=session_id)
        if request.reason:
            result["end_reason"] = request.reason
        return result
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.post("/{session_id}/live-evaluation")
def create_live_evaluation(
    session_id: str,
    db: Session = Depends(get_db)
):
    """Return a provisional AI score from all answers saved so far.

    This snapshot is deliberately not persisted as the final evaluation.
    Skipped and not-yet-reached questions are tracked separately and excluded
    from scoring.
    """
    try:
        interview = get_interview_or_raise(db, session_id)
        questions = interview.questions or []
        processed_rows = get_saved_answers(db, session_id)
        answered_rows = [
            item for item in processed_rows
            if isinstance(item.answer, str) and item.answer.strip()
        ]
        skipped_count = len(processed_rows) - len(answered_rows)
        pending_count = max(0, len(questions) - len(processed_rows))

        if not answered_rows:
            raise HTTPException(
                status_code=409,
                detail="Your first saved answer is needed before the live report can score your performance."
            )

        answers = [
            {
                "question_index": item.question_index,
                "question": item.question,
                "answer": item.answer,
                "stage": item.stage
            }
            for item in answered_rows
        ]

        report = evaluate_live_interview(
            target_role=interview.target_role,
            answers=answers,
            questions_total=len(questions),
            questions_skipped=skipped_count,
            questions_pending=pending_count
        )
        report["is_provisional"] = interview.status == "in_progress"

        return {
            "success": True,
            "session_id": session_id,
            "questions_answered": len(answered_rows),
            "report": report
        }

    except HTTPException:
        db.rollback()
        raise
    except LookupError as error:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error))
    except RuntimeError as error:
        db.rollback()
        raise HTTPException(status_code=503, detail=str(error))
    except Exception as error:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Live evaluation failed: {str(error)}")


@router.post("/{session_id}/evaluate")
def create_evaluation(
    session_id: str,
    db: Session = Depends(get_db)
):
    """Create and persist the final report after a completed or ended session."""
    try:
        interview = get_interview_or_raise(db, session_id)

        if interview.status not in {"completed", "ended"}:
            raise HTTPException(
                status_code=409,
                detail="Finish or end the interview before generating the final report."
            )

        questions = interview.questions or []
        processed_rows = get_saved_answers(db, session_id)
        if interview.status == "completed" and len(processed_rows) != len(questions):
            raise HTTPException(
                status_code=409,
                detail="Some interview questions have not yet been answered or skipped."
            )

        answered_rows = [
            item for item in processed_rows
            if isinstance(item.answer, str) and item.answer.strip()
        ]
        skipped_count = len(processed_rows) - len(answered_rows)
        pending_count = max(0, len(questions) - len(processed_rows))

        if answered_rows:
            answers = [
                {
                    "question_index": item.question_index,
                    "question": item.question,
                    "answer": item.answer,
                    "stage": item.stage
                }
                for item in answered_rows
            ]
            report = evaluate_interview(
                target_role=interview.target_role,
                questions=questions,
                answers=answers,
                questions_skipped=skipped_count,
                questions_pending=pending_count
            )
        else:
            # Do not invent a numeric score when no candidate answer exists.
            report = {
                "overall_score": None,
                "scores": {},
                "strengths": [],
                "improvements": [
                    "No answer was submitted for evaluation. Try answering at least one question in your next practice session."
                ],
                "answer_feedback": [],
                "summary": "No candidate answer was available to score in this session. The report records the session outcome but does not assign a performance score.",
                "evaluation_scope": "partial",
                "questions_answered": 0,
                "questions_skipped": skipped_count,
                "questions_pending": pending_count,
                "questions_total": len(questions),
                "no_answers": True
            }

        report["is_provisional"] = False
        evaluation = db.query(InterviewEvaluation).filter(
            InterviewEvaluation.session_id == session_id
        ).first()

        if evaluation:
            evaluation.report = report
            evaluation.created_at = datetime.now(timezone.utc)
        else:
            evaluation = InterviewEvaluation(
                session_id=session_id,
                report=report
            )
            db.add(evaluation)

        db.commit()
        db.refresh(evaluation)

        return {
            "success": True,
            "session_id": session_id,
            "evaluation_saved": True,
            "created_at": evaluation.created_at.isoformat(),
            "report": evaluation.report
        }

    except HTTPException:
        db.rollback()
        raise
    except LookupError as error:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error))
    except RuntimeError as error:
        db.rollback()
        raise HTTPException(status_code=503, detail=str(error))
    except Exception as error:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {str(error)}")


@router.get("/{session_id}/evaluation")
def get_evaluation(
    session_id: str,
    db: Session = Depends(get_db)
):
    try:
        interview = get_interview_or_raise(db, session_id)
        evaluation = db.query(InterviewEvaluation).filter(
            InterviewEvaluation.session_id == session_id
        ).first()

        if not evaluation:
            raise HTTPException(
                status_code=404,
                detail="Evaluation report has not been generated yet."
            )

        return {
            "success": True,
            "session_id": session_id,
            "target_role": interview.target_role,
            "created_at": evaluation.created_at.isoformat(),
            "report": evaluation.report
        }
    except HTTPException:
        raise
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/{session_id}/report.pdf")
def download_interview_report(
    session_id: str,
    db: Session = Depends(get_db)
):
    """Download the saved final evaluation as a candidate-friendly PDF."""
    try:
        interview = get_interview_or_raise(db, session_id)
        evaluation = db.query(InterviewEvaluation).filter(
            InterviewEvaluation.session_id == session_id
        ).first()
        if not evaluation:
            raise HTTPException(
                status_code=409,
                detail="The final report is not ready yet. Finish the interview and wait for evaluation."
            )

        pdf_bytes = build_interview_report_pdf(
            target_role=interview.target_role,
            created_at=evaluation.created_at,
            report=evaluation.report or {}
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="interview-coach-report.pdf"',
                "Cache-Control": "no-store"
            }
        )
    except HTTPException:
        raise
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Could not create PDF report: {str(error)}")


@router.get("/{session_id}")
def get_interview(
    session_id: str,
    db: Session = Depends(get_db)
):
    try:
        interview = get_interview_or_raise(db, session_id)
        processed_rows = get_saved_answers(db, session_id)
        answered_rows = [
            item for item in processed_rows
            if isinstance(item.answer, str) and item.answer.strip()
        ]
        skipped_count = len(processed_rows) - len(answered_rows)

        return {
            "session_id": interview.id,
            "target_role": interview.target_role,
            "status": interview.status,
            "current_stage": interview.current_stage,
            "questions": interview.questions,
            "answers": [
                {
                    "question_index": item.question_index,
                    "question": item.question,
                    "answer": item.answer,
                    "answer_status": (
                        "answered" if (item.answer or "").strip() else "skipped"
                    ),
                    "stage": item.stage,
                    "created_at": item.created_at.isoformat()
                }
                for item in processed_rows
            ],
            "answers_saved": len(answered_rows),
            "questions_processed": len(processed_rows),
            "questions_skipped": skipped_count,
            "questions_total": len(interview.questions or []),
            "created_at": interview.created_at.isoformat()
        }
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))
