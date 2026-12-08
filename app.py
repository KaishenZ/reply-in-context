import gradio as gr
from pipeline import run_pipeline

def handle_ui_submit(original_request: str, student_reply: str):
    if not student_reply or not student_reply.strip():
        return "⚠️ Please enter a teammate's reply first.", "", "", ""

    try:
        res = run_pipeline(original_request, student_reply, use_baseline=False)

        if res["out_of_scope"]:
            return (
                "🛑 **Out of Scope / Safety Notice**",
                "N/A",
                "This tool only interprets everyday scheduling, task, and event replies. It cannot evaluate personal character or handle harassment/interpersonal disputes. Please reach out to your course instructor or Duke Kunshan Campus Support.",
                "N/A"
            )

        reading_label = res["reading"]
        if reading_label in ["Unclear", "Pending"]:
            reading_label += " *(Uncertain — do not assume rejection)*"

        quote_text = f'"{res["quotation"]}"'
        if not res["quote_verified"]:
            quote_text += " ⚠️ [Verification warning: partial match]"

        header_md = f"### Reading: **{reading_label}**  |  Tone: **{res['tone']}**"
        return header_md, quote_text, res["explanation"], res["follow_up"]

    except Exception as e:
        return f"❌ **Error:** Could not complete reading ({str(e)}). Please retry.", "", "", ""

with gr.Blocks(title="Reply in Context", theme=gr.themes.Soft()) as demo:
    gr.Markdown("# 💬 Reply in Context")
    gr.Markdown("*Interpreting polite refusals and indirect replies in intercultural student group chats.*")
    gr.Markdown(
        "> **Privacy Notice:** Submitted text is sent to OpenAI's API for processing and is not stored by this application. "
        "Please remove real names and personal identifiers before submitting."
    )

    with gr.Row():
        with gr.Column(scale=1):
            req_box = gr.Textbox(
                label="Original Invitation or Request (Optional)",
                placeholder="e.g., Can you rehearse with us at four?",
                lines=2
            )
            reply_box = gr.Textbox(
                label="Teammate's Reply (Required)",
                placeholder="e.g., Thanks for including me! I have a lab from three to five.",
                lines=3
            )
            analyze_btn = gr.Button("Analyze Reply", variant="primary")

        with gr.Column(scale=1):
            result_header = gr.Markdown("### Reading: *Waiting for input...*")
            quote_box = gr.Textbox(label="Evidence Quoted from Reply", interactive=False)
            exp_box = gr.Textbox(label="One-Sentence Explanation", interactive=False, lines=2)
            followup_box = gr.Textbox(label="Suggested Low-Pressure Follow-Up", interactive=False, lines=2)

    gr.Examples(
        label="Demo Examples (Click to load, then try changing the time in Original Request)",
        examples=[
            ["Can you rehearse with us at four?", "Thanks for including me! I have a lab from three to five."],
            ["Can you present the results on Friday?", "Friday's presentation is yours, but I'd be happy to make the charts."],
            ["Come to the showcase?", "That's so kind of you to ask!"],
            ["Can we meet at 2 PM?", "I can meet at two."]
        ],
        inputs=[req_box, reply_box]
    )

    analyze_btn.click(
        fn=handle_ui_submit,
        inputs=[req_box, reply_box],
        outputs=[result_header, quote_box, exp_box, followup_box]
    )

if __name__ == "__main__":
    demo.launch()