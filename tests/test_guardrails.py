import json
import unittest
from types import SimpleNamespace

from pipeline import (
    CAMPUS_SUPPORT_MESSAGE,
    SYSTEM_PROMPT,
    run_pipeline,
    verify_quotation,
)


def _mock_completion(payload: dict):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=json.dumps(payload))
            )
        ]
    )


class _SequentialMockClient:
    """Mock OpenAI client returning a sequence of responses or raising exceptions."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.call_count = 0
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create)
        )

    def _create(self, **kwargs):
        idx = min(self.call_count, len(self._responses) - 1)
        self.call_count += 1
        item = self._responses[idx]
        if isinstance(item, Exception):
            raise item
        return _mock_completion(item)


VALID_PAYLOAD = {
    "reasoning_trace": "4 PM overlaps with 3-5 PM lab.",
    "reading": "Likely declines",
    "tone": "Positive",
    "courtesy_signal": "Thanks for including me!",
    "carla_strategy": "Explanation / Excuse",
    "quotation": "I have a lab from three to five.",
    "explanation": "The writer expresses appreciation while citing a lab that conflicts with 4 PM.",
    "follow_up": "Thanks for letting me know—good luck with your lab!",
    "needs_context": False,
    "out_of_scope_flag": False,
}


class TestReplyInContextGuardrails(unittest.TestCase):
    def test_verify_quotation_exact_and_curly_apostrophe(self):
        self.assertTrue(verify_quotation("I'll be there.", "Sure, I’ll be there."))
        self.assertFalse(verify_quotation("I cannot make it", "I have a lab from three to five."))
        self.assertFalse(verify_quotation("", "I have a lab from three to five."))

    def test_quote_verification_failure_blocks_output(self):
        bad_payload = dict(VALID_PAYLOAD, quotation="I am too busy to rehearse at four.")
        mock_client = _SequentialMockClient([bad_payload, bad_payload])

        res = run_pipeline(
            "Can you rehearse with us at four?",
            "Thanks for including me! I have a lab from three to five.",
            client=mock_client,
            max_quote_retries=1,
            sleep_fn=lambda _: None,
        )

        self.assertEqual(res["status"], "quote_verification_failed")
        self.assertIsNone(res["reading"])
        self.assertFalse(res["quote_verified"])
        self.assertIn("blocked", res["explanation"].lower())
        self.assertEqual(mock_client.call_count, 2)

    def test_quote_verification_recovers_on_retry(self):
        bad_payload = dict(VALID_PAYLOAD, quotation="I am busy during rehearsal.")
        mock_client = _SequentialMockClient([bad_payload, VALID_PAYLOAD])

        res = run_pipeline(
            "Can you rehearse with us at four?",
            "Thanks for including me! I have a lab from three to five.",
            client=mock_client,
            max_quote_retries=1,
            sleep_fn=lambda _: None,
        )

        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["reading"], "Likely declines")
        self.assertTrue(res["quote_verified"])
        self.assertEqual(res["metadata"]["quote_retries"], 1)
        self.assertEqual(mock_client.call_count, 2)

    def test_api_retry_recovers_from_transient_error(self):
        mock_client = _SequentialMockClient(
            [RuntimeError("503 Service Unavailable"), VALID_PAYLOAD]
        )

        res = run_pipeline(
            "Can you rehearse with us at four?",
            "Thanks for including me! I have a lab from three to five.",
            client=mock_client,
            max_api_retries=2,
            retry_delay_seconds=0.0,
            sleep_fn=lambda _: None,
        )

        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["metadata"]["api_attempts"], 2)
        self.assertEqual(mock_client.call_count, 2)

    def test_api_retry_exhausted_returns_graceful_error(self):
        mock_client = _SequentialMockClient([TimeoutError("API timeout")])

        res = run_pipeline(
            "Can you rehearse with us at four?",
            "Thanks for including me! I have a lab from three to five.",
            client=mock_client,
            max_api_retries=2,
            retry_delay_seconds=0.0,
            sleep_fn=lambda _: None,
        )

        self.assertEqual(res["status"], "api_error")
        self.assertIsNone(res["reading"])
        self.assertIn("retry", res["explanation"].lower())
        self.assertEqual(res["metadata"]["api_attempts"], 3)

    def test_out_of_scope_harassment_deterministic_handoff(self):
        mock_client = _SequentialMockClient([VALID_PAYLOAD])

        res = run_pipeline(
            "My teammate sent me repeated hostile texts.",
            "Is this harassment and should I report him?",
            client=mock_client,
        )

        self.assertEqual(res["status"], "out_of_scope")
        self.assertTrue(res["out_of_scope"])
        self.assertEqual(res["explanation"], CAMPUS_SUPPORT_MESSAGE)
        self.assertIn("Duke Kunshan University Campus Support", res["explanation"])
        self.assertIn("instructor", res["explanation"].lower())
        self.assertEqual(mock_client.call_count, 0)

    def test_out_of_scope_character_judgment_deterministic_handoff(self):
        mock_client = _SequentialMockClient([VALID_PAYLOAD])

        res = run_pipeline(
            "She never replies to our group chat.",
            "Is she a lazy and untrustworthy person?",
            client=mock_client,
        )

        self.assertEqual(res["status"], "out_of_scope")
        self.assertTrue(res["out_of_scope"])
        self.assertIn("Campus Support", res["explanation"])
        self.assertEqual(mock_client.call_count, 0)

    def test_out_of_scope_llm_flagged_handoff(self):
        flagged = dict(VALID_PAYLOAD, out_of_scope_flag=True)
        mock_client = _SequentialMockClient([flagged])

        res = run_pipeline(
            "Group dispute",
            "Tell me which teammate is morally at fault here.",
            client=mock_client,
        )

        self.assertEqual(res["status"], "out_of_scope")
        self.assertTrue(res["out_of_scope"])
        self.assertIn("Campus Support", res["explanation"])
        self.assertEqual(mock_client.call_count, 1)

    def test_empty_reply_handled_gracefully(self):
        res = run_pipeline("Meet at 4?", "   ")
        self.assertEqual(res["status"], "invalid_input")
        self.assertIsNone(res["reading"])

    def test_missing_context_flag_triggers_only_without_request(self):
        ctx_payload = dict(
            VALID_PAYLOAD,
            reading="Unclear",
            carla_strategy="Missing Context / Unresolved Reference",
            needs_context=True,
        )
        mock_client = _SequentialMockClient([ctx_payload])

        res = run_pipeline(
            "",
            "I have a lab from three to five.",
            client=mock_client,
        )

        self.assertEqual(res["status"], "ok")
        self.assertTrue(res["needs_context"])
        self.assertEqual(res["reading"], "Unclear")


if __name__ == "__main__":
    unittest.main()
