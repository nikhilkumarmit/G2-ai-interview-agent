"""Deterministic guardrails for empty and filler-only speech transcripts."""

import re

NON_ANSWER_PHRASES = {
    "hi", "hello", "hello there", "hey", "hey there",
    "good morning", "good afternoon", "good evening",
    "sure", "okay", "ok", "great", "thanks", "thank you",
    "thank you very much", "got it", "i am ready", "im ready",
    "i'm ready", "ready", "lets go", "let's go",
    "um", "umm", "uh", "uhh", "erm", "hmm", "hmmm", "mm", "mhm",
    "ah", "inaudible", "silence",
}

FILLER_ONLY_TOKENS = {
    "um", "umm", "uh", "uhh", "erm", "hmm", "hmmm", "mm", "mhm", "ah"
}


def normalize_transcript(text: str) -> str:
    normalized = re.sub(r"[^a-z0-9\s'+#./-]", "", (text or "").casefold())
    return re.sub(r"\s+", " ", normalized).strip()


def is_non_answer(text: str, question: str = "") -> bool:
    """Reject silence/filler/noise without rejecting concise technical answers.

    A single technical term (e.g. "Python", "PostgreSQL", "C++") remains a
    candidate response. The adaptive agent can ask the candidate to elaborate.
    "I don't know" is also a real response and may be scored as such.
    """
    normalized = normalize_transcript(text)
    if not normalized or not re.search(r"[a-z0-9]", normalized) or normalized in NON_ANSWER_PHRASES:
        return True

    words = normalized.split()
    if words and all(word in FILLER_ONLY_TOKENS for word in words):
        return True

    if len(normalized) < 2:
        return True

    if len(words) == 1 and words[0] in {"yes", "yeah", "yep", "no", "nope"}:
        question_start = normalize_transcript(question)
        is_closed_question = question_start.startswith((
            "have you ", "do you ", "did you ", "are you ", "is it ",
            "can you ", "could you ", "would you ", "will you ",
        ))
        return not is_closed_question

    return False
