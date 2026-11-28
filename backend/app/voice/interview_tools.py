import asyncio
import re
from typing import Any

from pipecat.frames.frames import (
    EndWorkerFrame,
    FunctionCallResultProperties,
    TTSSpeakFrame,
)
from pipecat.services.llm_service import FunctionCallParams

from app.db.session import SessionLocal
from app.models.interview import InterviewAnswer
from app.services.answer_validation import is_non_answer

from app.services.interview_service import (
    next_question as get_next_question,
    save_answer as persist_answer,
    skip_question as persist_skip_question,
    get_interview_or_raise,
)
from app.services.adaptive_followup_agent import (
    decide_follow_up,
    AdaptiveAssessmentUnavailable,
    MAX_FOLLOW_UPS_PER_QUESTION,
)


SKIP_REQUEST_PATTERNS = [
    re.compile(r"\b(skip|pass on)\b.*\b(question|this|it|one)\b", re.I),
    re.compile(r"\b(next question|next one|move on|go to the next)\b", re.I),
    re.compile(r"\b(give|ask) me the next question\b", re.I),
    re.compile(r"\bcan we move on\b", re.I),
]

REPEAT_REQUEST_PATTERNS = [
    re.compile(r"\b(repeat|say)\b.*\b(question|that|it|again)\b", re.I),
    re.compile(r"\b(say that again|one more time|could you repeat)\b", re.I),
    re.compile(r"\bwhat was the question\b", re.I),
]

HINT_OR_EXPLANATION_PATTERNS = [
    re.compile(r"\b(hint|clue)\b", re.I),
    re.compile(r"\b(explain|clarify|rephrase|simplify)\b.*\b(question|it|that|this)\b", re.I),
    re.compile(r"\bwhat does (the question|that|this) mean\b", re.I),
    re.compile(r"\bi don't understand\b", re.I),
]


def get_session_id(params: FunctionCallParams) -> str:
    """Retrieve the PostgreSQL interview ID for this voice connection."""
    resources = params.app_resources

    if not isinstance(resources, dict):
        raise RuntimeError("Voice session resources are missing.")

    session_id = resources.get("session_id")
    if not isinstance(session_id, str) or not session_id.strip():
        raise RuntimeError("Interview session ID is missing.")

    return session_id.strip()


def get_latest_user_transcript(
    params: FunctionCallParams,
) -> tuple[str, int | None]:
    """Return the latest candidate transcript and its context index."""
    messages = params.context.messages

    for index in range(len(messages) - 1, -1, -1):
        message = messages[index]

        if isinstance(message, dict):
            role = message.get("role")
            content = message.get("content", "")
        else:
            role = getattr(message, "role", None)
            content = getattr(message, "content", "")

        if role != "user":
            continue

        if isinstance(content, str):
            return content.strip(), index

        if isinstance(content, list):
            text_parts = []
            for part in content:
                if isinstance(part, str):
                    text_parts.append(part)
                elif isinstance(part, dict) and part.get("type") == "text":
                    text_parts.append(part.get("text", ""))
                else:
                    text_value = getattr(part, "text", None)
                    if isinstance(text_value, str):
                        text_parts.append(text_value)

            return " ".join(text_parts).strip(), index

    return "", None


def classify_control_request(text: str) -> str | None:
    """Recognize spoken navigation/clarification commands as non-answers."""
    if any(pattern.search(text) for pattern in SKIP_REQUEST_PATTERNS):
        return "skip"
    if any(pattern.search(text) for pattern in REPEAT_REQUEST_PATTERNS):
        return "repeat"
    if any(pattern.search(text) for pattern in HINT_OR_EXPLANATION_PATTERNS):
        return "clarify"
    return None


async def return_tool_result(
    params: FunctionCallParams,
    result: dict[str, Any],
    run_llm: bool = False,
) -> None:
    """Return a tool result, optionally allowing the LLM to reply naturally."""
    await params.result_callback(
        result,
        properties=FunctionCallResultProperties(run_llm=run_llm),
    )


async def speak_directly(llm, text: str) -> None:
    """Send application-controlled speech directly to the TTS service."""
    frame = TTSSpeakFrame(
        text=text,
        append_to_context=True,
    )
    frame.interruptible = False
    await llm.push_frame(frame)


def get_current_question(db, session_id: str) -> dict:
    return get_next_question(db=db, session_id=session_id)


async def repeat_question(
    params: FunctionCallParams,
) -> None:
    """Repeat the currently unanswered question without advancing it."""
    session_id = get_session_id(params)
    db = SessionLocal()

    try:
        current = get_current_question(db, session_id)
        pending = params.app_resources.get("pending_interview_answer", {})
        active_prompt = (
            pending.get("active_follow_up_question")
            if isinstance(pending, dict) else None
        )

        await return_tool_result(params, {
            "success": not current.get("finished", False),
            "command": "repeat_question",
            "question_index": current.get("question_index"),
        })

        if current.get("finished"):
            await speak_directly(
                params.llm,
                current.get("message", "This interview is no longer active."),
            )
            return

        await speak_directly(
            params.llm,
            "Of course. Here is the same question again. "
            + (active_prompt or current["question"]),
        )

    except Exception as error:
        db.rollback()
        print("Repeat question failed:", repr(error))
        await return_tool_result(params, {
            "success": False,
            "command": "repeat_question",
            "error": str(error),
        })
        await speak_directly(
            params.llm,
            "I could not retrieve the current question. Please try again.",
        )
    finally:
        db.close()


async def skip_question(
    params: FunctionCallParams,
) -> None:
    """Mark the current question as skipped and speak the next one."""
    session_id = get_session_id(params)
    resources = params.app_resources
    resources.pop("pending_interview_answer", None)
    db = SessionLocal()

    try:
        result = persist_skip_question(
            db=db,
            session_id=session_id,
        )

        await return_tool_result(params, {
            "success": True,
            "command": "skip_question",
            "question_skipped": result["question_skipped"],
            "answers_saved": result["answers_saved"],
            "questions_skipped": result["questions_skipped"],
            "questions_total": result["questions_total"],
            "status": result["status"],
        })

        if result["status"] == "completed":
            await speak_directly(
                params.llm,
                "Okay, that question has been skipped. That was the final "
                "question, so the interview is now complete. Your answered "
                "questions have been saved for feedback.",
            )
            await params.llm.push_frame(
                EndWorkerFrame(reason="Interview completed after final question skip")
            )
            return

        next_item = result.get("next_question")
        if (
            isinstance(next_item, dict)
            and not next_item.get("finished")
            and next_item.get("question")
        ):
            await speak_directly(
                params.llm,
                "Okay, I have marked that question as skipped. "
                "Let's move to the next question. "
                + next_item["question"],
            )
        else:
            await speak_directly(
                params.llm,
                "That question has been skipped, but I could not load the next one. "
                "Please check your interview session.",
            )

    except TimeoutError:
        db.rollback()
        await return_tool_result(params, {
            "success": False,
            "command": "skip_question",
            "error": "The interview time limit has been reached.",
        })
        await speak_directly(
            params.llm,
            "The interview time limit has been reached.",
        )
    except Exception as error:
        db.rollback()
        print("Skip question failed:", repr(error))
        await return_tool_result(params, {
            "success": False,
            "command": "skip_question",
            "error": str(error),
        })
        await speak_directly(
            params.llm,
            "I could not skip that question. Please try again.",
        )
    finally:
        db.close()


async def save_answer(
    params: FunctionCallParams,
) -> None:
    """Collect a response, ask bounded adaptive probes, then persist it once."""
    session_id = get_session_id(params)
    transcript, message_index = get_latest_user_transcript(params)
    resources = params.app_resources

    # Navigation and clarification utterances must never become answer text.
    control_request = classify_control_request(transcript)
    if control_request == "skip":
        await skip_question(params)
        return
    if control_request == "repeat":
        await repeat_question(params)
        return
    if control_request == "clarify":
        await return_tool_result(params, {
            "success": True,
            "answer_saved": False,
            "reason": "The candidate requested a hint or question clarification. Do not save this as an answer. Respond helpfully without revealing the complete answer.",
        }, run_llm=True)
        return

    db = SessionLocal()
    try:
        current_question = get_current_question(db, session_id)
        if not transcript or is_non_answer(
            transcript,
            current_question.get("question", "") if isinstance(current_question, dict) else "",
        ):
            if message_index is not None:
                resources["last_processed_user_message_index"] = message_index
            await return_tool_result(params, {
                "success": False,
                "answer_saved": False,
                "question_advanced": False,
                "reason": "No substantive interview answer was detected. The current question remains active.",
            })
            if not current_question.get("finished"):
                pending = resources.get("pending_interview_answer", {})
                repeat_text = (
                    pending.get("active_follow_up_question")
                    if isinstance(pending, dict) else None
                ) or current_question["question"]
                await speak_directly(
                    params.llm,
                    "Please answer the interview prompt in your own words. " + repeat_text,
                )
            else:
                await speak_directly(params.llm, "This interview is no longer accepting answers.")
            return

        if current_question.get("finished") or not current_question.get("question"):
            await return_tool_result(params, {
                "success": False,
                "answer_saved": False,
                "reason": "There is no active question to answer.",
            })
            await speak_directly(params.llm, "This interview is no longer accepting answers.")
            return

        question_index = int(current_question.get("question_index", 0))
        if (
            message_index is not None
            and resources.get("last_processed_user_message_index") == message_index
        ):
            await return_tool_result(params, {
                "success": False,
                "answer_saved": False,
                "reason": "This speech turn has already been processed.",
            })
            await speak_directly(params.llm, "I have already processed that response. Please continue with the current question.")
            return

        pending = resources.get("pending_interview_answer")
        if not isinstance(pending, dict) or pending.get("question_index") != question_index:
            pending = {
                "question_index": question_index,
                "initial_answer": transcript,
                "follow_up_count": 0,
                "follow_up_pairs": [],
                "active_follow_up_question": None,
            }
        else:
            pending = dict(pending)
            pairs = list(pending.get("follow_up_pairs", []))
            active_follow_up = pending.get("active_follow_up_question")
            if active_follow_up:
                pairs.append({
                    "question": active_follow_up,
                    "answer": transcript,
                })
            pending["follow_up_pairs"] = pairs
            pending["active_follow_up_question"] = None

        # Compose a grounded transcript for the adaptive graph and, ultimately,
        # the evaluator. Initial and follow-up answers remain attached to the
        # original base question in PostgreSQL.
        follow_up_pairs = pending.get("follow_up_pairs", [])
        if not follow_up_pairs:
            combined_answer = pending.get("initial_answer", transcript)
        else:
            answer_parts = [f"Initial answer:\n{pending.get('initial_answer', transcript)}"]
            for pair_index, pair in enumerate(follow_up_pairs, start=1):
                answer_parts.append(
                    f"Follow-up question {pair_index}: {pair.get('question', '')}\n"
                    f"Candidate follow-up response {pair_index}: {pair.get('answer', '')}"
                )
            combined_answer = "\n\n".join(answer_parts)
        follow_up_count = int(pending.get("follow_up_count", 0))
        resources["pending_interview_answer"] = pending

        interview = get_interview_or_raise(db, session_id)
        adaptive_result = await asyncio.to_thread(
            decide_follow_up,
            target_role=interview.target_role,
            question=current_question.get("question", ""),
            why_relevant=current_question.get("why_relevant", ""),
            candidate_answer=combined_answer,
            follow_up_count=follow_up_count,
            max_follow_ups=MAX_FOLLOW_UPS_PER_QUESTION,
        )

        if adaptive_result.get("decision") == "follow_up" and adaptive_result.get("follow_up_question"):
            follow_up_question = adaptive_result["follow_up_question"]
            pending["follow_up_count"] = follow_up_count + 1
            pending["active_follow_up_question"] = follow_up_question
            resources["pending_interview_answer"] = pending
            if message_index is not None:
                resources["last_processed_user_message_index"] = message_index

            await return_tool_result(params, {
                "success": True,
                "answer_saved": False,
                "follow_up_asked": True,
                "follow_up_number": follow_up_count + 1,
                "follow_up_limit": MAX_FOLLOW_UPS_PER_QUESTION,
                "question_index": question_index,
                "message": "The answer is being clarified. The original answer has not been committed yet.",
            })
            await speak_directly(
                params.llm,
                "Thank you. Let me ask one focused follow-up question. "
                "Follow-up question: " + follow_up_question,
            )
            return

        # The adaptive assessor explicitly decided no further probe is needed.
        # Save the initial answer and its follow-up exchanges as one evidence record.
        answer_to_save = combined_answer
        try:
            result = persist_answer(
                db=db,
                session_id=session_id,
                question_index=question_index,
                answer_text=answer_to_save,
            )
        except Exception:
            db.rollback()
            raise

        resources.pop("pending_interview_answer", None)
        if message_index is not None:
            resources["last_processed_user_message_index"] = message_index
            resources["last_saved_user_message_index"] = message_index

        await return_tool_result(params, {
            "success": True,
            "answer_saved": True,
            "answers_saved": result["answers_saved"],
            "questions_processed": result["questions_processed"],
            "questions_skipped": result["questions_skipped"],
            "questions_total": result["questions_total"],
            "follow_ups_asked": follow_up_count,
            "status": result["status"],
        })

        if result["status"] == "completed":
            await speak_directly(
                params.llm,
                "Thank you for completing the interview. All your answers "
                "have been saved. Any questions you skipped will not be "
                "included in answer scoring. Your practice interview is complete.",
            )
            await params.llm.push_frame(
                EndWorkerFrame(reason="Interview completed")
            )
            return

        next_item = result.get("next_question")
        if (
            isinstance(next_item, dict)
            and not next_item.get("finished")
            and next_item.get("question")
        ):
            await speak_directly(
                params.llm,
                "Thank you for your answer. Here is your next question. "
                + next_item["question"],
            )
        else:
            await speak_directly(
                params.llm,
                "Your answer was saved, but I could not retrieve the next question. Please check your session.",
            )

    except AdaptiveAssessmentUnavailable as error:
        db.rollback()
        # No answer is committed when the assessment service cannot decide.
        # Clear the uncommitted in-memory draft so the candidate can repeat it.
        resources.pop("pending_interview_answer", None)
        if message_index is not None:
            resources["last_processed_user_message_index"] = message_index
        await return_tool_result(params, {
            "success": False,
            "answer_saved": False,
            "question_advanced": False,
            "assessment_unavailable": True,
            "error": str(error),
        })
        await speak_directly(
            params.llm,
            "I could not assess that answer just now because the AI evaluation service is unavailable. "
            "I have not saved it or moved to the next question. Please repeat your answer, or ask to skip this question.",
        )
    except TimeoutError:
        db.rollback()
        resources.pop("pending_interview_answer", None)
        await return_tool_result(params, {
            "success": False,
            "answer_saved": False,
            "error": "The interview time limit has been reached.",
        })
        await speak_directly(params.llm, "The interview time limit has been reached.")
    except Exception as error:
        db.rollback()
        print("Interview answer/adaptive follow-up failed:", repr(error))
        await return_tool_result(params, {
            "success": False,
            "answer_saved": False,
            "question_advanced": False,
            "error": str(error),
        })
        await speak_directly(
            params.llm,
            "I could not save that response. Please answer the current question again.",
        )
    finally:
        db.close()


def get_interview_tools():
    """Expose answer-saving and navigation tools to the interviewer LLM."""
    return [
        save_answer,
        skip_question,
        repeat_question,
    ]
