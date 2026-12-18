"""A conservative display check for explicit English times and quantities.

This only checks surface support. A repeated number can still refer to the wrong
person or event, and a number-free explanation can still be mistaken.
"""

import re

NAMES = (
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
)
# Build the word list separately so the mapping stays transparent.
WORDS = {word: str(i) for i, word in enumerate(NAMES)}
WORDS.update(thirty="30", forty="40", fifty="50", sixty="60", hundred="100", thousand="1000")
HOUR = r"(?:[01]?\d|2[0-3]|" + "|".join(NAMES[1:13]) + r")"
MERIDIEM = r"[ap]\.?\s?m\.?"
NUMBER = re.compile(
    r"(?<!\w)(?P<n>\d+(?:[.,]\d+)*|" + "|".join(WORDS) + r"|noon|midnight)"
    r"(?::(?P<minutes>[0-5]\d))?(?:\s*(?P<period>" + MERIDIEM + r"))?(?!\w)",
    re.I,
)
AT_TIME = re.compile(
    r"\bat\s+(?P<when>(?:"
    + HOUR
    + r"(?::[0-5]\d)?(?:\s*(?:"
    + MERIDIEM
    + r"|o['’]clock))?|noon|midnight))(?=\s*[?!.]*\s*$)",
    re.I,
)
# Compare a small set of measurable units. 'two clips' cannot justify 'two hours'.
UNIT = re.compile(
    r"\s*[- ]?\s*(minute|hour|day|week|clip|slide|page|seat|ticket|video|guest|person|people|chair)s?\b",
    re.I,
)
CLOCK_CUE = re.compile(
    r"\b(?:at|until|by|after|before|from|to|between|ends?|starts?|finishes?)\s*$", re.I
)


def details(text):
    for match in NUMBER.finditer(text.lower()):
        word, minute, period = match.group("n", "minutes", "period")
        if word in ("noon", "midnight"):
            yield ("clock", "12" if word == "noon" else "0", "00", "")
            continue
        value = WORDS.get(word, word)
        if value.isdigit() and len(value) < 5:
            value = str(int(value))
        unit = UNIT.match(text, match.end())
        if not period and not minute and unit:
            name = unit[1].lower()
            yield ("count", value, "person" if name == "people" else name)
        elif period or minute or CLOCK_CUE.search(text[: match.start()]):
            if period and value.isdigit() and len(value) <= 2 and 1 <= int(value) <= 12:
                value = str(int(value) % 12 + (12 if period[0] == "p" else 0))
                # A stated AM/PM specifies the clock, unlike an ambiguous 'at six'.
                yield ("clock", value, minute or "00", "")
            else:
                fixed = (
                    value.isdigit()
                    and len(value) <= 2
                    and (int(value) == 0 or 13 <= int(value) <= 23)
                )
                yield ("clock", value, minute or "00", "" if fixed else "unspecified")
        else:
            yield ("number", value)


def supported(why, request, reply):
    """Fail closed on a novel explicit value. Do not infer a time of day."""
    available = set(details(request)) | set(details(reply))
    return all(entry in available for entry in details(why))
