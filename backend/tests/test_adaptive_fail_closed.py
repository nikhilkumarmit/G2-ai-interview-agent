import unittest

from app.services import adaptive_followup_agent as agent


class _BrokenGraph:
    def invoke(self, state):
        raise RuntimeError("simulated Groq/network failure")


class _InvalidGraph:
    def invoke(self, state):
        return {"decision": "advance_anyway", "follow_up_question": ""}


class AdaptiveFailClosedTests(unittest.TestCase):
    def test_provider_failure_raises_instead_of_advancing(self):
        original = agent._compiled_graph
        agent._compiled_graph = lambda: _BrokenGraph()
        try:
            with self.assertRaises(agent.AdaptiveAssessmentUnavailable):
                agent.decide_follow_up(
                    target_role="AI Engineer",
                    question="Explain your RAG pipeline.",
                    why_relevant="RAG is required for the role.",
                    candidate_answer="I used embeddings.",
                    follow_up_count=0,
                )
        finally:
            agent._compiled_graph = original

    def test_unknown_graph_decision_raises_instead_of_advancing(self):
        original = agent._compiled_graph
        agent._compiled_graph = lambda: _InvalidGraph()
        try:
            with self.assertRaises(agent.AdaptiveAssessmentUnavailable):
                agent.decide_follow_up(
                    target_role="AI Engineer",
                    question="Explain your RAG pipeline.",
                    why_relevant="RAG is required for the role.",
                    candidate_answer="I used embeddings.",
                    follow_up_count=0,
                )
        finally:
            agent._compiled_graph = original


if __name__ == "__main__":
    unittest.main()
