import unittest

from app.services.adaptive_followup_agent import (
    MAX_FOLLOW_UPS_PER_QUESTION,
    _follow_up_route,
    decide_follow_up,
)


class AdaptiveFollowUpGuardTests(unittest.TestCase):
    def test_maximum_follow_ups_forces_advance_without_llm_call(self):
        result = decide_follow_up(
            target_role="AI Engineer",
            question="Explain your RAG pipeline.",
            why_relevant="Retrieval is relevant to the role.",
            candidate_answer="I used embeddings and ChromaDB.",
            follow_up_count=MAX_FOLLOW_UPS_PER_QUESTION,
        )
        self.assertEqual(result["decision"], "advance")
        self.assertEqual(result["follow_up_question"], "")

    def test_router_advances_when_follow_up_text_is_missing(self):
        state = {"needs_follow_up": True, "follow_up_question": "", "follow_up_count": 0, "max_follow_ups": 2}
        self.assertEqual(_follow_up_route(state), "advance")

    def test_router_allows_one_valid_probe_below_limit(self):
        state = {
            "needs_follow_up": True,
            "follow_up_question": "Which part did you implement yourself?",
            "follow_up_count": 0,
            "max_follow_ups": 2,
        }
        self.assertEqual(_follow_up_route(state), "ask_follow_up")

    def test_router_never_exceeds_limit(self):
        state = {
            "needs_follow_up": True,
            "follow_up_question": "What did you measure?",
            "follow_up_count": 2,
            "max_follow_ups": 2,
        }
        self.assertEqual(_follow_up_route(state), "advance")


if __name__ == "__main__":
    unittest.main()
