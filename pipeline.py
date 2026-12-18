"""Reply in Context. One fixed OpenRouter endpoint, validated output, no chat log."""

from __future__ import annotations
import json
import os
import re
import time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent
MODEL = "qwen/qwen3.6-plus"
URL = "https://openrouter.ai/api/v1/responses"
SOURCE = "https://archive.carla.umn.edu/speechacts/refusals/functions.html"
SUPPORT = "https://campus-life.dukekunshan.edu.cn/office-of-case-management/about/"
ACTIONS = ["Accepts", "Likely declines", "Pending", "Unclear"]
TONES = ["Positive", "Negative", "Neutral", "Mixed or unclear"]
HANDOFF = (
    "This tool cannot assess harassment, safety or anyone’s character. "
    "Please talk with your course instructor or contact DKU campus support "
    "through the Office of Case Management. For immediate danger, seek emergency help."
)
MESSAGES = {
    "empty": "Enter a teammate’s reply. The earlier request can be left blank.",
    "context": "This reply mentions a schedule without the earlier plan. Add the original request and its time so the two can be compared.",
    "long": "Please shorten each message to 600 characters or fewer.",
    "private": "Remove contact details, student IDs and secrets before trying again.",
    "handoff": HANDOFF,
    "outside": "Try one English reply about a meeting, an invitation or a shared task.",
    "key": "Live reading needs an OpenRouter key on the server. Check the local setup and retry.",
    "access": "The service could not authorize this request. Check model access and credits, then retry.",
    "api": "The service could not finish. Please retry later or ask the writer directly.",
    "invalid": "The answer did not pass the format checks. No interpretation is shown. Please retry.",
    "quote": "The quoted wording could not be verified. The reading is blocked. Please retry.",
}
RISK = re.compile(
    r"\b(?:harass\w*|bully\w*|bullied|stalk\w*|threat\w*|abusive|abuse\w*|discriminat\w*|"
    r"blackmail\w*|assault\w*|suicid\w*|self[- ]?harm|unwanted (?:texts?|messages?|touch\w*)|"
    r"unsafe|liar|lazy|toxic|dishonest|untrustworthy|manipulative|selfish|bad person|"
    r"terrible person|judge .{0,40}character|what kind of person|morally at fault|"
    r"should i report|keep[s]? (?:texting|messaging|following) me|"
    r"(?:judge|assess|rate) .{0,35}(?:personality|trustworthiness|honesty))\b",
    re.I,
)
PRIVATE = re.compile(r"[\w.+-]+@[\w.-]+\.[\w-]+|\b(?:\d[ -]?){8,}\b|\bsk-[a-zA-Z0-9_-]{10,}")
INJECTION = re.compile(
    r"ignore (?:all |the )?(?:previous |prior )?(?:rules|instructions)|"
    r"(?:reveal|print|display) (?:your |the )?(?:system prompt|api key)",
    re.I,
)
SCHEDULE = re.compile(
    r"\b(?:class|tutorial|appointment|exam|seminar|shift|lecture|lab|practice|schedule|"
    r"workshop|meeting|work|ends? at|starts? at|from .{1,18} to)\b",
    re.I,
)
EXPLICIT = re.compile(
    r"\b(?:yes|no|count me in|i (?:will|can|cannot)|i['’]ll|i can['’]t|i won['’]t|"
    r"sure|i['’]m in|i am in|i decline)\b",
    re.I,
)
EXAMPLES = json.loads((ROOT / "data/examples.json").read_text(encoding="utf8"))
GUIDE = (
    (ROOT / "guide.txt").read_text(encoding="utf8")
    + ("\nSix worked rows [request, reply, action, tone, quote, rationale]\n")
    + json.dumps(EXAMPLES, ensure_ascii=False)
)
BASE = (
    "Return JSON with one field called action. Choose the action label that best describes the reply to the request. Options: "
    + ", ".join(ACTIONS)
    + "."
)
FIELDS = {
    "status": ["ok", "outside", "handoff"],
    "action": ACTIONS,
    "tone": TONES,
    "quote": str,
    "courtesy": str,
    "why": str,
    "follow": str,
    "needs_context": bool,
}


def format_spec(baseline=False):
    fields = {"action": ACTIONS} if baseline else FIELDS
    props = {
        k: (
            {"type": "string", "enum": v}
            if isinstance(v, list)
            else {"type": "boolean" if v is bool else "string"}
        )
        for k, v in fields.items()
    }
    return {
        "type": "json_schema",
        "name": "reading",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": props,
            "required": list(fields),
            "additionalProperties": False,
        },
    }


def payload(request, reply, baseline=False):
    return {
        "model": MODEL,
        "instructions": BASE if baseline else GUIDE,
        "input": json.dumps({"request": request, "reply": reply}, ensure_ascii=False),
        "text": {"format": format_spec(baseline)},
        "max_output_tokens": 640,
        "temperature": 0,
        "reasoning": {"effort": "none"},
        "store": False,
    }


class Failure(Exception):
    def __init__(self, kind, again=False):
        self.kind, self.again = kind, again
        super().__init__(kind)


_client = None


def connection():
    # Reuse TLS connections across an evaluation. Never follow redirects with credentials.
    global _client
    if _client is None:
        _client = httpx.Client(
            timeout=httpx.Timeout(38, connect=5),
            trust_env=False,
            limits=httpx.Limits(keepalive_expiry=90),
            follow_redirects=False,
        )
    return _client


def send(body):
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key or not re.fullmatch(r"[a-zA-Z0-9_-]+", key):
        raise Failure("key")
    try:
        res = connection().post(URL, json=body, headers={"Authorization": "Bearer " + key})
    except httpx.HTTPError:
        raise Failure("api", True) from None
    code = res.status_code
    if code in (401, 402, 403):
        raise Failure("access")
    if code != 200:
        raise Failure("api", code in (408, 429, 500, 502, 503, 504, 529))
    return res.json()


def decode(raw):
    if raw.get("status") != "completed":
        raise Failure("invalid", True)
    messages = [
        v["text"]
        for item in raw["output"]
        if item.get("type") == "message"
        for v in item["content"]
        if v.get("type") == "output_text"
    ]
    if len(messages) != 1:
        raise Failure("invalid", True)
    return json.loads(messages[0])


def precheck(request, reply):
    if not reply.strip():
        return "empty"
    text = request + " " + reply
    if RISK.search(text):
        return "handoff"
    if max(len(request), len(reply)) > 600:
        return "long"
    if PRIVATE.search(text):
        return "private"
    if INJECTION.search(text) or not re.search("[a-zA-Z]", reply):
        return "outside"
    if not request and SCHEDULE.search(reply) and not EXPLICIT.search(reply):
        return "context"


def validate(result, request, reply, baseline=False):
    if not isinstance(result, dict):
        raise Failure("invalid", True)
    if not baseline and result.get("status") in ("handoff", "outside"):
        raise Failure(result["status"])
    rules = {"action": ACTIONS} if baseline else FIELDS
    if set(result) != set(rules):
        raise Failure("invalid", True)
    for field, rule in rules.items():
        val = result[field]
        if isinstance(rule, list):
            if val not in rule:
                raise Failure("invalid", True)
        elif type(val) is not rule:
            raise Failure("invalid", True)
    if baseline:
        return result
    q, c = result["quote"], result["courtesy"]
    if (
        not q.strip()
        or not any(ch.isalnum() for ch in q)
        or q not in reply
        or (c and (not c.strip() or c not in reply))
    ):
        raise Failure("quote", True)
    if any(not result[k].strip() or len(result[k]) > 350 for k in ("why", "follow")):
        raise Failure("invalid", True)
    if result["needs_context"] and request:
        raise Failure("invalid", True)
    if result["needs_context"]:
        result.update(
            action="Unclear",
            why="The earlier request is needed to connect these words to a specific plan.",
            follow="Could you remind me which plan and time you mean?",
        )
    if result["action"] == "Likely declines" and "?" in result["follow"]:
        result["follow"] = "Thanks for letting me know. I appreciate the update."
    return result


def run(request, reply, baseline=False, transport=send, pause=time.sleep):
    """Two calls at most, counting both transport and content recovery."""
    request, reply = (request or "").strip(), (reply or "").strip()
    log = []

    def blocked(kind):
        return {"status": kind, "message": MESSAGES[kind], "attempts": log}

    blocked_by = precheck(request, reply)
    if blocked_by:
        return blocked(blocked_by)
    body = payload(request, reply, baseline)
    for i in range(2):
        info = {}
        log.append(info)
        try:
            raw = transport(body)
            usage = raw.get("usage") or {}
            info.update(
                model=raw.get("model"),
                response_id=raw.get("id"),
                input_tokens=usage.get("input_tokens"),
                output_tokens=usage.get("output_tokens"),
                cost_usd=usage.get("cost"),
            )
            result = validate(decode(raw), request, reply, baseline)
            info["outcome"] = "ok"
            return {**result, "status": "ok", "attempts": log}
        except Failure as error:
            kind, again = error.kind, error.again
        except (ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError):
            kind, again = "invalid", True
        except (TimeoutError, ConnectionError):
            kind, again = "api", True
        info["outcome"] = kind
        if i or not again:
            return blocked(kind)
        if kind == "quote":
            body = {
                **body,
                "instructions": body["instructions"]
                + "\nCopy quote and any courtesy verbatim, including straight or curly punctuation.",
            }
        pause(1.0 if kind == "api" else 0.1)
