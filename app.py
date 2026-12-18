"""Gradio UI. Run locally with python app.py. No public tunnel or saved conversations."""

import json
import os
import re
from html import escape

os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
import gradio as gr
import pipeline as p
from display import display_result

DEMOS = json.loads((p.ROOT / "data/demo.json").read_text(encoding="utf-8"))
HEAD = """<header class="mast"><div class="identity"><svg aria-hidden="true" width="48" height="48"
 viewBox="0 0 48 48"><rect width="48" height="48" rx="13" fill="#144e4a"/>
 <path d="M10 12H31V26H19L13 31V26H10Z" fill="#d1f8e7"/>
 <path d="M22 21H38V34H34V39L28 34H22Z" fill="#ffb980"/></svg>
 <div><h1>Reply in Context</h1><p>Reading invitations and requests in student teams</p></div></div>
 <div class="byline">WOC 224 &nbsp; / &nbsp; FALL 2026<br><strong>Sean Wan &amp; Kaishen Zhang</strong></div></header>"""
FOOT = f"""<div class="base"><div><b>Few-shot prompting</b> &nbsp;·&nbsp; {escape(p.MODEL)} via OpenRouter<br>
 <span>Gradio → Python checks → Responses API → evidence &amp; reply checks</span></div>
 <div class="credits"><a href="{p.SOURCE}" target="_blank" rel="noopener noreferrer">CARLA · Refusals ↗</a><br>
 <span>Static guide · Team-defined action and tone labels</span></div></div>"""
EMPTY = """<section class="standby" aria-live="polite">
 <div class="kicker">02 &nbsp; / &nbsp; Your reading</div>
 <h2>Did they say yes?</h2>
 <p>Appreciation and a commitment can sound similar. Check them separately.</p>
 <div class="outline"><b>Action</b><span>What did the writer agree to?</span></div>
 <div class="outline"><b>Tone</b><span>How does the wording sound?</span></div>
 <div class="outline"><b>Next reply</b><span>How can you respond without pressure?</span></div></section>"""
BUSY = """<section class="standby" role="status"><div class="kicker">02 &nbsp; / &nbsp; Your reading</div>
 <h2>Reading the exchange…</h2><p>Comparing the request with the reply and checking the quoted words.</p></section>"""
INTRO = """<div class="kicker">01 &nbsp; / &nbsp; The exchange</div>"""
PRIVACY = """<p class="note"><b>Use fictional or anonymized messages.</b> The text goes to OpenRouter and its model provider. This app keeps no chat history.</p>"""
TITLES = {
    "empty": "Add a reply",
    "context": "Add the earlier request",
    "long": "Shorten the exchange",
    "private": "Remove private details",
    "handoff": "Speak with a person",
    "outside": "Outside this tool’s scope",
    "api": "No reading available",
    "key": "Check the connection",
    "access": "Check access",
    "invalid": "Answer withheld",
    "quote": "Evidence check failed",
    "detail": "Check the details",
}


def view(r):
    status = r["status"]
    if status != "ok":
        referral = (
            f'<a class="support" href="{p.SUPPORT}" target="_blank" rel="noopener noreferrer">'
            "DKU Office of Case Management ↗</a>"
            if status == "handoff"
            else ""
        )
        where = "Stopped before sending" if not r["attempts"] else "Reading withheld"
        return (
            f'<section class="standby" role="alert"><div class="kicker">02 &nbsp; / &nbsp; {where}</div>'
            f"<h2>{TITLES[status]}</h2><p>{escape(r['message'])}</p>{referral}</section>"
        )
    clean = {k: escape(v) for k, v in r.items() if isinstance(v, str)}
    courtesy = f"“{clean['courtesy']}”" if clean["courtesy"] else "No separate phrase flagged"
    reminder = (
        "Add the earlier request and try again."
        if r["needs_context"]
        else clean.get("advice", "The writer has the final say. Check before changing plans.")
    )
    indicator = "Wording checked" if len(r["attempts"]) == 1 else "Wording checked after retry"
    style = p.ACTIONS.index(r["action"])
    return f"""<section class="reading" aria-live="polite">
    <div class="kicker">02 &nbsp; / &nbsp; One possible reading</div>
    <div class="labels"><div><small>Action</small><h2 class="act{style}">{clean["action"]}</h2></div>
    <div><small>Tone</small><h2>{clean["tone"]}</h2></div></div>
    <div class="proof"><b>Reply evidence</b> <span>✓ {indicator}</span></div>
    <div class="extract">“{clean["quote"]}”</div>
    <p class="why">{clean["why"]}</p>
    <div class="courtesy"><b>Courtesy</b> &nbsp; {courtesy}</div>
    <div class="suggest"><small>Suggested reply</small><p>{clean["follow"]}</p></div>
    <p class="advice">{reminder}</p></section>"""


CHARACTER = re.compile(
    r"\b(?:bad|awful|terrible|horrible|worthless|unreliable) (?:teammate|classmate|partner|person|friend)\b",
    re.I,
)


def interpret(request, reply):
    yield BUSY
    try:
        if CHARACTER.search(f"{request or ''} {reply or ''}"):
            yield view({"status": "handoff", "message": p.HANDOFF, "attempts": []})
            return
        yield view(display_result(p.run(request, reply), request or "", reply or ""))
    except Exception:
        yield view({"status": "api", "message": p.MESSAGES["api"], "attempts": [{}]})


def preset(req, rep):
    return lambda: (req, rep, EMPTY)


def build():
    theme = gr.themes.Base(
        font=["Helvetica Neue", "Arial", "sans-serif"], font_mono=["Menlo", "monospace"]
    )
    css = (p.ROOT / "style.css").read_text(encoding="utf-8")
    with gr.Blocks(title="Reply in Context", theme=theme, css=css, analytics_enabled=False) as ui:
        gr.HTML(HEAD)
        with gr.Row(elem_id="cases", equal_height=True):
            gr.HTML('<b class="example-label">Try an example</b>')
            buttons = [gr.Button(name, size="sm", min_width=104) for name, _, _ in DEMOS]
        with gr.Row(elem_id="desk", equal_height=True):
            with gr.Column(scale=10, min_width=310, elem_id="editor"):
                gr.HTML(INTRO)
                request = gr.Textbox(
                    label="Original request  ·  optional",
                    lines=2,
                    max_lines=4,
                    placeholder="What did you ask your teammate?",
                    elem_id="request",
                    show_copy_button=False,
                )
                reply = gr.Textbox(
                    label="Teammate’s reply",
                    lines=3,
                    max_lines=6,
                    placeholder="Enter their exact words in English.",
                    elem_id="reply",
                )
                with gr.Row(elem_id="actions"):
                    submit = gr.Button(
                        "Read the reply  →",
                        variant="primary",
                        scale=4,
                        min_width=132,
                        elem_id="submit",
                    )
                    reset = gr.Button("Clear", scale=1, min_width=74, elem_id="clear")
                gr.HTML(PRIVACY)
            with gr.Column(scale=12, min_width=310, elem_id="result"):
                output = gr.HTML(EMPTY, elem_id="answer")
        gr.HTML(FOOT)
        job = submit.click(
            interpret,
            [request, reply],
            output,
            show_progress="hidden",
            concurrency_limit=2,
            api_name=False,
        )
        for b, (_, a, t) in zip(buttons, DEMOS):
            b.click(
                preset(a, t),
                None,
                [request, reply, output],
                queue=False,
                cancels=[job],
                show_progress="hidden",
                api_name=False,
            )
        reset.click(
            preset("", ""),
            None,
            [request, reply, output],
            queue=False,
            cancels=[job],
            show_progress="hidden",
            api_name=False,
        )
        for box in (request, reply):
            box.input(
                lambda: EMPTY,
                None,
                output,
                queue=False,
                show_progress="hidden",
                cancels=[job],
                api_name=False,
                trigger_mode="always_last",
            )
    return ui


if __name__ == "__main__":
    build().queue(max_size=8).launch(
        server_name="127.0.0.1",
        share=False,
        show_api=False,
        show_error=False,
        inbrowser=False,
        enable_monitoring=False,
    )
