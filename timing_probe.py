"""Exploratory follow-ups motivated by Sean's reading of C21. No changes to first-run labels."""

import argparse
from pathlib import Path
from evaluate import ROOT, read, check, now, save
from display import display_result
from pipeline import run, MODEL

PROMPT = "Rehearsal finishes at five. Can you stay?"
CASES = [
    ("T1", "Stay for rehearsal?", "If it ends by five, I can stay."),
    ("T2", PROMPT, "Yes, five works for me. I'll stay."),
    ("T3", PROMPT, "My bus leaves at 4:45, so I can't stay."),
    ("T4", PROMPT, "Thanks for the update."),
]


def test(target, live):
    if live:
        if target.exists():
            raise FileExistsError("Choose a new output file.")
        results = []
        for key, req, rep in CASES:
            raw = run(req, rep)
            results.append(
                dict(id=key, request=req, reply=rep, raw=raw, display=display_result(raw, req, rep))
            )
        save(target, dict(at=now(), model=MODEL, rows=results))
    data = read(target)
    check(len(data["rows"]) == 4 and data["model"] == MODEL, "Missing observations")
    for (key, req, rep), r in zip(CASES, data["rows"]):
        check((key, req, rep) == (r["id"], r["request"], r["reply"]), "Different wording")
        result = display_result(r["raw"], req, rep)
        check(result == r["display"], "Display mismatch")
        check(result.get("quote") and result["quote"] in rep, "Quote check")
        print(key, result.get("action"), result.get("tone"), result.get("why"))


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--new", type=Path, help="New filename for four paid readings")
    a = args.parse_args()
    test(a.new or ROOT / "results/timing.json", bool(a.new))
