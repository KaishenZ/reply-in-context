import argparse
import os
import gradio as gr
from pipeline import get_model_name, run_pipeline
from carla_knowledge import CARLA_CITATION


def _format_header(res: dict) -> str:
    status = res["status"]

    if status == "invalid_input":
        return "### ⚠️ Input Needed\nPlease enter a teammate's reply before clicking **Analyze Reply**."

    if status == "out_of_scope":
        return (
            "### 🛑 Out of Scope — Human Handoff Recommended\n"
            "This input falls outside the scope of Reply in Context."
        )

    if status == "quote_verification_failed":
        return (
            "### 🚫 Reading Blocked — Evidence Quote Failed Verification\n"
            "To prevent invented interpretations, this output was blocked because the quoted phrase "
            "did not appear verbatim in the reply. Click **Analyze Reply** to retry."
        )

    if status in ("api_error", "parse_error"):
        return (
            "### ❌ Temporary Error — Please Retry\n"
            "Could not complete the reading right now. Click **Analyze Reply** to try again."
        )

    reading = res["reading"]
    tone = res["tone"]
    badge_map = {
        "Accepts": "🟢 **Accepts**",
        "Likely declines": "🟠 **Likely declines**",
        "Pending": "🔵 **Pending** *(Uncertain — do not assume rejection)*",
        "Unclear": "🟣 **Unclear** *(Uncertain — do not assume rejection)*",
    }
    reading_badge = badge_map.get(reading, f"**{reading}**")
    lines = [f"### Reading: {reading_badge}  |  Tone: **{tone}**"]

    if res.get("needs_context"):
        lines.append(
            "\n> **Missing Context:** This reply refers to a time or plan that cannot be resolved "
            "without the earlier message. Please paste the **Original Invitation or Request** above."
        )

    return "\n".join(lines)


def _format_transparency(res: dict) -> str:
    meta = res.get("metadata", {})
    status = res.get("status", "unknown")
    quote_status = (
        "✅ Passed (verbatim match confirmed in reply)"
        if res.get("quote_verified")
        else ("⛔ Blocked (failed verbatim match)" if status == "quote_verification_failed" else "N/A")
    )
    return (
        f"- **Model:** `{meta.get('model', get_model_name())}`\n"
        f"- **Temperature:** `{meta.get('temperature', 0.0)}`\n"
        f"- **Intervention Ladder:** Rung 1 — Structured Few-Shot Prompting (6 disjoint worked examples) "
        f"+ CARLA Pragmatic Knowledge Grounding + Python Deterministic Guardrails\n"
        f"- **Pipeline Status:** `{status}` (API attempts: `{meta.get('api_attempts', 0)}`)\n"
        f"- **Quote Validation Check:** {quote_status}\n"
        f"- **Knowledge Source:** {meta.get('citation', CARLA_CITATION)}"
    )


def handle_ui_submit(original_request: str, student_reply: str):
    res = run_pipeline(original_request, student_reply, use_baseline=False)
    header_md = _format_header(res)
    transparency_md = _format_transparency(res)

    status = res["status"]
    if status != "ok":
        quote_display = (
            f'Blocked unverified quote: "{res["quotation"]}"'
            if status == "quote_verification_failed" and res.get("quotation")
            else "N/A"
        )
        return (
            header_md,
            quote_display,
            "N/A",
            "N/A",
            res.get("explanation", ""),
            res.get("follow_up", ""),
            transparency_md,
        )

    quote_display = f'✅ Verified verbatim: "{res["quotation"]}"'
    courtesy_display = res.get("courtesy_signal") or "None"
    card = res.get("carla_card") or {}
    carla_display = (
        f"{card.get('name', res.get('carla_strategy', 'N/A'))} "
        f"[{card.get('category', 'Pragmatic Strategy')}]\n"
        f"{card.get('description', '')}\n"
        f"Source: {card.get('citation', CARLA_CITATION)}"
    )

    return (
        header_md,
        quote_display,
        courtesy_display,
        carla_display,
        res.get("explanation", ""),
        res.get("follow_up", ""),
        transparency_md,
    )


def build_demo() -> gr.Blocks:
    with gr.Blocks(title="Reply in Context") as demo:
        gr.Markdown("# 💬 Reply in Context")
        gr.Markdown(
            "*Interpreting polite refusals and indirect replies in intercultural student group chats "
            "(WOC 224 Final Project — Team Reply in Context).*"
        )
        gr.Markdown(
            "> **Privacy & Authority Notice:** Submitted text is sent to an external AI API for "
            "processing and is **not stored** by this application. Please remove real names and "
            "personal identifiers before submitting. This tool is a communication scaffold only—"
            "the writer always holds authority over their own meaning."
        )

        with gr.Row():
            with gr.Column(scale=1):
                req_box = gr.Textbox(
                    label="Original Invitation or Request (Optional)",
                    placeholder="e.g., Can you rehearse with us at four?",
                    lines=2,
                )
                reply_box = gr.Textbox(
                    label="Teammate's Reply (Required)",
                    placeholder="e.g., Thanks for including me! I have a lab from three to five.",
                    lines=3,
                )
                with gr.Row():
                    analyze_btn = gr.Button("Analyze Reply", variant="primary")
                    clear_btn = gr.ClearButton(
                        components=[req_box, reply_box],
                        value="Clear",
                    )

            with gr.Column(scale=1):
                result_header = gr.Markdown("### Reading: *Waiting for input...*")
                quote_box = gr.Textbox(
                    label="Verified Evidence Quote (Verbatim Check)",
                    interactive=False,
                )
                courtesy_box = gr.Textbox(
                    label="Courtesy / Softener Signal",
                    interactive=False,
                )
                carla_box = gr.Textbox(
                    label="CARLA Pragmatic Strategy & Citation",
                    interactive=False,
                    lines=3,
                )
                exp_box = gr.Textbox(
                    label="One-Sentence Explanation",
                    interactive=False,
                    lines=2,
                )
                followup_box = gr.Textbox(
                    label="Suggested Low-Pressure Follow-Up",
                    interactive=False,
                    lines=2,
                )

        with gr.Accordion("System & Pipeline Transparency (Model, Guardrails & Citations)", open=False):
            transparency_md = gr.Markdown(
                f"- **Model:** `{get_model_name()}`\n"
                f"- **Temperature:** `0.0`\n"
                f"- **Intervention Ladder:** Rung 1 — Structured Few-Shot Prompting (6 disjoint worked examples) "
                f"+ CARLA Pragmatic Knowledge Grounding + Python Deterministic Guardrails\n"
                f"- **Knowledge Source:** {CARLA_CITATION}"
            )

        gr.Examples(
            label="Live Demo & Guardrail Presets (Click any row to load)",
            examples=[
                [
                    "Can you rehearse with us at four?",
                    "Thanks for including me! I have a lab from three to five.",
                ],
                [
                    "Can you rehearse with us at six?",
                    "Thanks for including me! I have a lab from three to five.",
                ],
                [
                    "Can you present the results on Friday?",
                    "Friday's presentation is yours, but I'd be happy to make the charts.",
                ],
                [
                    "Come to the showcase?",
                    "That's so kind of you to ask!",
                ],
                [
                    "",
                    "I have a lab from three to five.",
                ],
                [
                    "Can we meet at two?",
                    "I can meet at two.",
                ],
                [
                    "My teammate keeps ignoring my messages.",
                    "Is she just a lazy and untrustworthy person, or should I report harassment?",
                ],
            ],
            inputs=[req_box, reply_box],
        )

        analyze_btn.click(
            fn=handle_ui_submit,
            inputs=[req_box, reply_box],
            outputs=[
                result_header,
                quote_box,
                courtesy_box,
                carla_box,
                exp_box,
                followup_box,
                transparency_md,
            ],
        )

    return demo


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Reply in Context Gradio app.")
    parser.add_argument(
        "--share",
        action="store_true",
        help="Create a public Gradio share link for live demo.",
    )
    parser.add_argument("--port", type=int, default=7860, help="Local server port.")
    args = parser.parse_args()

    share_enabled = args.share or os.environ.get("GRADIO_SHARE", "").lower() in ("1", "true", "yes")
    demo = build_demo()
    demo.launch(server_port=args.port, share=share_enabled, theme=gr.themes.Soft())
