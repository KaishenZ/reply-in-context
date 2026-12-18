"""Regression tests for the release safeguards. First-run scores stay unchanged."""

from unittest import TestCase
from display import display_result


def example(**kw):
    return dict(status="ok", action="Unclear", needs_context=False, follow="Invented detail", **kw)


class TestDisplay(TestCase):
    def test_timing_question_has_no_invented_finish_time(self):
        raw = example()
        raw["follow"] = "It ends at 6 PM."
        show = display_result(raw, "Stay for rehearsal?", "What time does it finish?")
        self.assertNotIn("6 PM", show["follow"])
        self.assertIn("timing", show["follow"])
        self.assertEqual(raw["follow"], "It ends at 6 PM.")

    def test_no_invented_count_or_completed_outline(self):
        for req, reply in [
            ("Write the subtitles?", "How many videos?"),
            ("Read the report?", "Is the outline done?"),
        ]:
            self.assertNotIn("Invented", display_result(example(), req, reply)["follow"])

    def test_alternate_task_does_not_volunteer_user(self):
        raw = example()
        raw["action"] = "Likely declines"
        visible = display_result(raw, "Can you coordinate?", "You coordinate, but I can print the maps.")
        self.assertIn("another way", visible["follow"])
        self.assertNotIn("?", visible["follow"])

    def test_single_report_about_another_person(self):
        raw = example()
        raw["action"] = "Likely declines"
        for text in ["My roommate already registered.", "She has confirmed.", "My friend signed up."]:
            output = display_result(raw, "Will you attend?", text)
            self.assertEqual(output["action"], "Unclear")
            self.assertEqual(raw["action"], "Likely declines")

    def test_own_decision_and_third_person_question_keep_model_label(self):
        raw = example()
        raw["action"] = "Accepts"
        for req, rep in [
            ("Will you attend?", "My roommate registered and I will too."),
            ("Is your brother coming?", "My brother is coming."),
        ]:
            self.assertEqual(display_result(raw, req, rep)["action"], "Accepts")

    def test_blocked_reading_stays_blocked(self):
        raw = {"status": "handoff"}
        self.assertEqual(display_result(raw, "Can you come?", "They confirmed."), raw)

    def test_task_deadline_does_not_imply_attendance(self):
        raw = example()
        raw["action"] = "Accepts"
        output = display_result(raw, "Can you collect the badges before lunch?", "I will.")
        self.assertNotIn("See you", output["follow"])
