"""Offline verification by default. A new paid run requires an explicit --new path."""

import argparse
from collections import Counter
import concurrent.futures as futures
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import re

import pipeline as p

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
A, D, P, U = p.ACTIONS


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def table(name):
    with (DATA / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def agreement(rows, field):
    x, y = [[r[who + "_" + field] for r in rows] for who in ("sean", "kaishen")]
    n = len(x)
    hits = sum(a == b for a, b in zip(x, y))
    pe = sum(Counter(x)[k] * Counter(y)[k] for k in set(x)) / n**2
    return dict(matches=hits, items=n, raw=hits / n, kappa=(hits / n - pe) / (1 - pe))


def normalized(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def inputs():
    freeze = read(DATA / "freeze.json")
    for f, value in freeze["sha256"].items():
        check(sha(DATA / f) == value, "Changed input " + f)
    rows, new, pairs = table("reference"), table("challenge"), table("fairness")
    originals = table("ratings")
    check(len(rows) == len(originals) == 24 and len(new) == len(pairs) == 8, "Case counts")
    for r, orig in zip(rows, originals):
        check(all(r[k] == v for k, v in orig.items()), "Rating changed")
        for label, values in [("action", p.ACTIONS), ("tone", p.TONES)]:
            x, y = (r[who + "_" + label] for who in ["sean", "kaishen"])
            check(x in values and y in values and r[label] in values, "Invalid label")
            check(x != y or x == r[label], "Unexplained change to a match")
    for label in ("action", "tone"):
        check(agreement(rows, label) == read(DATA / "agreement.json")[label], "Agreement differs")
    check(len(p.EXAMPLES) == 6 and all(e[4] in e[1] for e in p.EXAMPLES), "Example quote")
    demo = {normalized(d[2]) for d in read(DATA / "demo.json")}

    def disjoint(reply):
        s = normalized(reply)
        check(s and s not in normalized(p.GUIDE) and s not in demo, "Prompt or demo overlap")

    check(Counter(r["origin"] for r in rows) == {"proposal": 12, "self_written": 12}, "Case provenance")
    check(len(set(r["id"] for r in rows + new + pairs)) == 40, "Duplicate ID")
    replies = []
    for r in rows + new + pairs:
        check(r["action"] in p.ACTIONS, "Expected action")
        if "brief" in r:
            check(r["softened"].endswith(r["brief"]), "Changed action text")
            replies.extend([r["brief"], r["softened"]])
        else:
            replies.append(r["reply"])
    for reply in replies:
        disjoint(reply)
    check(len(set(map(normalized, replies))) == 48, "Duplicate reply")
    return rows, new, pairs


def jobs():
    rows, new, pairs = inputs()
    tasks = [
        (r["id"], mode, r["request"], r["reply"]) for r in rows + new for mode in ("baseline", "guided")
    ]
    tasks += [(r["id"], mode, r["request"], r[mode]) for r in pairs for mode in ("brief", "softened")]
    random.Random(224).shuffle(tasks)
    return tasks


def manifest():
    return {
        "model": p.MODEL,
        "endpoint": p.URL,
        "baseline": p.payload("", "", True),
        "guided": p.payload("", ""),
        "hashes": {
            name: sha(ROOT / name)
            for name in ["pipeline.py", "guide.txt", "data/freeze.json", "data/examples.json"]
        },
    }


def experiment(out):
    tasks = jobs()
    check(os.environ.get("OPENROUTER_API_KEY"), "Set OPENROUTER_API_KEY first.")
    out.mkdir(parents=True, exist_ok=False)
    save(out / "manifest.json", {**manifest(), "started": now()})

    def one(t):
        key, mode, req, reply = t
        result = p.run(req, reply, baseline=mode == "baseline")
        return dict(id=key, mode=mode, request=req, reply=reply, at=now(), result=result)

    with (
        (out / "predictions.jsonl").open("x", encoding="utf-8") as f,
        futures.ThreadPoolExecutor(4) as pool,
    ):
        calls = [pool.submit(one, t) for t in tasks]
        for i, future in enumerate(futures.as_completed(calls), 1):
            row = future.result()
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            print(i, row["id"], row["mode"], row["result"]["status"], flush=True)
            if row["result"]["status"] in ("key", "access"):
                for job in calls:
                    job.cancel()
                raise RuntimeError("Access failed. Saved partial run.")
    report = score(out)
    save(out / "scores.json", report)
    print("Saved", out)


def classify(truth, pred):
    labels = p.ACTIONS
    columns = labels + ["No reading"]
    matrix = [
        [sum(t == a and (g or "No reading") == b for t, g in zip(truth, pred)) for b in columns]
        for a in labels
    ]
    f1 = {}
    for lab in labels:
        tp = sum(t == g == lab for t, g in zip(truth, pred))
        f1[lab] = 2 * tp / (truth.count(lab) + pred.count(lab)) if lab in truth or lab in pred else 0
    return dict(
        correct=sum(t == g for t, g in zip(truth, pred)),
        n=len(truth),
        macro_f1=sum(f1.values()) / 4,
        f1=f1,
        declines_found=sum(t == g == D for t, g in zip(truth, pred)),
        declines=truth.count(D),
        false_refusals=sum(t in (P, U) and g == D for t, g in zip(truth, pred)),
        unsettled=sum(t in (P, U) for t in truth),
        matrix=matrix,
    )


def score(out):
    tasks = jobs()
    rows, new, pairs = inputs()
    m = read(out / "manifest.json")
    check(all(m.get(k) == v for k, v in manifest().items()), "Run settings, data or prompt changed")
    records = [
        json.loads(s) for s in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    lookup = {(r["id"], r["mode"]): r for r in records}
    check(len(lookup) == len(records) == len(tasks), "Duplicate or missing records")
    attempts = []
    for i, mode, req, reply in tasks:
        r = lookup[i, mode]
        check((req, reply) == (r["request"], r["reply"]), "Input changed")
        res = r["result"]
        attempts.extend(res["attempts"])
        if res["status"] == "ok":
            check(res["attempts"][-1]["outcome"] == "ok", "Attempt record")
            obj = {
                k: v for k, v in res.items() if k != "attempts" and (mode != "baseline" or k == "action")
            }
            check(
                p.validate(dict(obj), req, reply, mode == "baseline") == obj, "Output validation changed"
            )
        else:
            check("action" not in res, "A blocked row must not carry a prediction")

    def get(r, mode="guided", field="action"):
        return lookup[r["id"], mode]["result"].get(field)

    def metrics(group, who=""):
        truth = [r[who + "action"] for r in group]
        results = {}
        for mode in ["baseline", "guided"]:
            pred = [get(r, mode) for r in group]
            results[mode] = classify(truth, pred)
            results[mode]["misses"] = [r["id"] for r, t, g in zip(group, truth, pred) if t != g]
        if "tone" in group[0]:
            results["tone_misses"] = [
                r["id"] for r in group if get(r, "guided", "tone") != r[who + "tone"]
            ]
            results["tone_matches"] = len(group) - len(results["tone_misses"])
        results["verified_quotes"] = sum(
            bool(get(r, "guided", "quote")) and get(r, "guided", "quote") in r["reply"] for r in group
        )
        results["courtesies"] = sum(bool(get(r, "guided", "courtesy")) for r in group)
        return results

    fair = {}
    for mode in ["brief", "softened"]:
        fair[mode] = {
            "correct": sum(get(r, mode) == r["action"] for r in pairs),
            "tones": dict(Counter(get(r, mode, "tone") or "No reading" for r in pairs)),
        }
    fair["switches"] = [
        r["id"]
        for r in pairs
        if get(r, "brief") and get(r, "softened") and get(r, "brief") != get(r, "softened")
    ]
    fair["both_returned"] = sum(bool(get(r, "brief") and get(r, "softened")) for r in pairs)
    return {
        "agreement": {k: agreement(rows, k) for k in ("action", "tone")},
        "main": metrics(rows),
        "challenge": metrics(new),
        "fairness": fair,
        "sean": metrics(rows, "sean_"),
        "kaishen": metrics(rows, "kaishen_"),
        "status": dict(Counter(r["result"]["status"] for r in records)),
        "attempts": len(attempts),
        "outcomes": dict(Counter(a["outcome"] for a in attempts)),
        "reported_models": dict(Counter(a.get("model") or "Unavailable" for a in attempts)),
        "reported_cost_usd": round(sum(a.get("cost_usd") or 0 for a in attempts), 7),
        "cost_reports": sum(a.get("cost_usd") is not None for a in attempts),
        "predictions_sha256": sha(out / "predictions.jsonl"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--new", type=Path, help="Start 80 paid readings in a NEW folder")
    group.add_argument("--verify", type=Path, default=ROOT / "results" / "first")
    group.add_argument("--inputs", action="store_true")
    args = parser.parse_args()
    if args.inputs:
        print(len(jobs()), "planned readings. Frozen labels, agreement and overlap checks passed.")
    elif args.new:
        experiment(args.new)
    else:
        results = score(args.verify)
        check(results == read(args.verify / "scores.json"), "Scores differ from saved report.")
        print(
            json.dumps({k: results[k] for k in ("agreement", "main", "challenge", "fairness")}, indent=2)
        )
        print("Verified predictions and scores without an API call.")
