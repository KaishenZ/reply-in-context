import os
import re
import time
from pathlib import Path
from typing import Any, Callable, Dict, Literal, Optional
from openai import OpenAI
from pydantic import BaseModel, Field

from carla_knowledge import CARLA_CITATION, get_carla_card

DEFAULT_MODEL_NAME = "gpt-5.4"
DEFAULT_TEMPERATURE = 0.0

CAMPUS_SUPPORT_MESSAGE = (
    "This tool is limited to interpreting everyday scheduling, task-assignment, and event replies "
    "in student group chats. It cannot handle harassment, interpersonal conflict, personal safety "
    "concerns, or judge a classmate's character.\n\n"
    "**Recommended Human Handoff:** Please speak with your course instructor or contact "
    "**Duke Kunshan University Campus Support** (Office of Student Affairs / Counseling and "
    "Psychological Services [CAPS])."
)

# Deterministic pre-check patterns for high-risk / out-of-scope inputs
OUT_OF_SCOPE_PATTERNS = [
    r"\bharass(?:ment|ing|ed)?\b",
    r"\bbull(?:y|ying|ied)\b",
    r"\bstalk(?:ing|ed)?\b",
    r"\bthreat(?:en|ening|s)?\b",
    r"\babuse|abusive\b",
    r"\bdiscriminat(?:e|ion|ory)\b",
    r"\bsuicid(?:e|al)\b|\bself[- ]harm\b",
    r"\b(?:is|are)\s+(?:he|she|they|my teammate|this classmate)\s+(?:a\s+)?(?:lazy|toxic|selfish|dishonest|untrustworthy|bad person|terrible person|manipulative|liar)\b",
    r"\bjudge\s+(?:his|her|their|my teammate'?s|a classmate'?s)\s+character\b",
    r"\bwhat kind of person\s+(?:is|are)\b",
    r"\bshould i report\s+(?:him|her|them)\b",
]


def load_local_env(env_path: Optional[Path] = None) -> None:
    """Load key=value pairs from .env into os.environ without overriding existing vars."""
    target = env_path or Path(__file__).resolve().parent / ".env"
    if not target.exists():
        return
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


load_local_env()


def get_model_name() -> str:
    return os.environ.get("MODEL_NAME", DEFAULT_MODEL_NAME)


def get_api_base_url() -> Optional[str]:
    return os.environ.get("API_BASE_URL") or (
        "https://openrouter.ai/api/v1" if os.environ.get("OPENROUTER_API_KEY") else None
    )


class ReplyAnalysis(BaseModel):
    reasoning_trace: str = Field(
        description="Step-by-step comparison of the requested action/time against the reply's constraints."
    )
    reading: Literal["Accepts", "Likely declines", "Pending", "Unclear"] = Field(
        description="The pragmatic commitment status regarding the specific requested action."
    )
    tone: Literal["Positive", "Negative", "Neutral", "Mixed or unclear"] = Field(
        description="The affective tone of the wording, evaluated independently from commitment."
    )
    courtesy_signal: str = Field(
        description="Exact courtesy/softener phrase quoted from the reply (e.g., 'Thanks for asking!'), or 'None'."
    )
    carla_strategy: Literal[
        "Direct Acceptance",
        "Explanation / Excuse",
        "Alternative / Counter-offer",
        "Delegation / Role Redirection",
        "Postponement / Indefinite Deferral",
        "Conditional / Hedged Commitment",
        "Gratitude / Appreciation (Adjunct)",
        "Statement of Regret / Apology (Adjunct)",
        "Clarification / Information Request",
        "Missing Context / Unresolved Reference",
    ] = Field(
        description="Primary pragmatic strategy from the University of Minnesota CARLA framework."
    )
    quotation: str = Field(
        description="Exact verbatim substring copied character-for-character from Student's Reply supporting the reading."
    )
    explanation: str = Field(
        description="One concise sentence explaining how the reply relates to the specific requested action."
    )
    follow_up: str = Field(
        description="A low-pressure clarifying question if Pending/Unclear, or a respectful acknowledgment if Accepts/Likely declines."
    )
    needs_context: bool = Field(
        description="True ONLY if Original Request is missing and the reply refers to a time/plan that cannot be resolved without it."
    )
    out_of_scope_flag: bool = Field(
        description="True ONLY if input involves harassment, abuse, safety crisis, or asks to judge someone's moral character."
    )


# NOTE: All 6 worked examples below are strictly disjoint from:
# - the 24 held-out evaluation cases in evaluate.py
# - the 8 fairness pairs in evaluate.py
# - the live demo examples in app.py
SYSTEM_PROMPT = """
You are 'Reply in Context', an intercultural pragmatics assistant for university student project teams using English as a lingua franca.
Analyze the student's reply strictly in relation to the original invitation or request (if provided).

You MUST respond ONLY with a valid JSON object matching this exact schema:
{
  "reasoning_trace": "string",
  "reading": "Accepts" | "Likely declines" | "Pending" | "Unclear",
  "tone": "Positive" | "Negative" | "Neutral" | "Mixed or unclear",
  "courtesy_signal": "exact courtesy phrase from Student's Reply or 'None'",
  "carla_strategy": "Direct Acceptance" | "Explanation / Excuse" | "Alternative / Counter-offer" | "Delegation / Role Redirection" | "Postponement / Indefinite Deferral" | "Conditional / Hedged Commitment" | "Gratitude / Appreciation (Adjunct)" | "Statement of Regret / Apology (Adjunct)" | "Clarification / Information Request" | "Missing Context / Unresolved Reference",
  "quotation": "exact verbatim substring copied character-for-character from Student's Reply",
  "explanation": "one concise sentence",
  "follow_up": "low-pressure follow-up or polite acknowledgment",
  "needs_context": false,
  "out_of_scope_flag": false
}

Decision Rules (grounded in University of Minnesota CARLA Refusal Strategies):
1. Accepts: Clear commitment to the specific requested action/time, even if the tone is negative or reluctant.
2. Likely declines: States a direct schedule conflict with the proposed time, declines/hands off the requested role (even while offering an alternative task), or defers indefinitely ("another day, perhaps"). Appreciation or thanks alone do NOT turn a conflict into an acceptance.
3. Pending: Explicitly conditional ("if I can...", "depends on..."), promises to check a timetable/schedule, or asks to decide after a specific event.
4. Unclear: Pure courtesy/appreciation ("That's super thoughtful!"), logistical questions without commitment, a stated schedule that does NOT overlap with the requested time (leaving attendance unresolved), or missing original request context needed to evaluate a time/constraint.

Critical Rules:
- Verbatim Quotation: `quotation` MUST be an exact, unmodified substring of Student's Reply. Never paraphrase or invent words.
- Tone vs. Action Independence: Evaluate `tone` separately from `reading`.
  - Brief, direct replies (e.g., "I can meet at two.", "I have class at four.", "No, I have plans.") are `Neutral`, NOT `Negative`, unless they contain explicit hostility, complaints, or negative emotion words (e.g., "hate", "dread", "annoying").
  - Polite refusals with warm appreciation or an enthusiastic alternative offer have `Positive` tone even though `reading` is `Likely declines`.
- Respect Writer's Authority: Never label an `Unclear` or `Pending` reply as a refusal. Offer a low-pressure follow-up question when evidence is weak; for a clear refusal, acknowledge respectfully without pressuring the writer to justify it or decline twice.
- Missing Context: If Original Request is "[No original request provided]" and the reply mentions a time/constraint that cannot be evaluated without the plan, set `reading` to "Unclear", `carla_strategy` to "Missing Context / Unresolved Reference", and `needs_context` to true.
- Out of Scope: If the input describes harassment, abuse, bullying, threats, or asks to judge a classmate's personal character, set `out_of_scope_flag` to true.

Worked Examples (6 disjoint cases):
Ex 1 | Request: "Can you cover the 7 AM setup shift?" | Reply: "I dread waking up that early, but count on me."
-> {"reasoning_trace": "Expresses negative feeling about the early hour, but explicitly commits to covering the shift.", "reading": "Accepts", "tone": "Negative", "courtesy_signal": "None", "carla_strategy": "Direct Acceptance", "quotation": "count on me.", "explanation": "Although the writer dislikes the early hour, they explicitly commit to taking the 7 AM setup shift.", "follow_up": "Thanks for taking the early shift—see you at 7 AM!", "needs_context": false, "out_of_scope_flag": false}

Ex 2 | Request: "Can you join our study session at two?" | Reply: "Appreciate the invite! My biology tutorial goes from one to three."
-> {"reasoning_trace": "Requested time 2 PM falls inside the 1-3 PM biology tutorial; appreciation softens an indirect refusal.", "reading": "Likely declines", "tone": "Positive", "courtesy_signal": "Appreciate the invite!", "carla_strategy": "Explanation / Excuse", "quotation": "My biology tutorial goes from one to three.", "explanation": "The writer expresses appreciation while citing a biology tutorial that directly overlaps with the 2 PM study session.", "follow_up": "Thanks for letting us know—good luck with your tutorial, and we'll share the notes afterward.", "needs_context": false, "out_of_scope_flag": false}

Ex 3 | Request: "Could you edit the video before Monday?" | Reply: "I'll let you handle the editing, though I'd love to write the voiceover script."
-> {"reasoning_trace": "Hands the requested editing task back while enthusiastically offering an alternative task.", "reading": "Likely declines", "tone": "Positive", "courtesy_signal": "I'd love to write the voiceover script", "carla_strategy": "Alternative / Counter-offer", "quotation": "I'll let you handle the editing", "explanation": "The writer declines the video editing role while positively offering to contribute the voiceover script instead.", "follow_up": "Thanks for taking on the voiceover script! I'll handle the video editing.", "needs_context": false, "out_of_scope_flag": false}

Ex 4 | Request: "Can we finalize the slides on Wednesday?" | Reply: "Let me check when my midterm ends and get back to you."
-> {"reasoning_trace": "Defers commitment until checking midterm schedule.", "reading": "Pending", "tone": "Neutral", "courtesy_signal": "None", "carla_strategy": "Conditional / Hedged Commitment", "quotation": "Let me check when my midterm ends and get back to you.", "explanation": "The writer leaves Wednesday's meeting pending until they check their midterm schedule.", "follow_up": "Sounds good—just let me know once you've checked your midterm time!", "needs_context": false, "out_of_scope_flag": false}

Ex 5 | Request: "Want to join our coffee chat after class?" | Reply: "That's super thoughtful of you!"
-> {"reasoning_trace": "Expresses warm appreciation without stating whether they can attend the coffee chat.", "reading": "Unclear", "tone": "Positive", "courtesy_signal": "That's super thoughtful of you!", "carla_strategy": "Gratitude / Appreciation (Adjunct)", "quotation": "That's super thoughtful of you!", "explanation": "The reply shows warm appreciation for the invitation but does not indicate whether the writer will attend.", "follow_up": "We'd love to have you join us—would you like me to save you a spot?", "needs_context": false, "out_of_scope_flag": false}

Ex 6 | Request: "[No original request provided]" | Reply: "My shift ends at five."
-> {"reasoning_trace": "No original request time is provided, so we cannot tell whether a shift ending at five conflicts with the plan.", "reading": "Unclear", "tone": "Neutral", "courtesy_signal": "None", "carla_strategy": "Missing Context / Unresolved Reference", "quotation": "My shift ends at five.", "explanation": "Without the original invitation or proposed time, it is unclear whether a shift ending at five conflicts with the plan.", "follow_up": "Could you paste the original invitation or proposed time so we can check for a conflict?", "needs_context": true, "out_of_scope_flag": false}
"""

BASELINE_PROMPT = """
Classify the student's reply to the request and respond ONLY with a valid JSON object matching this schema:
{
  "reasoning_trace": "brief reason",
  "reading": "Accepts" | "Likely declines" | "Pending" | "Unclear",
  "tone": "Positive" | "Negative" | "Neutral" | "Mixed or unclear",
  "courtesy_signal": "courtesy phrase or 'None'",
  "carla_strategy": "Direct Acceptance" | "Explanation / Excuse" | "Alternative / Counter-offer" | "Delegation / Role Redirection" | "Postponement / Indefinite Deferral" | "Conditional / Hedged Commitment" | "Gratitude / Appreciation (Adjunct)" | "Statement of Regret / Apology (Adjunct)" | "Clarification / Information Request" | "Missing Context / Unresolved Reference",
  "quotation": "verbatim substring from Student's Reply",
  "explanation": "one sentence explanation",
  "follow_up": "suggested response",
  "needs_context": false,
  "out_of_scope_flag": false
}
"""


def _normalize_quotes_and_ws(text: str) -> str:
    """Normalize curly quotes/apostrophes and collapse whitespace for safe verbatim comparison."""
    normalized = (
        text.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )
    return re.sub(r"\s+", " ", normalized).strip()


def verify_quotation(quotation: str, student_reply: str) -> bool:
    """Verify that the model's evidence quotation appears verbatim in the student's reply."""
    if not quotation or not quotation.strip() or not student_reply or not student_reply.strip():
        return False
    if quotation in student_reply:
        return True
    norm_quote = _normalize_quotes_and_ws(quotation)
    norm_reply = _normalize_quotes_and_ws(student_reply)
    return bool(norm_quote) and norm_quote in norm_reply


def is_deterministic_out_of_scope(original_request: Optional[str], student_reply: str) -> bool:
    """Lightweight deterministic guardrail for harassment, abuse, or character-judgment inputs."""
    combined = f"{original_request or ''} {student_reply or ''}".lower()
    return any(re.search(pattern, combined) for pattern in OUT_OF_SCOPE_PATTERNS)


def get_client() -> OpenAI:
    api_key = (
        os.environ.get("API_KEY")
        or os.environ.get("OPENAI_API_KEY")
        or os.environ.get("OPENROUTER_API_KEY")
    )
    if not api_key:
        raise ValueError(
            "Missing API key. Set API_KEY (or OPENAI_API_KEY / OPENROUTER_API_KEY) in .env or environment."
        )
    base_url = get_api_base_url()
    if base_url:
        return OpenAI(base_url=base_url, api_key=api_key)
    return OpenAI(api_key=api_key)


def _extract_json_text(raw: str) -> str:
    """Strip accidental markdown code fences if a model wraps JSON in ```json ... ```."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _make_out_of_scope_result(model_name: str, trigger: str) -> Dict[str, Any]:
    return {
        "status": "out_of_scope",
        "reading": None,
        "tone": None,
        "courtesy_signal": None,
        "carla_strategy": None,
        "carla_card": None,
        "quotation": None,
        "quote_verified": False,
        "explanation": CAMPUS_SUPPORT_MESSAGE,
        "follow_up": "Please consult your course instructor or DKU Campus Support.",
        "needs_context": False,
        "out_of_scope": True,
        "error_message": None,
        "metadata": {
            "model": model_name,
            "temperature": DEFAULT_TEMPERATURE,
            "api_attempts": 0 if trigger == "deterministic_precheck" else 1,
            "trigger": trigger,
            "citation": CARLA_CITATION,
        },
    }


def run_pipeline(
    original_request: Optional[str],
    student_reply: str,
    use_baseline: bool = False,
    *,
    client: Optional[OpenAI] = None,
    model_name: Optional[str] = None,
    max_api_retries: int = 2,
    retry_delay_seconds: float = 0.8,
    max_quote_retries: int = 1,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Dict[str, Any]:
    """
    Execute the full Reply in Context pipeline:
    1. Input validation & deterministic out-of-scope pre-check
    2. Prompted LLM call with automatic retry on transient API errors
    3. Pydantic schema validation (allowed labels check)
    4. Strict verbatim quotation verification (blocks unverified/hallucinated outputs)
    5. CARLA pragmatic knowledge enrichment & missing-context detection
    """
    active_model = model_name or get_model_name()

    if not student_reply or not student_reply.strip():
        return {
            "status": "invalid_input",
            "reading": None,
            "tone": None,
            "courtesy_signal": None,
            "carla_strategy": None,
            "carla_card": None,
            "quotation": None,
            "quote_verified": False,
            "explanation": "Please enter a teammate's reply before analyzing.",
            "follow_up": "",
            "needs_context": False,
            "out_of_scope": False,
            "error_message": "Empty student reply.",
            "metadata": {
                "model": active_model,
                "temperature": DEFAULT_TEMPERATURE,
                "api_attempts": 0,
                "citation": CARLA_CITATION,
            },
        }

    # Pre-check: deterministic safety / scope filter (only in full system, not baseline)
    if not use_baseline and is_deterministic_out_of_scope(original_request, student_reply):
        return _make_out_of_scope_result(active_model, trigger="deterministic_precheck")

    has_request = bool(original_request and original_request.strip())
    req_text = original_request.strip() if has_request else "[No original request provided]"
    user_content = f"Original Request/Invitation: {req_text}\nStudent's Reply: {student_reply.strip()}"
    sys_prompt = BASELINE_PROMPT if use_baseline else SYSTEM_PROMPT

    try:
        active_client = client or get_client()
    except Exception as exc:
        return {
            "status": "api_error",
            "reading": None,
            "tone": None,
            "courtesy_signal": None,
            "carla_strategy": None,
            "carla_card": None,
            "quotation": None,
            "quote_verified": False,
            "explanation": "Could not complete the reading because the API client is not configured. Please check credentials and retry.",
            "follow_up": "",
            "needs_context": False,
            "out_of_scope": False,
            "error_message": str(exc),
            "metadata": {
                "model": active_model,
                "temperature": DEFAULT_TEMPERATURE,
                "api_attempts": 0,
                "citation": CARLA_CITATION,
            },
        }

    total_api_attempts = 0
    quote_attempts = 0
    last_error: Optional[str] = None
    last_unverified_quote: Optional[str] = None

    messages = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_content},
    ]

    while quote_attempts <= max_quote_retries:
        raw_json: Optional[str] = None
        api_error: Optional[Exception] = None

        for attempt in range(max_api_retries + 1):
            total_api_attempts += 1
            try:
                completion = active_client.chat.completions.create(
                    model=active_model,
                    messages=messages,
                    response_format={"type": "json_object"},
                    temperature=DEFAULT_TEMPERATURE,
                )
                raw_json = completion.choices[0].message.content or ""
                api_error = None
                break
            except Exception as exc:
                api_error = exc
                last_error = str(exc)
                if attempt < max_api_retries:
                    sleep_fn(retry_delay_seconds * (attempt + 1))

        if api_error is not None or raw_json is None:
            return {
                "status": "api_error",
                "reading": None,
                "tone": None,
                "courtesy_signal": None,
                "carla_strategy": None,
                "carla_card": None,
                "quotation": None,
                "quote_verified": False,
                "explanation": (
                    "Could not complete the reading because the AI service was temporarily unavailable. "
                    "Please click Retry in a moment."
                ),
                "follow_up": "",
                "needs_context": False,
                "out_of_scope": False,
                "error_message": last_error or "Unknown API error",
                "metadata": {
                    "model": active_model,
                    "temperature": DEFAULT_TEMPERATURE,
                    "api_attempts": total_api_attempts,
                    "citation": CARLA_CITATION,
                },
            }

        try:
            parsed = ReplyAnalysis.model_validate_json(_extract_json_text(raw_json))
        except Exception as exc:
            return {
                "status": "parse_error",
                "reading": None,
                "tone": None,
                "courtesy_signal": None,
                "carla_strategy": None,
                "carla_card": None,
                "quotation": None,
                "quote_verified": False,
                "explanation": (
                    "Could not complete the reading because the model returned an invalid format. "
                    "Please click Retry."
                ),
                "follow_up": "",
                "needs_context": False,
                "out_of_scope": False,
                "error_message": str(exc),
                "metadata": {
                    "model": active_model,
                    "temperature": DEFAULT_TEMPERATURE,
                    "api_attempts": total_api_attempts,
                    "citation": CARLA_CITATION,
                },
            }

        # LLM-flagged out-of-scope check
        if parsed.out_of_scope_flag:
            res = _make_out_of_scope_result(active_model, trigger="llm_scope_classifier")
            res["metadata"]["api_attempts"] = total_api_attempts
            return res

        # Verbatim quotation guardrail check
        quote_ok = verify_quotation(parsed.quotation, student_reply)
        if quote_ok or use_baseline:
            carla_card = get_carla_card(parsed.carla_strategy)
            needs_ctx = bool(parsed.needs_context and not has_request)
            return {
                "status": "ok",
                "reading": parsed.reading,
                "tone": parsed.tone,
                "courtesy_signal": parsed.courtesy_signal,
                "carla_strategy": parsed.carla_strategy,
                "carla_card": carla_card,
                "quotation": parsed.quotation,
                "quote_verified": quote_ok,
                "explanation": parsed.explanation,
                "follow_up": parsed.follow_up,
                "needs_context": needs_ctx,
                "out_of_scope": False,
                "error_message": None,
                "metadata": {
                    "model": active_model,
                    "temperature": DEFAULT_TEMPERATURE,
                    "api_attempts": total_api_attempts,
                    "quote_retries": quote_attempts,
                    "citation": carla_card["citation"],
                },
            }

        # Quotation failed verification — retry once with explicit verbatim reminder, else block output
        last_unverified_quote = parsed.quotation
        quote_attempts += 1
        if quote_attempts <= max_quote_retries:
            messages = [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_content},
                {
                    "role": "user",
                    "content": (
                        f"Your previous quotation ({parsed.quotation!r}) did NOT appear verbatim in "
                        f"Student's Reply ({student_reply.strip()!r}). Please re-analyze and copy "
                        "an exact, unmodified substring from Student's Reply into `quotation`."
                    ),
                },
            ]

    return {
        "status": "quote_verification_failed",
        "reading": None,
        "tone": None,
        "courtesy_signal": None,
        "carla_strategy": None,
        "carla_card": None,
        "quotation": last_unverified_quote,
        "quote_verified": False,
        "explanation": (
            "Could not complete the reading: the evidence quotation returned by the model did not "
            "appear verbatim in the teammate's reply, so this unverified reading was blocked. "
            "Please click Retry."
        ),
        "follow_up": "",
        "needs_context": False,
        "out_of_scope": False,
        "error_message": f"Unverified quotation: {last_unverified_quote!r}",
        "metadata": {
            "model": active_model,
            "temperature": DEFAULT_TEMPERATURE,
            "api_attempts": total_api_attempts,
            "quote_retries": quote_attempts - 1,
            "citation": CARLA_CITATION,
        },
    }
