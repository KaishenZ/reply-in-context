from unittest import TestCase
from unittest.mock import patch
import app
import pipeline as p


class TestView(TestCase):
    def test_ui_escapes_model_and_input_text(self):
        r = dict(
            status="ok",
            action="Unclear",
            tone="Neutral",
            quote="<b>now</b>",
            why="<img src=x>",
            courtesy="<span>hello</span>",
            follow="What time?",
            needs_context=False,
            attempts=[dict(outcome="ok")],
        )
        s = app.view(r)
        self.assertIn("&lt;b&gt;now", s)
        self.assertNotIn("<img src=x>", s)
        self.assertNotIn("<span>hello", s)

    def test_campus_link_on_both_handoffs(self):
        for text in ("Is this harassment?", "Is my classmate lazy?"):
            result = app.view(p.run("", text))
            self.assertIn(p.SUPPORT, result)
            self.assertIn("instructor", result)
            self.assertIn("Stopped before sending", result)

    def test_expected_errors_have_visible_text(self):
        for code, message in p.MESSAGES.items():
            self.assertIn(app.TITLES[code], app.view(dict(status=code, message=message, attempts=[])))

    def test_internal_exception_never_reaches_page(self):
        with patch("app.p.run", side_effect=RuntimeError("secret detail")):
            first, result = list(app.interpret("Coming?", "Maybe."))
            self.assertIn("Reading the exchange", first)
            self.assertNotIn("secret detail", result)
            self.assertIn("Please retry", result)

    def test_presets_only_fill_inputs(self):
        for name, req, reply in app.DEMOS:
            self.assertEqual(app.preset(req, reply)(), (req, reply, app.EMPTY))
        self.assertEqual(app.preset("", "")(), ("", "", app.EMPTY))
