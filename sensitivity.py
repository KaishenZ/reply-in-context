"""Retrospective re-scoring of the same exchanges. No generations or label edits."""

import json
from evaluate import ROOT, check, classify, inputs, read, sha
from pipeline import ACTIONS

PILOT = ROOT / "archive/dec09.json"
FINAL = ROOT / "results/first/predictions.jsonl"
OUTPUT = ROOT / "results/reference_sensitivity.json"


def indexed(rows, key):
    by_id = {row[key]: row for row in rows}
    check(len(by_id) == len(rows) == 24, "Expected 24 distinct primary exchanges")
    return by_id


def matched_rows(pilot, final, reference):
    old = indexed(pilot, "case_id")
    new = indexed(final, "id")
    truth = indexed(reference, "id")
    check(old.keys() == new.keys() == truth.keys(), "Mismatched case IDs")
    pairs = []
    for case in sorted(truth):
        a, b, c = old[case], new[case], truth[case]
        for field in ("request", "reply"):
            check(a[field] == b[field] == c[field], f"{case}: different {field}")
        check(a["status"] == b["result"]["status"] == "ok", f"{case}: missing reading")
        row = dict(
            id=case,
            pilot_label=a["expected_reading"],
            final_label=c["action"],
            pilot_prediction=a["full_reading"],
            final_prediction=b["result"]["action"],
        )
        check(all(v in ACTIONS for k, v in row.items() if k != "id"), "Unknown label")
        pairs.append(row)
    return pairs


def analyse():
    reference, _, _ = inputs()
    pilot = read(PILOT)
    records = [json.loads(line) for line in FINAL.read_text(encoding="utf-8").splitlines()]
    guided = [r for r in records if r["mode"] == "guided" and r["id"].startswith("C")]
    rows = matched_rows(pilot["cases"], guided, reference)
    scores = {}
    for run in ("pilot", "final"):
        predictions = [r[run + "_prediction"] for r in rows]
        scores[run] = {}
        for key in ("pilot", "final"):
            labels = [r[key + "_label"] for r in rows]
            m = classify(labels, predictions)
            scores[run][key] = {
                "correct": m["correct"],
                "n": m["n"],
                "macro_f1": m["macro_f1"],
                "misses": [r["id"] for r, y, p in zip(rows, labels, predictions) if y != p],
            }
    return {
        "scope": "Matched primary actions only. Rows are saved guided runs. Columns are label sets.",
        "models": {"pilot": pilot["model"], "final": read(FINAL.parent / "manifest.json")["model"]},
        "pilot_sha256": sha(PILOT),
        "reference_sha256": sha(ROOT / "data/reference.csv"),
        "cases": len(rows),
        "changed_predictions": [
            r["id"] for r in rows if r["pilot_prediction"] != r["final_prediction"]
        ],
        "changed_references": [r for r in rows if r["pilot_label"] != r["final_label"]],
        "scores": scores,
        "matched_cases": rows,
    }


def verify():
    report = analyse()
    check(report == read(OUTPUT), "Archived cross-scores differ")
    print("Guided actions only          Dec 9 labels     Dec 18 labels")
    for key, row in report["scores"].items():
        line = [f"{r['correct']}/{r['n']} ({r['macro_f1']:.3f})" for r in row.values()]
        print(f"{report['models'][key]:<26} {line[0]:<16} {line[1]}")
    print("Changed actions:", report["changed_predictions"])
    print("Changed references:", [r["id"] for r in report["changed_references"]])


if __name__ == "__main__":
    verify()
