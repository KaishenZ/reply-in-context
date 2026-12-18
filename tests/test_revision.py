"""Controls and counterexamples for the retrospective analysis and display layer."""

import json
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import app
import pipeline
from display import display_result
from evaluate import inputs, read
from grounding import supported
from sensitivity import analyse, matched_rows, FINAL, PILOT


def sample(**updates):
    return {
        "status": "ok",
        "action": "Unclear",
        "tone": "Neutral",
        "quote": "What time does it finish?",
        "why": "The question gives no commitment.",
        "follow": "It ends at 6 PM.",
        "needs_context": False,
        "courtesy": "",
        **updates,
    }


class TestReferenceComparison(TestCase):
    def setUp(self):
        self.old = read(PILOT)["cases"]
        self.new = [
            r
            for r in map(json.loads, FINAL.read_text(encoding="utf8").splitlines())
            if r["mode"] == "guided" and r["id"].startswith("C")
        ]
        self.refs = inputs()[0]

    def test_scores_and_changed_reference(self):
        result = analyse()
        self.assertEqual(result["changed_predictions"], [])
        self.assertEqual([r["id"] for r in result["changed_references"]], ["C21"])
        for scores in result["scores"].values():
            self.assertEqual(scores["pilot"]["macro_f1"], 1)
            self.assertEqual(scores["final"]["misses"], ["C21"])
            self.assertAlmostEqual(scores["final"]["macro_f1"], 0.95804195804)

    def test_order_independent_join(self):
        self.assertEqual(
            matched_rows(self.old, self.new, self.refs),
            matched_rows(self.old[::-1], self.new[::-1], self.refs[::-1]),
        )

    def test_changed_request_is_rejected(self):
        self.old[0]["request"] += " please"
        with self.assertRaisesRegex(ValueError, "different request"):
            matched_rows(self.old, self.new, self.refs)

    def test_duplicate_prediction_rejected(self):
        self.new[0] = self.new[1]
        with self.assertRaisesRegex(ValueError, "distinct"):
            matched_rows(self.old, self.new, self.refs)


class TestDisplayRevision(TestCase):
    def test_literal_quote_cannot_authorize_invented_finish(self):
        reply = "What time does it finish?"
        raw = sample(why="The writer can stay until 6 PM.")
        checked = pipeline.validate(deepcopy(raw), "Stay for rehearsal?", reply)
        self.assertEqual(checked["quote"], reply)
        visible = display_result(checked, "Stay for rehearsal?", reply)
        self.assertEqual(visible["status"], "detail")
        self.assertNotIn("action", visible)
        self.assertNotIn("6 PM", app.view(visible))
        self.assertEqual(checked, raw)

    def test_missing_clip_count_is_withheld(self):
        raw = sample(why="There are three clips.")
        self.assertEqual(
            display_result(raw, "Write captions?", "How many clips?")["status"], "detail"
        )

    def test_time_and_quantity_normalization(self):
        self.assertTrue(supported("It ends at 6:00.", "Can you stay?", "It ends at six."))
        self.assertTrue(supported("Two clips need captions.", "Caption 2 clips?", "I'll check."))
        self.assertTrue(supported("The meeting starts at 18:30.", "Meet at 6:30 pm?", "OK."))
        self.assertTrue(supported("The class finishes at noon.", "Lunch?", "Class until 12 p.m."))

    def test_ampm_and_minutes_are_not_interchangeable(self):
        for invented in ("6 pm", "6:15 AM", "18:00", "noon"):
            self.assertFalse(supported("It starts at " + invented, "Start at 6 AM?", "Yes."))

    def test_no_strengthening_ambiguous_time(self):
        self.assertFalse(supported("It ends at 6 PM.", "When?", "It ends at six."))

    def test_units_do_not_authorize_other_units_or_times(self):
        for invented in ("2 hours", "two clips", "2 PM"):
            self.assertFalse(supported("They mean " + invented, "Bring two chairs?", "Yes."))

    def test_status_question_is_not_a_clock_question(self):
        shown = display_result(
            sample(), "Review the draft?", "Oh, did we already finish the outline?"
        )
        self.assertIn("finished", shown["follow"])
        self.assertNotIn("timing", shown["follow"])
        self.assertEqual(shown["action"], "Unclear")

    def test_clock_question_prompts_organizer_without_inventing_time(self):
        shown = display_result(sample(), "Stay for rehearsal?", "What time does it finish?")
        self.assertIn("timing", shown["advice"])
        self.assertNotIn("6 PM", shown["follow"])

    def test_study_time_comes_from_request(self):
        for time in ("seven", "8:15 pm", "noon"):
            shown = display_result(sample(), f"Study together at {time}?", "My class ends at five.")
            self.assertIn("Would " + time + " work", shown["follow"])

    def test_study_question_without_time_does_not_borrow_reply_time(self):
        shown = display_result(sample(), "Study with us?", "My seminar ends at six.")
        self.assertNotIn("six", shown["follow"])
        self.assertIn("study session", shown["follow"])

    def test_asking_about_friend_does_not_trigger_personal_invitation(self):
        shown = display_result(
            sample(action="Accepts"),
            "Can you confirm whether your friend signed up?",
            "My friend signed up.",
        )
        self.assertEqual(shown["action"], "Accepts")
        self.assertNotIn("join as well", shown["follow"])

    def test_role_judgment_never_reaches_transport(self):
        with patch("app.p.run") as call:
            page = list(app.interpret("Is she a terrible teammate?", "She missed a meeting."))[-1]
        call.assert_not_called()
        self.assertIn("Office of Case Management", page)
        self.assertIn("Stopped before sending", page)

    def test_factual_complaint_still_reaches_reader(self):
        with patch(
            "app.p.run", return_value={"status": "outside", "attempts": [], "message": "Check"}
        ) as call:
            list(app.interpret("Can you come?", "The weather is terrible, but yes."))
        call.assert_called_once()

    def test_saved_guided_readings_remain_available(self):
        records = [json.loads(line) for line in FINAL.read_text(encoding="utf8").splitlines()]
        shown = [
            (r["id"], display_result(r["result"], r["request"], r["reply"]))
            for r in records
            if r["mode"] != "baseline"
        ]
        self.assertEqual(len(shown), 48)
        self.assertEqual([name for name, result in shown if result["status"] != "ok"], [])
