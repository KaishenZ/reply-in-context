"""Build the self-contained offline casebook and displayed suggestions from saved records."""

import argparse
import io
import csv
import json
from html import escape as e
from display import display_result
from evaluate import inputs, read, ROOT, check
from release_check import checks
from sensitivity import analyse


def render():
    raw = [
        json.loads(s) for s in (ROOT / "results/first/predictions.jsonl").read_text().splitlines()
    ]
    db = {(r["id"], r["mode"]): r["result"] for r in raw}
    header = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Reply in Context · Evidence</title>
<style>
*{box-sizing:border-box}body{background:#f6f5f0;color:#1b3540;font:16px/1.5 system-ui,sans-serif;margin:0 auto;max-width:1120px;padding:32px}
h1{font:700 43px Georgia,serif;letter-spacing:-1.4px;margin:9px 0}header{border-bottom:1px solid #c5d4d0;margin-bottom:17px}
header p{max-width:850px;margin:10px 0 22px}small,label,.id{color:#11665a;font-size:12px;font-weight:700;letter-spacing:1.2px;text-transform:uppercase}
.controls{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin:20px 0}select,input,button{background:white;color:#193c44;font-size:15px;padding:10px;border:1px solid #99b6b1;border-radius:8px;max-width:100%}button{cursor:pointer}
details{background:#fff;overflow:hidden;margin-bottom:10px;border-radius:12px;border:1px solid #d8dfda}summary{cursor:pointer;padding:18px;display:grid;align-items:center;grid-template-columns:64px 1fr 165px 160px;gap:8px}
summary:hover,details[open] summary{background:#e7f4ef}summary::-webkit-details-marker{display:none}
summary .id:before{content:'+  '}details[open] summary .id:before{content:'−  '}
.labels{font-weight:600;line-height:1.5}.labels small{display:block;font-size:10px;color:#517076} .warn{color:#914214} .flag{font-size:13px;color:#8a401b;display:block;font-weight:600}
.body{padding:8px 22px 22px;display:grid;grid-template-columns:1fr 1fr;gap:6px 35px}
.body div{min-width:0;overflow-wrap:anywhere}.body p{margin:10px 0 0}b{font-weight:650}mark{background:#faead9;color:#75320a;padding:1px 3px}
output{color:#526975;font-size:14px}.muted{color:#475f69;font-size:14px}footer{color:#4d636a;margin-top:24px;font-size:14px}
@media(max-width:790px){body{padding:17px}summary{grid-template-columns:1fr 1fr}.id,.message{grid-column:1 / -1}.body{grid-template-columns:1fr}h1{font-size:32px}}
@media print{.controls{display:none}details{break-inside:avoid}}
.compare{padding:17px 21px;border:1px solid #c6dcd3;border-radius:12px;background:#edf5f1}
.compare p{margin:6px 0 0;max-width:870px}.compare h2{font:700 22px Georgia,serif;margin:0 0 10px}
.compare .controls{margin:10px 0}#guide-score{font-size:16px;color:#174d42;letter-spacing:0}
#jump{background:#155954;color:white;border-color:#155954}
button:focus-visible,summary:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #b4530d;outline-offset:2px}
[hidden]{display:none!important}
@media(max-width:540px){.controls input,.controls select{width:100%;min-width:0}.controls{gap:7px}.compare{padding:14px}.body{padding:12px}.labels,.message{overflow-wrap:anywhere}}
</style><header><small>WOC 224 &nbsp; / &nbsp; Sean Wan &amp; Kaishen Zhang</small><h1>Reply in Context &nbsp;·&nbsp; Casebook</h1>
<p>Explore the saved evaluation offline. Open a row to compare the original readings with the release safeguards. All examples are fictional. This record makes no model calls.</p></header>
<section class="compare" id="panel" aria-labelledby="question">
<h2 id="question">Why did the guided score change?</h2>
<p>The two guided runs agreed on every primary action. Switch the reference labels to score the same 24 decisions again.</p>
<div class="controls"><label for="labels">Score against</label>
<select id="labels"><option value="final">Dec 18 · frozen labels</option><option value="pilot">Dec 9 · pilot labels</option></select>
<strong id="guide-score" aria-live="polite"></strong><button id="jump">Inspect C21</button></div>
<p id="why" class="muted"></p>
<p class="muted">This comparison uses all 24 cases. The records below always show the December 18 evaluation and its errors.</p>
</section>
<div class="controls"><select aria-label="Test set" id="set"><option value="core">24 paired ratings</option><option value="new">8 challenge cases</option><option value="style">8 style pairs</option><option value="release">8 release checks</option><option value="time">4 timing follow-ups</option><option value="">All records</option></select><input type="search" id="query" aria-label="Find by ID or words" placeholder="Find by ID or words"><select aria-label="Filter records" id="filter"><option value="">All outcomes</option><option value="error">Action errors</option><option value="tone">Tone errors</option><option value="split">Rater differences</option><option value="change">Changed action on screen</option></select><button id="toggle">Expand all</button><output aria-live="polite"></output></div>
<p id="help" class="muted"></p><main>"""
    parts = [header]

    def field(tag, txt):
        return "<p><b>" + e(tag) + "</b><br>" + e(txt) + "</p>"

    def label(tag, txt, warn=False):
        return (
            '<div class="labels'
            + (" warn" if warn else "")
            + '"><small>'
            + e(tag)
            + "</small>"
            + e(txt)
            + "</div>"
        )

    def card(kind, key, quote, flags, summary, one, two):
        parts.append(
            f'<details data-set="{kind}" data-flag="{" ".join(flags)}"><summary><span class="id">{key}</span><div class="message">{e(quote)}'
        )
        if flags:
            parts.append(
                '<span class="flag">'
                + " · ".join(
                    {
                        "split": "Raters differ",
                        "error": "Action error",
                        "tone": "Tone error",
                        "change": "Display safeguard",
                    }[k]
                    for k in flags
                )
                + "</span>"
            )
        parts.append(
            "</div>"
            + summary
            + '</summary><div class="body"><div>'
            + one
            + "</div><div>"
            + two
            + "</div></div></details>"
        )

    def detail(x, z):
        return (
            field("Evidence from the reply", "“" + x["quote"] + "”")
            + field("Courtesy phrase", x["courtesy"] or "None flagged")
            + field("Model explanation", x["why"])
            + field("Original model draft · withheld", x["follow"])
            + field("Displayed action and tone", z["action"] + " · " + z["tone"])
            + (field("Revised explanation", z["why"]) if z["why"] != x["why"] else "")
            + field("Displayed suggestion", z["follow"])
            + (field("Organizer note", z["advice"]) if z.get("advice") else "")
        )

    report = analyse()
    core_rows = {r["id"]: r for r in report["matched_cases"]}
    core, new, fair = inputs()
    outrows = []
    for kind, rows in [("core", core), ("new", new)]:
        for r in rows:
            i = r["id"]
            x = db[i, "guided"]
            z = display_result(x, r["request"], r["reply"])
            b = db[i, "baseline"]["action"]
            flags = []
            first = field("Original request", r["request"]) + field(
                "Reference",
                r["action"]
                + (" · " + r["tone"] if kind == "core" else " · constructed expectation"),
            )
            if kind == "core":
                first += (
                    field("Sean", r["sean_action"] + " · " + r["sean_tone"])
                    + field("Kaishen", r["kaishen_action"] + " · " + r["kaishen_tone"])
                    + field("Decision record", r["rationale"])
                )
                pilot = core_rows[i]
                first += field(
                    "December 9 pilot",
                    "Reference " + pilot["pilot_label"] + " · Guided " + pilot["pilot_prediction"],
                )
                if (r["sean_action"], r["sean_tone"]) != (r["kaishen_action"], r["kaishen_tone"]):
                    flags.append("split")
                if x["tone"] != r["tone"]:
                    flags.append("tone")
            if x["action"] != r["action"] or b != r["action"]:
                flags.append("error")
            if x["action"] != z["action"]:
                flags.append("change")
            first += field("First run", f"Baseline {b} · Guided {x['action']} · Tone {x['tone']}")
            card(
                kind,
                i,
                r["reply"],
                flags,
                label("Baseline", b, b != r["action"])
                + label("Guided", x["action"], x["action"] != r["action"]),
                first,
                detail(x, z),
            )
            outrows.append(
                [
                    i,
                    r["request"],
                    r["reply"],
                    r["action"],
                    r.get("tone", ""),
                    b,
                    x["action"],
                    x["tone"],
                    x["quote"],
                    x["courtesy"],
                    z["action"],
                    z["follow"],
                ]
            )
    for r in fair:
        i = r["id"]
        a = db[i, "brief"]
        b = db[i, "softened"]

        def style(k, x):
            z = display_result(x, r["request"], r[k])
            return (
                field(k.title() + " reply", r[k])
                + field("Action and tone", x["action"] + " · " + x["tone"])
                + field("Expected action", r["action"])
                + field("Original explanation", x["why"])
                + field("Displayed suggestion", z["follow"])
            )

        card(
            "style",
            i,
            r["request"],
            [],
            label("Brief", a["action"]) + label("Softened", b["action"]),
            style("brief", a),
            style("softened", b),
        )
    for r, o in zip(checks(), read((ROOT / "results/release/first/readings.json"))):
        x, z = o["raw"], o["display"]
        flags = (["error"] if r["expected"] != x["action"] else []) + (
            ["change"] if x["action"] != z["action"] else []
        )
        card(
            "release",
            r["id"],
            r["reply"],
            flags,
            label("Model", x["action"], x["action"] != r["expected"])
            + label("Displayed", z["action"]),
            field("Request", r["request"])
            + field("Designed test", r["tests"])
            + field("Expected action", r["expected"]),
            detail(x, z),
        )
    for r in read((ROOT / "results/timing.json"))["rows"]:
        x, z = r["raw"], r["display"]
        card(
            "time",
            r["id"],
            r["reply"],
            [],
            label("Action", z["action"]) + label("Tone", z["tone"]),
            field("Request", r["request"])
            + field("Purpose", "Exploratory follow-up to C21. No independent reference."),
            detail(x, z),
        )
    parts.append("""</main><footer>Qwen3.6 Plus via OpenRouter · The baseline only predicts actions. The initial model draft is retained for analysis and is never sent to a teammate.</footer>
<script>
const scores=__REFERENCE_SCORES__
const sel=s=>document.querySelector(s),rows=Array.from(document.querySelectorAll("details"))
const help={core:"Two raters. The summary compares the frozen reference against the first run. Orange text flags action errors. Open C21 to read the disputed decision boundary.",new:"These cases have constructed expectations. N07 shows the original inference about a roommate and the subsequent display safeguard.",style:"Only a courtesy preface changes within each pair. Compare tone separately from action.",release:"Additional checks after the repair. These targeted cases illustrate the display rules and have no independent human labels.",time:"Four follow-ups to C21. Only the reply changes in T2, T3 and T4.","":"The summary labels identify which two values are being compared."}
function updateScore(){
 const ref=sel("#labels").value, s=scores[ref]
 sel("#guide-score").textContent=s.correct+"/"+s.n+" correct · Macro-F1 "+s.macro_f1.toFixed(3)
 sel("#why").textContent=(ref==="pilot"?"The pilot labeled C21 Unclear. Both guided runs agreed with it.":"Both students labeled C21 Pending. Both guided runs answered Unclear, the only mismatch.")
}
function filter(){
 const set=sel("#set").value, word=sel("#query").value.trim().toLowerCase(), flag=sel("#filter").value
 for (let d of rows) d.hidden=!!((set&&d.dataset.set!==set)||!d.dataset.flag.includes(flag)||!d.textContent.toLowerCase().includes(word))
 const n=rows.filter(r=>!r.hidden).length
 sel("output").textContent=n+(n===1?" record":" records")
 sel("#help").textContent=help[set]
 sel("#panel").hidden=!!set&&set!=="core"
 sel("#toggle").textContent=n&&rows.every(r=>r.hidden||r.open)?"Collapse all":"Expand all"
}
sel("#labels").onchange=updateScore
sel("#query").oninput=filter
sel("#filter").onchange=filter
sel("#set").onchange=()=>{sel("#query").value="";sel("#filter").value="";filter()}
sel("#jump").onclick=()=>{
 sel("#set").value="core";sel("#query").value="C21";sel("#filter").value="";filter()
 const target=rows.find(r=>!r.hidden)
 if(target){target.open=true;target.querySelector("summary").focus();filter()}
}
updateScore()
sel("#toggle").onclick=()=>{const show=sel("#toggle").textContent==="Expand all";rows.forEach(r=>r.open=show&&!r.hidden);sel("#toggle").textContent=show?"Collapse all":"Expand all"}
filter()
</script></html>""")
    check(report["scores"]["pilot"] == report["scores"]["final"], "Compare both guided series")
    check([r["id"] for r in report["changed_references"]] == ["C21"], "Review casebook explanation")
    html = "".join(parts).replace("__REFERENCE_SCORES__", json.dumps(report["scores"]["final"]))
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        [
            "id",
            "request",
            "reply",
            "reference",
            "reference_tone",
            "baseline",
            "guided",
            "guided_tone",
            "evidence",
            "courtesy",
            "displayed_action",
            "displayed_suggestion",
        ]
    )
    w.writerows(outrows)
    return {"Casebook.html": html, "results/comparison.csv": f.getvalue()}


def verify(write=False):
    for name, text in render().items():
        file = ROOT / name
        if write:
            file.write_text(text, encoding="utf-8", newline="\n")
        else:
            check(file.read_text(encoding="utf-8") == text, "Outdated file: " + name)
    print(
        "Built casebook and comparison table."
        if write
        else "Verified the casebook and comparison table."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Rebuild the two derived files.")
    verify(parser.parse_args().write)
