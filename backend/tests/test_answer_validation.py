import unittest

from app.services.answer_validation import is_non_answer


class AnswerValidationTests(unittest.TestCase):
    def test_empty_and_filler_transcripts_are_not_answers(self):
        for text in ["", "...", "um", "uh", "hmm", "um um", "hello", "okay"]:
            with self.subTest(text=text):
                self.assertTrue(is_non_answer(text))

    def test_concise_technical_terms_are_preserved_for_follow_up(self):
        for text in ["Python", "PostgreSQL", "C++", "LangGraph"]:
            with self.subTest(text=text):
                self.assertFalse(is_non_answer(text, "Which technology did you use?"))

    def test_explicit_i_dont_know_is_a_real_response(self):
        self.assertFalse(is_non_answer("I don't know", "How would you debug this issue?"))

    def test_yes_no_only_counts_for_closed_questions(self):
        self.assertTrue(is_non_answer("yes", "Explain how your SQL guard works."))
        self.assertFalse(is_non_answer("yes", "Have you used PostgreSQL?"))


if __name__ == "__main__":
    unittest.main()
