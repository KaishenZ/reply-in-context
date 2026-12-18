"""Release safeguards, introduced after the first experiment.

Keep the original prediction immutable. Do not send a draft message anywhere.
"""

import re

from grounding import AT_TIME, supported

# A report about somebody else's participation does not settle the addressee's.
OTHER = re.compile(
    r"(?:(?:my|our) (?:roommate|friend|classmate|partner|teammate|sister|brother|colleague)"
    r"|he|she|they) (?:has |have |had |is |are |will |can |already |also |just |actually |now )*"
    r"(?:registered|signed up|joined|enrolled|coming|going|joining|attending|confirmed|"
    r"attend|go|come|join|booked a (?:spot|seat))(?: too| already)?[.! ]*",
    re.I,
)
ALTERNATIVE = re.compile(
    r"\b(?:but|though|instead|however)\b.*?\b(?:happy to|love to|I can|I could|can help|glad to)\b",
    re.I,
)
EVENT = re.compile(
    r"\b(?:attend|join|come|meet|dinner|rehears\w*|practice|lunch|party|picnic|walk|call|event)\b",
    re.I,
)
TIMING = re.compile(r"\b(?:when|what time|how long|how late|what hour|until when)\b", re.I)
PROGRESS = re.compile(r"\b(?:finish(?:ed)?|done|complete(?:d)?|ready)\b", re.I)
STUDY = re.compile(r"\b(?:study together|study with (?:us|me)|study (?:group|session))\b", re.I)
ASKS_ABOUT_OTHERS = re.compile(
    r"\b(?:whether|if|that)\s+(?:your|our|my|she|he|they)\b|"
    r"\b(?:confirm|check|know|tell|ask)\b.{0,40}\b(?:your|his|her|their)\b",
    re.I,
)


def display_result(raw, request, reply):
    """Only show next messages drawn from a small set of non-factual, low-pressure options."""
    if raw["status"] != "ok":
        return dict(raw)
    result = dict(raw)
    if (
        re.search(r"\byou\b", request, re.I)
        and OTHER.fullmatch(reply.strip())
        and not ASKS_ABOUT_OTHERS.search(request)
    ):
        result.update(
            action="Unclear",
            quote=reply.strip(),
            needs_context=False,
            why="This describes someone else’s plans. The writer’s own decision is still open.",
            follow="Thanks for the update. Would you like to join as well?",
            display_rule="other_person",
        )
        return result
    # This release gate is deliberately outside the frozen model experiment.
    if not supported(raw.get("why", ""), request, reply):
        return {
            "status": "detail",
            "attempts": raw.get("attempts", []),
            "message": "The explanation introduced a time or quantity that could not be matched "
            "to the exchange. Check the details with the writer before making plans.",
        }
    action = raw["action"]
    event = EVENT.search(request) and not re.search(
        r"\b(?:before|by|after) (?:lunch|dinner|the meeting)\b", request, re.I
    )
    if raw["needs_context"]:
        next_line = "Could you remind me which plan you mean?"
    elif action == "Accepts":
        next_line = (
            "Thanks for confirming. See you then!"
            if event
            else "Thanks for taking that on. I appreciate it."
        )
    elif action == "Likely declines":
        next_line = (
            "Thanks for offering another way to help. I appreciate it."
            if ALTERNATIVE.search(reply)
            else "Thanks for letting me know. I appreciate the update."
        )
    elif action == "Pending":
        next_line = "No rush. Could you let me know once you’re sure either way?"
    elif "?" in reply:
        if TIMING.search(reply):
            next_line = "Would knowing the timing help you decide?"
            result["advice"] = "Share the requested timing if you know it. Leave the decision open."
        elif PROGRESS.search(reply):
            next_line = "Would it help to check what’s finished before you decide?"
        else:
            next_line = "Would it help to go over the details before you decide?"
    elif STUDY.search(request):
        slot = AT_TIME.search(request)
        when = slot["when"] if slot else "the study session"
        next_line = f"Would {when} work for you? It’s fine if you’re still deciding."
    elif event:
        next_line = "Would you like to join us? It’s fine if you’re still deciding."
    elif not request:
        next_line = "Could you clarify which plan you mean?"
    else:
        next_line = "Would you be able to take this on? It’s fine if you’re still deciding."
    result.update(follow=next_line, display_rule="local_suggestion")
    return result
