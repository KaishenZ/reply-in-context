"""Offline verification of the saved evaluations, final display and package tests."""

import json
import csv
import subprocess
import sys
from display import display_result
from evaluate import check, read, score, ROOT, table
from release_check import verify
from timing_probe import test
from sensitivity import verify as verify_sensitivity
from casebook import verify as verify_casebook


def main():
    first = ROOT / "results/first"
    report = score(first)
    check(report == read(first / "scores.json"), "First run differs")
    print(
        "Verified frozen input hashes, both agreement measures, 80 predictions and scores.", flush=True
    )
    verify_sensitivity()
    verify_casebook()
    records = [
        json.loads(s) for s in (first / "predictions.jsonl").read_text(encoding="utf8").splitlines()
    ]
    db = {(r["id"], r["mode"]): r for r in records}
    refs = {r["id"]: r for r in table("reference") + table("challenge")}
    with (ROOT / "results/comparison.csv").open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    check(len(rows) == 32 and {r["id"] for r in rows} == set(refs), "Comparison coverage")
    for r in rows:
        k = r["id"]
        raw = db[k, "guided"]["result"]
        base = db[k, "baseline"]["result"]
        check(r["request"] == refs[k]["request"] and r["reply"] == refs[k]["reply"], "Input text")
        visible = display_result(raw, r["request"], r["reply"])
        check(
            (r["reference"], r["reference_tone"]) == (refs[k]["action"], refs[k].get("tone", "")),
            "Reference",
        )
        check(
            (r["guided"], r["baseline"], r["guided_tone"])
            == (raw["action"], base["action"], raw["tone"]),
            "Predictions",
        )
        check((r["evidence"], r["courtesy"]) == (raw["quote"], raw["courtesy"]), "Quote export")
        check(
            (r["displayed_action"], r["displayed_suggestion"]) == (visible["action"], visible["follow"]),
            "Screen output",
        )
    print("Checked all 32 comparison rows, including the post-run display rules.", flush=True)
    verify(ROOT / "results/release/first")
    test(ROOT / "results/timing.json", False)
    print("Running offline tests with simulated service failures.", flush=True)
    subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
