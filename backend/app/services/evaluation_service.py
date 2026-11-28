import json

from groq import Groq

from app.core.config import settings


SCORE_CATEGORIES = [
    "technical_knowledge",
    "problem_solving",
    "communication",
    "role_alignment"
]


def validate_score(value, field_name):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer.")

    if not 0 <= value <= 100:
        raise ValueError(f"{field_name} must be between 0 and 100.")

    return value


def validate_report(
    report: dict,
    answers: list,
    total_questions: int,
    questions_skipped: int | None = None,
    questions_pending: int | None = None
) -> dict:
    if not isinstance(report, dict):
        raise ValueError("Evaluation response must be a JSON object.")

    scores = report.get("scores")
    if not isinstance(scores, dict):
        raise ValueError("Evaluation scores are missing.")

    validated_scores = {}
    for category in SCORE_CATEGORIES:
        if category not in scores:
            raise ValueError(f"Missing score: {category}")
        validated_scores[category] = validate_score(
            scores[category], category
        )

    strengths = report.get("strengths")
    improvements = report.get("improvements")

    for name, items in [
        ("strengths", strengths),
        ("improvements", improvements)
    ]:
        if (
            not isinstance(items, list)
            or len(items) != 3
            or not all(
                isinstance(item, str) and item.strip()
                for item in items
            )
        ):
            raise ValueError(
                f"The evaluation must contain exactly three {name}."
            )

    feedback = report.get("answer_feedback")
    if not isinstance(feedback, list) or len(feedback) != len(answers):
        raise ValueError(
            "Feedback must be provided for every submitted answer."
        )

    validated_feedback = []
    for index, item in enumerate(feedback):
        if not isinstance(item, dict):
            raise ValueError("Invalid answer feedback format.")

        required_fields = [
            "score",
            "what_went_well",
            "what_to_improve",
            "suggested_answer"
        ]

        for field in required_fields:
            if field not in item:
                raise ValueError(f"Missing answer feedback field: {field}")

        for field in [
            "what_went_well",
            "what_to_improve",
            "suggested_answer"
        ]:
            if not isinstance(item[field], str) or not item[field].strip():
                raise ValueError(f"Invalid answer feedback: {field}")

        validated_feedback.append({
            "question_index": answers[index].get("question_index"),
            "question": answers[index]["question"],
            "score": validate_score(
                item["score"], f"answer_feedback[{index}].score"
            ),
            "what_went_well": item["what_went_well"].strip(),
            "what_to_improve": item["what_to_improve"].strip(),
            "suggested_answer": item["suggested_answer"].strip()
        })

    summary = report.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("Evaluation summary is missing.")

    overall_score = int(
        sum(validated_scores.values()) / len(SCORE_CATEGORIES) + 0.5
    )

    answered_count = len(answers)
    if questions_skipped is None:
        skipped_count = max(0, total_questions - answered_count)
    else:
        skipped_count = max(0, min(int(questions_skipped), total_questions - answered_count))

    if questions_pending is None:
        pending_count = max(0, total_questions - answered_count - skipped_count)
    else:
        pending_count = max(
            0,
            min(int(questions_pending), total_questions - answered_count - skipped_count)
        )

    return {
        "overall_score": overall_score,
        "scores": validated_scores,
        "strengths": [item.strip() for item in strengths],
        "improvements": [item.strip() for item in improvements],
        "answer_feedback": validated_feedback,
        "summary": summary.strip(),
        "evaluation_scope": (
            "complete" if answered_count == total_questions else "partial"
        ),
        "questions_answered": answered_count,
        "questions_skipped": skipped_count,
        "questions_pending": pending_count,
        "questions_total": total_questions
    }


def evaluate_interview(
    target_role: str,
    questions: list,
    answers: list,
    questions_skipped: int | None = None,
    questions_pending: int | None = None
) -> dict:
    if not settings.groq_api_key:
        raise RuntimeError(
            "Groq API key is missing. Check backend/.env."
        )

    if not answers:
        raise ValueError(
            "No answered questions are available for evaluation. "
            "Skipped questions are not scored."
        )

    if not questions:
        raise ValueError("No interview questions are available.")

    if len(answers) > len(questions):
        raise ValueError(
            "Answered question count exceeds the interview question count."
        )

    transcript = []
    for item in answers:
        answer_text = item.get("answer", "")
        if not isinstance(answer_text, str) or not answer_text.strip():
            continue

        transcript.append({
            "question_index": int(item.get("question_index", 0)),
            "question_number": int(item.get("question_index", 0)) + 1,
            "question": item["question"],
            "candidate_answer": answer_text.strip(),
            "stage": item.get("stage", "general")
        })

    if not transcript:
        raise ValueError(
            "No valid candidate answers were found. Skipped questions are not scored."
        )

    answered_count = len(transcript)
    if questions_skipped is None:
        skipped_count = max(0, len(questions) - answered_count)
    else:
        skipped_count = max(0, min(int(questions_skipped), len(questions) - answered_count))
    if questions_pending is None:
        pending_count = max(0, len(questions) - answered_count - skipped_count)
    else:
        pending_count = max(0, min(int(questions_pending), len(questions) - answered_count - skipped_count))
    is_partial = answered_count < len(questions)

    scope_instruction = (
        "This is a PARTIAL interview. "
        f"The candidate answered {answered_count} of {len(questions)} questions, "
        f"explicitly skipped {skipped_count}, and has {pending_count} question(s) "
        "that were not reached or processed. Evaluate only the answers supplied. "
        "Do not penalize skipped or not-reached questions and do not invent "
        "answers for missing questions. Clearly state that scores are based "
        "only on the answered questions."
        if is_partial
        else
        "This is a completed interview. Evaluate the full submitted transcript."
    )

    prompt = f"""
You are a fair and evidence-based AI interview practice evaluator.

TARGET ROLE:
{target_role}

EVALUATION SCOPE:
{scope_instruction}

GENERATED INTERVIEW QUESTIONS:
{json.dumps(questions, ensure_ascii=False)}

ACTUAL CANDIDATE ANSWERS (ONLY THESE ARE TO BE SCORED):
{json.dumps(transcript, ensure_ascii=False)}

Evaluate the candidate's actual submitted answers only.
A question missing from the actual candidate answers was skipped or not answered.
Never assign a score or answer feedback to a skipped question.
Never treat a skipped question as an incorrect answer.

Return ONLY valid JSON using exactly this structure:

{{
    "scores": {{
        "technical_knowledge": 0,
        "problem_solving": 0,
        "communication": 0,
        "role_alignment": 0
    }},
    "strengths": [
        "Specific strength 1",
        "Specific strength 2",
        "Specific strength 3"
    ],
    "improvements": [
        "Specific improvement 1",
        "Specific improvement 2",
        "Specific improvement 3"
    ],
    "answer_feedback": [
        {{
            "score": 0,
            "what_went_well": "Specific positive feedback",
            "what_to_improve": "Specific improvement",
            "suggested_answer": "Improved answer based only on actual candidate experience"
        }}
    ],
    "summary": "Constructive overall feedback"
}}

SCORING RUBRIC (apply consistently to the evidence in each submitted answer):

- technical_knowledge: factual correctness, understanding of the technologies,
  implementation details, and ability to explain why an approach was chosen.
- problem_solving: decomposition of the problem, reasoning, debugging approach,
  validation/testing, and awareness of trade-offs.
- communication: whether the answer is understandable, logically ordered,
  specific, and complete enough to address the question. Do not score accent,
  voice quality, speaking speed, grammar style, or personality.
- role_alignment: how directly the demonstrated skills and examples support
  the target role and the supplied interview question.
- Each answer_feedback.score is a holistic 0–100 assessment of the answer's
  relevance, correctness, specificity, reasoning, and completeness.
- Score bands: 0–39 = little relevant evidence; 40–59 = partial evidence;
  60–79 = good evidence with gaps; 80–100 = strong, specific evidence.
  Use the full range and explain low scores with evidence from the answer.
- Treat follow-up exchanges saved with a base answer as one combined evidence
  record. Consider both the initial answer and its follow-up responses.
- Do not reward answer length by itself. A concise, technically complete answer
  can score highly; a long answer without evidence should not.

STRICT EVALUATION RULES:

1. Scores must be integers between 0 and 100.
2. Evaluate only submitted candidate answers.
3. Never invent skills, achievements, projects or experience.
4. Give feedback for every submitted answer, in the same order as the transcript.
5. Suggested answers must preserve the candidate's real experience.
6. Do not penalize concise answers when their technical substance is adequate.
7. Evaluate communication based on clarity and structure, not accent.
8. Do not make hiring or rejection decisions.
9. Never evaluate protected personal characteristics.
10. Give exactly three strengths and three improvements.
11. Do not invent evidence or claim the candidate said something they did not.
12. For a partial interview, clearly explain that scores are provisional.
13. Do not score questions that the candidate skipped or did not answer.
14. Do not treat missing answers as incorrect answers.
15. Do not create answer_feedback entries for skipped questions.
"""

    client = Groq(api_key=settings.groq_api_key)

    try:
        response = client.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You provide fair, constructive, evidence-based "
                        "interview practice feedback. Return valid JSON only."
                    )
                },
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_completion_tokens=5000
        )

        raw_content = response.choices[0].message.content
        if not raw_content:
            raise RuntimeError("Groq returned an empty evaluation.")

        generated_report = json.loads(raw_content)

        return validate_report(
            report=generated_report,
            answers=transcript,
            total_questions=len(questions),
            questions_skipped=skipped_count,
            questions_pending=pending_count
        )

    except json.JSONDecodeError as error:
        raise RuntimeError(
            "Groq returned an invalid JSON evaluation."
        ) from error

    except ValueError:
        raise

    except Exception as error:
        raise RuntimeError(
            f"Interview evaluation failed: {str(error)}"
        ) from error


def evaluate_live_interview(
    target_role: str,
    answers: list,
    questions_total: int,
    questions_skipped: int = 0,
    questions_pending: int = 0
) -> dict:
    """Produce a compact provisional report after a newly saved answer.

    This intentionally returns only category scores, concise insights and
    feedback for the latest answer. The full evaluator remains responsible
    for the final, detailed report and its saved per-answer recommendations.
    """
    if not settings.groq_api_key:
        raise RuntimeError("Groq API key is missing. Check backend/.env.")
    if not answers:
        raise ValueError("At least one saved answer is required for live feedback.")

    transcript = []
    for item in answers:
        answer_text = item.get("answer", "")
        if not isinstance(answer_text, str) or not answer_text.strip():
            continue
        transcript.append({
            "question_index": int(item.get("question_index", 0)),
            "question": item.get("question", ""),
            "answer": answer_text.strip(),
            "stage": item.get("stage", "general")
        })

    if not transcript:
        raise ValueError("No non-empty saved answer is available for live feedback.")

    latest = transcript[-1]
    prompt = f"""
You are an evidence-based interview practice evaluator. This is a provisional
progress check, not a hiring decision.

TARGET ROLE: {target_role}
QUESTIONS IN THIS INTERVIEW: {questions_total}
ANSWERS SUBMITTED: {len(transcript)}
EXPLICITLY SKIPPED: {questions_skipped}
NOT YET REACHED/PROCESSED: {questions_pending}

SAVED ANSWERS SO FAR:
{json.dumps(transcript, ensure_ascii=False)}

Evaluate only the submitted answer content. Do not penalize skipped or
not-yet-reached questions. Do not infer anything from accent, speaking speed,
voice characteristics, protected traits, or speaking time. Assess the technical
content, reasoning, answer structure, clarity, and relevance to the target role.

Use this rubric consistently:
- technical_knowledge: factual correctness, implementation understanding,
  technology choices and trade-offs.
- problem_solving: decomposition, reasoning, debugging and testing/validation.
- communication: clarity, logical structure, specificity and completeness;
  never accent, voice quality, speed or personality.
- role_alignment: relevance of demonstrated evidence to the target role.
- Answer scores: 0–39 little relevant evidence; 40–59 partial; 60–79 good
  evidence with gaps; 80–100 strong, specific evidence. Do not reward length alone.

The most recent response is the last item in the transcript. Give concise
feedback for that latest answer only, while category scores reflect all saved
answers so far. Follow-up exchanges attached to one saved base answer are one
combined evidence record.

Return valid JSON only with exactly these keys:
{{
  "scores": {{
    "technical_knowledge": 0,
    "problem_solving": 0,
    "communication": 0,
    "role_alignment": 0
  }},
  "strengths": ["specific observed strength", "another observed strength"],
  "improvements": ["specific actionable improvement", "another actionable improvement"],
  "latest_answer_feedback": {{
    "score": 0,
    "what_went_well": "evidence-based positive feedback",
    "what_to_improve": "one concrete next step"
  }},
  "summary": "A short provisional progress summary."
}}

Rules:
- Scores are integers from 0 to 100.
- Provide exactly two strengths and two improvements.
- Do not invent achievements, metrics, projects, tools or experience.
- Be constructive and specific; do not overstate certainty from a small sample.
- If only one response is available, clearly treat the scores as an early indication.
- Never make a hiring or rejection recommendation.
"""

    client = Groq(api_key=settings.groq_api_key)
    try:
        response = client.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {
                    "role": "system",
                    "content": "Return only valid JSON for fair interview practice feedback."
                },
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_completion_tokens=1500
        )
        raw_content = response.choices[0].message.content
        if not raw_content:
            raise RuntimeError("Groq returned an empty live evaluation.")
        generated = json.loads(raw_content)

        raw_scores = generated.get("scores")
        if not isinstance(raw_scores, dict):
            raise ValueError("Live evaluation scores are missing.")
        scores = {
            key: validate_score(raw_scores.get(key), key)
            for key in SCORE_CATEGORIES
        }

        def validate_insight_list(name: str) -> list[str]:
            values = generated.get(name)
            if (
                not isinstance(values, list)
                or len(values) != 2
                or not all(isinstance(value, str) and value.strip() for value in values)
            ):
                raise ValueError(f"Live evaluation must contain exactly two {name}.")
            return [value.strip() for value in values]

        strengths = validate_insight_list("strengths")
        improvements = validate_insight_list("improvements")
        feedback = generated.get("latest_answer_feedback")
        if not isinstance(feedback, dict):
            raise ValueError("Latest answer feedback is missing.")
        for key in ("what_went_well", "what_to_improve"):
            if not isinstance(feedback.get(key), str) or not feedback[key].strip():
                raise ValueError(f"Latest answer feedback is missing {key}.")
        summary = generated.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            raise ValueError("Live evaluation summary is missing.")

        latest_feedback = {
            "question_index": latest["question_index"],
            "question": latest["question"],
            "score": validate_score(feedback.get("score"), "latest_answer_feedback.score"),
            "what_went_well": feedback["what_went_well"].strip(),
            "what_to_improve": feedback["what_to_improve"].strip()
        }
        answered_count = len(transcript)
        skipped_count = max(0, int(questions_skipped))
        pending_count = max(0, int(questions_pending))

        return {
            "overall_score": int(sum(scores.values()) / len(SCORE_CATEGORIES) + 0.5),
            "scores": scores,
            "strengths": strengths,
            "improvements": improvements,
            "answer_feedback": [latest_feedback],
            "summary": summary.strip(),
            "evaluation_scope": "partial" if answered_count < questions_total else "complete",
            "is_provisional": True,
            "questions_answered": answered_count,
            "questions_skipped": skipped_count,
            "questions_pending": pending_count,
            "questions_total": questions_total
        }
    except json.JSONDecodeError as error:
        raise RuntimeError("Groq returned invalid JSON for the live evaluation.") from error
    except ValueError:
        raise
    except Exception as error:
        raise RuntimeError(f"Live interview evaluation failed: {str(error)}") from error
