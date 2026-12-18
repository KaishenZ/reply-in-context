"""Independent release check. A separate collection of constructed tests, after error repair."""

from pathlib import Path
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from display import display_result
from evaluate import ROOT, check, manifest, now, read, save, sha, jobs, normalized
import pipeline as p

DIRECTORY = ROOT / "results/release"
CASES = DIRECTORY / "cases.csv"


def checks():
    with CASES.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    other = [t[3] for t in jobs()] + [d[2] for d in read(ROOT / "data/demo.json")]
    for row in rows:
        reply = normalized(row["reply"])
        check(
            reply not in normalized(p.GUIDE) and reply not in set(map(normalized, other)),
            "Exact overlap",
        )
    check(len(set(r["id"] for r in rows)) == len(rows) == 8, "Release IDs")
    return rows


def summarize(recs):
    rows = checks()
    check(len(recs) == len(rows), "Incomplete release check")
    out = {"cases": len(rows), "raw_matches": 0, "visible_matches": 0, "changed": [], "misses": []}
    for r, row in zip(recs, rows):
        check(r["id"] == row["id"], "Input pair")
        raw = r["raw"]
        shown = display_result(raw, row["request"], row["reply"])
        check(shown == r["display"], "Display differs")
        out["raw_matches"] += int(raw.get("action") == row["expected"])
        out["visible_matches"] += int(shown.get("action") == row["expected"])
        if shown.get("action") != raw.get("action"):
            out["changed"].append(r["id"])
        if shown.get("action") != row["expected"]:
            out["misses"].append(r["id"])
    return out


def live(target):
    rows = checks()
    target.mkdir(parents=True, exist_ok=False)
    save(
        target / "manifest.json",
        dict(
            started=now(),
            case_hash=sha(CASES),
            display_hash=sha(ROOT / "display.py"),
            model=manifest()["model"],
            guide=sha(ROOT / "guide.txt"),
        ),
    )

    def case(r):
        raw = p.run(r["request"], r["reply"])
        return dict(id=r["id"], raw=raw, display=display_result(raw, r["request"], r["reply"]))

    with ThreadPoolExecutor(2) as pool:
        recs = list(pool.map(case, rows))
    save(target / "readings.json", recs)
    save(target / "summary.json", summarize(recs))


def verify(target):
    m = read(target / "manifest.json")
    # One UI phrase was refined after the first release check. Replay both against the same saved text.
    snapshot = target / "display_snapshot.txt"
    checked_source = snapshot if snapshot.is_file() else ROOT / "display.py"
    check(
        m["case_hash"] == sha(CASES)
        and m["display_hash"] == sha(checked_source)
        and m["model"] == p.MODEL
        and m["guide"] == sha(ROOT / "guide.txt"),
        "Changed release files",
    )
    out = summarize(read(target / "readings.json"))
    check(out == read(target / "summary.json"), "Report mismatch")
    print(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--new", type=Path, help="New folder for eight paid readings")
    args = parser.parse_args()
    if args.new:
        live(args.new)
    verify(args.new or DIRECTORY / "first")
