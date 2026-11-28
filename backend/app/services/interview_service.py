from datetime import datetime, timezone, timedelta
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.interview import InterviewSession, InterviewAnswer


OPENING_MESSAGE = (
    "Welcome to your AI mock interview. "
    "I am an AI interview coach. This is a practice session, "
    "and your text answers will be saved for feedback. "
    "You can end the interview whenever you need."
)


def get_interview_or_raise(
    db: Session,
    session_id: str
) -> InterviewSession:
    interview = db.query(InterviewSession).filter(
        InterviewSession.id == session_id
    ).first()

    if not interview:
        raise LookupError("Interview session not found.")

    return interview


def get_saved_answers(
    db: Session,
    session_id: str
) -> list[InterviewAnswer]:
    """Return all processed question slots, including skipped questions.

    A skipped question is represented by an InterviewAnswer row whose
    answer is an empty string. This preserves ordering without a schema
    migration and keeps skipped questions out of evaluation scoring.
    """
    return (
        db.query(InterviewAnswer)
        .filter(InterviewAnswer.session_id == session_id)
        .order_by(InterviewAnswer.question_index.asc())
        .all()
    )


def get_answered_answers(
    db: Session,
    session_id: str
) -> list[InterviewAnswer]:
    """Return only questions with a non-empty candidate response."""
    return [
        item for item in get_saved_answers(db, session_id)
        if isinstance(item.answer, str) and item.answer.strip()
    ]


def get_time_remaining(
    interview: InterviewSession
) -> int:
    created_at = interview.created_at

    if created_at is None:
        return settings.interview_duration_minutes * 60

    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    deadline = created_at + timedelta(
        minutes=settings.interview_duration_minutes
    )

    remaining = (deadline - datetime.now(timezone.utc)).total_seconds()
    return max(0, int(remaining))


def get_stage_for_question(question: dict) -> str:
    section = question.get("section", "general")

    if section == "resume_specific":
        return "resume_questions"

    if section in {
        "role_specific",
        "resume_to_job_connection"
    }:
        return "role_questions"

    if section == "behavioral":
        return "behavioral_questions"

    return "general_questions"


def _check_interview_can_progress(
    db: Session,
    interview: InterviewSession
) -> None:
    if interview.status != "in_progress":
        raise ValueError("This interview is not accepting responses.")

    if get_time_remaining(interview) <= 0:
        interview.status = "ended"
        interview.current_stage = "closing"
        db.commit()
        raise TimeoutError("The interview time limit has been reached.")


def create_interview_session(
    db: Session,
    target_role: str,
    resume_document_id: str,
    job_description_document_id: str,
    questions: list[dict]
) -> dict:
    if not questions:
        raise ValueError("Cannot create an interview without questions.")

    interview = InterviewSession(
        id=str(uuid4()),
        target_role=target_role,
        resume_document_id=resume_document_id,
        job_description_document_id=job_description_document_id,
        status="in_progress",
        current_stage="intro",
        questions=questions
    )

    try:
        db.add(interview)
        db.commit()
        db.refresh(interview)

        first_question = next_question(
            db=db,
            session_id=interview.id
        )

        return {
            "session_id": interview.id,
            "target_role": interview.target_role,
            "status": interview.status,
            "current_stage": interview.current_stage,
            "questions_count": len(questions),
            "duration_minutes": settings.interview_duration_minutes,
            "opening_message": OPENING_MESSAGE,
            "next_question": first_question
        }

    except Exception:
        db.rollback()
        raise


def next_question(
    db: Session,
    session_id: str
) -> dict:
    interview = get_interview_or_raise(db, session_id)

    if interview.status != "in_progress":
        return {
            "finished": True,
            "status": interview.status,
            "message": "This interview is no longer in progress."
        }

    time_remaining = get_time_remaining(interview)

    if time_remaining <= 0:
        interview.status = "ended"
        interview.current_stage = "closing"
        db.commit()

        return {
            "finished": True,
            "status": "ended",
            "message": "The interview time limit has been reached."
        }

    questions = interview.questions or []
    processed_questions = get_saved_answers(db, session_id)
    question_index = len(processed_questions)

    if question_index >= len(questions):
        interview.status = "completed"
        interview.current_stage = "closing"
        db.commit()

        return {
            "finished": True,
            "status": "completed",
            "message": "All interview questions have been processed."
        }

    question = questions[question_index]
    stage = get_stage_for_question(question)

    if interview.current_stage != stage:
        interview.current_stage = stage
        db.commit()

    return {
        "finished": False,
        "session_id": session_id,
        "question_index": question_index,
        "total_questions": len(questions),
        "stage": stage,
        "section": question.get("section"),
        "question": question.get("question"),
        "why_relevant": question.get("why_relevant"),
        "time_remaining_seconds": time_remaining
    }


def save_answer(
    db: Session,
    session_id: str,
    question_index: int,
    answer_text: str
) -> dict:
    interview = get_interview_or_raise(db, session_id)
    _check_interview_can_progress(db, interview)

    questions = interview.questions or []
    if question_index < 0 or question_index >= len(questions):
        raise ValueError("Invalid question index.")

    processed_questions = get_saved_answers(db, session_id)
    expected_index = len(processed_questions)

    if question_index != expected_index:
        raise ValueError(
            f"Expected question index {expected_index}. "
            "Questions must be answered or skipped in order."
        )

    cleaned_answer = (answer_text or "").strip()
    if not cleaned_answer:
        raise ValueError("Answer cannot be empty. Use skip_question to skip it.")

    selected_question = questions[question_index]
    answer_record = InterviewAnswer(
        session_id=session_id,
        question_index=question_index,
        question=selected_question.get("question", ""),
        answer=cleaned_answer,
        stage=selected_question.get("section", "general")
    )

    try:
        db.add(answer_record)
        db.flush()

        processed_count = expected_index + 1
        if processed_count >= len(questions):
            interview.status = "completed"
            interview.current_stage = "closing"
        else:
            interview.current_stage = get_stage_for_question(
                questions[processed_count]
            )

        db.commit()

        result = {
            "session_id": session_id,
            "answer_saved": True,
            "question_skipped": False,
            "answers_saved": len(get_answered_answers(db, session_id)),
            "questions_processed": processed_count,
            "questions_skipped": processed_count - len(get_answered_answers(db, session_id)),
            "questions_total": len(questions),
            "status": interview.status,
            "current_stage": interview.current_stage
        }

        if interview.status == "in_progress":
            result["next_question"] = next_question(db, session_id)
        else:
            result["next_question"] = None

        return result

    except Exception:
        db.rollback()
        raise


def skip_question(
    db: Session,
    session_id: str
) -> dict:
    """Mark the current question as skipped and advance one question.

    The database row uses an empty answer string as the skipped marker.
    It still occupies the question index, so subsequent answers remain
    attached to the correct questions.
    """
    interview = get_interview_or_raise(db, session_id)
    _check_interview_can_progress(db, interview)

    questions = interview.questions or []
    processed_questions = get_saved_answers(db, session_id)
    question_index = len(processed_questions)

    if question_index >= len(questions):
        interview.status = "completed"
        interview.current_stage = "closing"
        db.commit()
        return {
            "session_id": session_id,
            "question_skipped": False,
            "status": "completed",
            "questions_total": len(questions),
            "questions_processed": question_index,
            "answers_saved": len(get_answered_answers(db, session_id)),
            "questions_skipped": sum(
                1 for item in processed_questions if not (item.answer or "").strip()
            ),
            "next_question": None
        }

    selected_question = questions[question_index]

    skip_record = InterviewAnswer(
        session_id=session_id,
        question_index=question_index,
        question=selected_question.get("question", ""),
        answer="",
        stage=selected_question.get("section", "general")
    )

    try:
        db.add(skip_record)
        db.flush()

        processed_count = question_index + 1
        if processed_count >= len(questions):
            interview.status = "completed"
            interview.current_stage = "closing"
        else:
            interview.current_stage = get_stage_for_question(
                questions[processed_count]
            )

        db.commit()

        all_slots = get_saved_answers(db, session_id)
        answered_count = sum(
            1 for item in all_slots if (item.answer or "").strip()
        )
        skipped_count = len(all_slots) - answered_count

        result = {
            "session_id": session_id,
            "question_skipped": True,
            "skipped_question_index": question_index,
            "answers_saved": answered_count,
            "questions_processed": len(all_slots),
            "questions_skipped": skipped_count,
            "questions_total": len(questions),
            "status": interview.status,
            "current_stage": interview.current_stage,
            "next_question": None
        }

        if interview.status == "in_progress":
            result["next_question"] = next_question(db, session_id)

        return result

    except Exception:
        db.rollback()
        raise


def end_interview(
    db: Session,
    session_id: str
) -> dict:
    interview = get_interview_or_raise(db, session_id)

    if interview.status == "in_progress":
        interview.status = "ended"
        interview.current_stage = "closing"
        db.commit()

    processed = get_saved_answers(db, session_id)
    answered_count = sum(
        1 for item in processed if (item.answer or "").strip()
    )
    skipped_count = len(processed) - answered_count

    return {
        "session_id": session_id,
        "status": interview.status,
        "answers_saved": answered_count,
        "questions_processed": len(processed),
        "questions_skipped": skipped_count,
        "questions_total": len(interview.questions or []),
        "message": "Interview session has been closed."
    }
