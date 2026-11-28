# Making the interviewer reliably intelligent

The Groq model is hosted; this project does **not** train or fine-tune its weights. The current release improves behavior through grounding, a bounded LangGraph workflow, explicit rules, structured JSON decisions and conservative fallbacks.

## Quality loop to build next

1. Create a versioned benchmark of at least 50–100 synthetic or explicitly consented interview turns. Do not use private candidate resumes or recordings as training data without permission.
2. Label each turn with whether a follow-up is appropriate, which missing evidence matters, and an example of one good probe.
3. Measure: follow-up precision, follow-up relevance, redundant-probe rate, base-question progression correctness, maximum-follow-up enforcement and tool-call correctness.
4. Test the same examples whenever the Groq model, prompt, retrieval or graph changes.
5. Keep the final answer rubric evidence-based: technical knowledge, problem solving, communication clarity and role alignment. Do not use accent, speaking time, face, gaze or phone alerts as candidate scores.
6. Log operational metadata (model identifier, prompt version, latency, token usage and tool outcome) without logging raw resumes, camera frames or unnecessary personal information.
7. Consider fine-tuning only after a sufficiently large, licensed and consented set of high-quality labelled examples demonstrates a measurable gap that prompting and retrieval cannot solve.

## Example acceptance criteria

- The agent never asks more than two follow-ups for one base question.
- A technically adequate answer advances without forced extra probing.
- A vague answer receives one specific probe about the missing evidence, not a generic “tell me more”.
- Follow-up responses are saved with the original base question index.
- Skip, repeat and hint commands are never saved as candidate answers.
- A provider failure does not block the interview.
- Phone-visibility results never alter the performance report.
