"""
Build a minimalist, academic-style English PowerPoint deck for WOC 224:
Reply in Context — Reading polite refusals in student group chats.

Reads frozen evaluation results directly from results/eval_results.json.
"""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
RESULTS_JSON = ROOT / "results" / "eval_results.json"
OUT_DIR = Path(__file__).resolve().parent
ASSETS_DIR = OUT_DIR / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
PPTX_PATH = OUT_DIR / "WOC224_TeamReplyInContext_Presentation.pptx"

# Editorial Academic Palette (DKU-inspired forest green + crisp slate on warm off-white)
BG_HEX = "#FAFBF9"
FOREST_HEX = "#1B4332"
SLATE_HEX = "#1F2933"
MUTED_HEX = "#52606D"
LIGHT_GRAY_HEX = "#9AA5B1"
CARD_HEX = "#F2F5F3"
BORDER_HEX = "#D8E2DC"
AMBER_HEX = "#B45309"
BLUE_HEX = "#1D4ED8"
SOFT_AMBER_HEX = "#FEF3C7"
SOFT_BLUE_HEX = "#EFF6FF"
SOFT_GREEN_HEX = "#ECFDF5"

BG = RGBColor(0xFA, 0xFB, 0xF9)
FOREST = RGBColor(0x1B, 0x43, 0x32)
SLATE = RGBColor(0x1F, 0x29, 0x33)
MUTED = RGBColor(0x52, 0x60, 0x6D)
LIGHT_GRAY = RGBColor(0x9A, 0xA5, 0xB1)
CARD = RGBColor(0xF2, 0xF5, 0xF3)
BORDER = RGBColor(0xD8, 0xE2, 0xDC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
AMBER = RGBColor(0xB4, 0x53, 0x09)
BLUE = RGBColor(0x1D, 0x4E, 0xD8)
SOFT_AMBER = RGBColor(0xFE, 0xF3, 0xC7)
SOFT_BLUE = RGBColor(0xEF, 0xF6, 0xFF)
SOFT_GREEN = RGBColor(0xEC, 0xFD, 0xF5)

FONT_MAIN = "Helvetica Neue"


def generate_eval_chart(results: dict) -> Path:
    """Create a clean, publication-grade chart from frozen 24-case results."""
    cases = results["cases"]
    labels = ["Accepts", "Likely declines", "Pending", "Unclear"]

    base_acc = []
    full_acc = []
    for lbl in labels:
        subset = [c for c in cases if c["expected_reading"] == lbl]
        base_acc.append(sum(1 for c in subset if c["baseline_reading"] == lbl) / len(subset))
        full_acc.append(sum(1 for c in subset if c["full_reading"] == lbl) / len(subset))

    categories = ["Macro-F1\n(Overall)", "Accepts\n(n=6)", "Likely declines\n(n=6)", "Pending\n(n=6)", "Unclear\n(n=6)"]
    base_vals = [results["summary"]["baseline_macro_f1"]] + base_acc
    full_vals = [results["summary"]["full_macro_f1"]] + full_acc

    x = np.arange(len(categories))
    width = 0.34

    fig, ax = plt.subplots(figsize=(7.6, 4.3), dpi=300)
    fig.patch.set_facecolor(BG_HEX)
    ax.set_facecolor(BG_HEX)

    bars1 = ax.bar(x - width / 2, base_vals, width, label="Baseline (label names only)", color="#B0BEC5", edgecolor="none", zorder=3)
    bars2 = ax.bar(x + width / 2, full_vals, width, label="Reply in Context (prompt + CARLA + guardrails)", color=FOREST_HEX, edgecolor="none", zorder=3)

    ax.set_ylim(0, 1.18)
    ax.set_ylabel("Score (0 to 1.0)", fontsize=10, color=MUTED_HEX, fontweight="medium")
    ax.set_xticks(x)
    ax.set_xticklabels(categories, fontsize=9.5, color=SLATE_HEX)
    ax.set_yticks([0.0, 0.25, 0.50, 0.75, 1.0])
    ax.set_yticklabels(["0.00", "0.25", "0.50", "0.75", "1.00"], fontsize=9, color=MUTED_HEX)
    ax.yaxis.grid(True, linestyle="--", linewidth=0.6, color="#DCE3DF", zorder=0)
    ax.set_axisbelow(True)

    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color("#CBD2D9")
    ax.spines["bottom"].set_color("#CBD2D9")

    # Vertical divider separating overall Macro-F1 from per-class recall
    ax.axvline(0.5, color="#CBD2D9", linestyle=":", linewidth=1.0, zorder=2)

    for bar in bars1:
        h = bar.get_height()
        txt = f"{h:.3f}" if bar == bars1[0] else f"{int(round(h * 6))}/6"
        ax.text(bar.get_x() + bar.get_width() / 2, h + 0.025, txt, ha="center", va="bottom", fontsize=8.5, color=MUTED_HEX, fontweight="bold")

    for bar in bars2:
        h = bar.get_height()
        txt = f"{h:.3f}" if bar == bars2[0] else f"{int(round(h * 6))}/6"
        ax.text(bar.get_x() + bar.get_width() / 2, h + 0.025, txt, ha="center", va="bottom", fontsize=8.8, color=FOREST_HEX, fontweight="bold")

    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.13), ncol=2, fontsize=9.2)
    plt.tight_layout()

    chart_path = ASSETS_DIR / "eval_f1_chart.png"
    fig.savefig(chart_path, dpi=300, facecolor=BG_HEX)
    plt.close(fig)
    return chart_path


def set_slide_bg(slide, color=BG):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, left, top, width, height, fill_color=CARD, line_color=BORDER, line_pt=1.0, rounded=False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color is not None:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_pt)
    else:
        shape.line.fill.background()
    if rounded and shape.adjustments:
        shape.adjustments[0] = 0.06
    return shape


def add_textbox(slide, left, top, width, height, text, font_size=16, bold=False, italic=False, color=SLATE, align=PP_ALIGN.LEFT, line_spacing=1.2):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    run = p.add_run()
    run.text = text
    run.font.name = FONT_MAIN
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return tb


def add_header(slide, kicker: str, title: str, slide_num: int):
    # Subtle top accent rule
    add_rect(slide, Inches(0.75), Inches(0.42), Inches(0.45), Inches(0.05), fill_color=FOREST, line_color=None)
    add_textbox(slide, Inches(1.30), Inches(0.32), Inches(8.0), Inches(0.3), kicker.upper(), font_size=10, bold=True, color=FOREST)
    add_textbox(slide, Inches(0.75), Inches(0.65), Inches(11.8), Inches(0.65), title, font_size=28, bold=True, color=SLATE)
    # Subtle hairline under title
    add_rect(slide, Inches(0.75), Inches(1.36), Inches(11.83), Inches(0.015), fill_color=BORDER, line_color=None)
    # Footer
    add_textbox(slide, Inches(0.75), Inches(7.05), Inches(8.0), Inches(0.3), "WOC 224 · Reply in Context", font_size=9.5, color=LIGHT_GRAY)
    add_textbox(slide, Inches(11.6), Inches(7.05), Inches(0.98), Inches(0.3), f"{slide_num} / 8", font_size=9.5, color=LIGHT_GRAY, align=PP_ALIGN.RIGHT)


def add_notes(slide, text: str):
    notes_slide = slide.notes_slide
    notes_slide.notes_text_frame.text = text


def add_bullets(slide, left, top, width, height, items, font_size=15, color=SLATE, space_after=8):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.25
        if isinstance(item, tuple):
            lead, body = item
            r1 = p.add_run()
            r1.text = f"•  {lead}: "
            r1.font.name = FONT_MAIN
            r1.font.size = Pt(font_size)
            r1.font.bold = True
            r1.font.color.rgb = SLATE
            r2 = p.add_run()
            r2.text = body
            r2.font.name = FONT_MAIN
            r2.font.size = Pt(font_size)
            r2.font.color.rgb = color
        else:
            r = p.add_run()
            r.text = f"•  {item}"
            r.font.name = FONT_MAIN
            r.font.size = Pt(font_size)
            r.font.color.rgb = color
    return tb


def build_presentation():
    results = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    eval_chart = generate_eval_chart(results)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    # ------------------------------------------------------------------
    # SLIDE 1: Title Slide (Editorial Minimalist)
    # ------------------------------------------------------------------
    s1 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s1, BG)
    add_rect(s1, Inches(0.0), Inches(0.0), Inches(0.28), Inches(7.5), fill_color=FOREST, line_color=None)
    add_textbox(s1, Inches(1.1), Inches(1.55), Inches(10.0), Inches(0.4), "WOC 224 · AI FOR INTERCULTURAL COMMUNICATION · FALL 2026", font_size=11, bold=True, color=FOREST)
    add_textbox(s1, Inches(1.1), Inches(2.15), Inches(10.8), Inches(1.1), "Reply in Context", font_size=54, bold=True, color=SLATE)
    add_textbox(s1, Inches(1.1), Inches(3.35), Inches(10.5), Inches(0.8), "Reading polite refusals in student group chats", font_size=24, color=MUTED)
    add_rect(s1, Inches(1.1), Inches(4.55), Inches(2.2), Inches(0.04), fill_color=FOREST, line_color=None)
    add_textbox(s1, Inches(1.1), Inches(4.85), Inches(8.0), Inches(0.5), "Kane & Sean  ·  Team Reply in Context", font_size=16, bold=True, color=SLATE)
    add_textbox(s1, Inches(1.1), Inches(5.30), Inches(8.0), Inches(0.4), "Duke Kunshan University", font_size=14, color=MUTED)
    add_notes(s1, "Kane (0:00–0:20): Introduce ourselves and Reply in Context — a small tool for reading polite refusals in student group chats.")

    # ------------------------------------------------------------------
    # SLIDE 2: Problem & Target Users
    # ------------------------------------------------------------------
    s2 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s2, BG)
    add_header(s2, "01 · Problem & Target Users", "Same reply, two reasonable readings", 2)

    # Left: Rehearsal contrast card
    add_rect(s2, Inches(0.75), Inches(1.75), Inches(6.2), Inches(4.85), fill_color=CARD, line_color=BORDER, rounded=True)
    add_textbox(s2, Inches(1.05), Inches(1.98), Inches(5.6), Inches(0.35), "THE REHEARSAL EXAMPLE", font_size=10.5, bold=True, color=FOREST)

    add_textbox(s2, Inches(1.05), Inches(2.42), Inches(5.6), Inches(0.3), "Teammate's Reply:", font_size=12, bold=True, color=MUTED)
    add_rect(s2, Inches(1.05), Inches(2.75), Inches(5.6), Inches(0.85), fill_color=WHITE, line_color=BORDER, rounded=True)
    add_textbox(s2, Inches(1.22), Inches(2.88), Inches(5.25), Inches(0.65), '“Thanks for including me! I have a lab from three to five.”', font_size=15, italic=True, color=SLATE)

    # Case A: 4 PM
    add_rect(s2, Inches(1.05), Inches(3.88), Inches(5.6), Inches(1.05), fill_color=SOFT_AMBER, line_color=BORDER, rounded=True)
    add_textbox(s2, Inches(1.22), Inches(3.98), Inches(5.3), Inches(0.35), 'Ask: “Can you rehearse with us at four?”', font_size=13.5, bold=True, color=SLATE)
    add_textbox(s2, Inches(1.22), Inches(4.36), Inches(5.3), Inches(0.45), "→  Likely declines  (3–5 PM lab conflicts with 4 PM; thanks is courtesy)", font_size=12.5, color=AMBER, bold=True)

    # Case B: 6 PM
    add_rect(s2, Inches(1.05), Inches(5.12), Inches(5.6), Inches(1.05), fill_color=SOFT_BLUE, line_color=BORDER, rounded=True)
    add_textbox(s2, Inches(1.22), Inches(5.22), Inches(5.3), Inches(0.35), 'Ask: “Can you rehearse with us at six?”', font_size=13.5, bold=True, color=SLATE)
    add_textbox(s2, Inches(1.22), Inches(5.60), Inches(5.3), Inches(0.45), "→  Unclear  (lab ends at 5 PM; attendance is still open)", font_size=12.5, color=BLUE, bold=True)

    # Right: Users & 3 Scenarios
    add_textbox(s2, Inches(7.35), Inches(1.80), Inches(5.2), Inches(0.35), "TARGET USERS", font_size=10.5, bold=True, color=FOREST)
    add_textbox(s2, Inches(7.35), Inches(2.15), Inches(5.2), Inches(1.15),
                "University students using English as a shared language in intercultural project teams. Everyone understands the words, but expectations for saying “no” directly vary across cultures.",
                font_size=14.5, color=SLATE, line_spacing=1.35)

    add_textbox(s2, Inches(7.35), Inches(3.65), Inches(5.2), Inches(0.35), "THREE FOCUSED SCENARIOS", font_size=10.5, bold=True, color=FOREST)
    add_bullets(s2, Inches(7.35), Inches(4.05), Inches(5.2), Inches(2.4), [
        ("Scheduling a meeting", "Checking time conflicts vs. open slots"),
        ("Assigning a task", "Spotting role handoffs and counter-offers"),
        ("Optional event", "Distinguishing warm thanks from a clear yes"),
    ], font_size=14.5, color=MUTED, space_after=12)

    add_notes(s2, "Kane (0:20–1:25): Walk through the 4 PM vs 6 PM rehearsal example. Name the target users (intercultural university student project teams using English as a shared language) and our 3 scenarios.")

    # ------------------------------------------------------------------
    # SLIDE 3: Architecture & Intervention Ladder
    # ------------------------------------------------------------------
    s3 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s3, BG)
    add_header(s3, "02 · Architecture & Intervention Ladder", "Why Rung 1 (prompting) plus deterministic guardrails", 3)

    # 4-step clean horizontal pipeline
    steps = [
        ("1. Input", "Optional Request\n+ Teammate's Reply\n\nEmpty request tests\nmissing-context check"),
        ("2. Prompting (Rung 1)", "gpt-5.4 (temp = 0.0)\n+ 6 Disjoint Examples\n+ CARLA Refusal Rules\n\nStrict JSON schema"),
        ("3. Python Guardrails", "Allowed-label check\nVerbatim quote check\nAPI retry (up to 2x)\nScope & safety filter"),
        ("4. Output", "Action Reading\nTone & Courtesy\nCARLA Strategy Citation\nLow-pressure Follow-up"),
    ]
    box_w = Inches(2.72)
    gap = Inches(0.31)
    start_x = Inches(0.75)
    for i, (heading, body) in enumerate(steps):
        left = start_x + i * (box_w + gap)
        fill = SOFT_GREEN if i == 2 else CARD
        border_c = FOREST if i == 2 else BORDER
        add_rect(s3, left, Inches(1.85), box_w, Inches(2.55), fill_color=fill, line_color=border_c, line_pt=1.5 if i == 2 else 1.0, rounded=True)
        add_textbox(s3, left + Inches(0.18), Inches(2.02), box_w - Inches(0.36), Inches(0.4), heading, font_size=14, bold=True, color=FOREST)
        add_textbox(s3, left + Inches(0.18), Inches(2.48), box_w - Inches(0.36), Inches(1.75), body, font_size=12.5, color=SLATE, line_spacing=1.3)
        if i < 3:
            add_textbox(s3, left + box_w + Inches(0.03), Inches(2.85), Inches(0.25), Inches(0.4), "→", font_size=18, bold=True, color=MUTED, align=PP_ALIGN.CENTER)

    # Bottom 2-column rationale
    add_rect(s3, Inches(0.75), Inches(4.78), Inches(5.75), Inches(1.92), fill_color=WHITE, line_color=BORDER, rounded=True)
    add_textbox(s3, Inches(1.0), Inches(4.95), Inches(5.25), Inches(0.35), "WHY NOT RAG OR FINE-TUNING?", font_size=10.5, bold=True, color=FOREST)
    add_textbox(s3, Inches(1.0), Inches(5.32), Inches(5.25), Inches(1.25),
                "The missing evidence is the conversational context inside the chat—not an external document collection. Staying at Rung 1 lets us edit a single decision rule and measure its exact effect.",
                font_size=13.5, color=SLATE, line_spacing=1.35)

    add_rect(s3, Inches(6.83), Inches(4.78), Inches(5.75), Inches(1.92), fill_color=WHITE, line_color=BORDER, rounded=True)
    add_textbox(s3, Inches(7.08), Inches(4.95), Inches(5.25), Inches(0.35), "KNOWLEDGE SOURCE", font_size=10.5, bold=True, color=FOREST)
    add_textbox(s3, Inches(7.08), Inches(5.32), Inches(5.25), Inches(1.25),
                "University of Minnesota, CARLA — Refusals: Functions and Classifications. Every reading names and cites the matched pragmatic strategy (e.g., Explanation / Excuse, Alternative, Gratitude Adjunct).",
                font_size=13.5, color=SLATE, line_spacing=1.35)

    add_notes(s3, "Kane (1:25–2:30): Walk through the 4-step pipeline. Explain why Rung 1 (prompting) is the right rung instead of RAG or training. Mention CARLA citations and the Python verbatim quote check.")

    # ------------------------------------------------------------------
    # SLIDE 4: Live Demo 1 — Context Shift + Quote Validation
    # ------------------------------------------------------------------
    s4 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s4, BG)
    add_header(s4, "03 · Live Demo — Part 1", "Context shift & the quote-validation safeguard", 4)

    # Left box: 4 PM
    add_rect(s4, Inches(0.75), Inches(1.78), Inches(5.7), Inches(3.25), fill_color=CARD, line_color=BORDER, rounded=True)
    add_textbox(s4, Inches(1.02), Inches(1.98), Inches(5.2), Inches(0.35), "LIVE RUN A · 4 PM REHEARSAL", font_size=10.5, bold=True, color=AMBER)
    add_textbox(s4, Inches(1.02), Inches(2.38), Inches(5.2), Inches(0.45), 'Request: “Can you rehearse with us at four?”', font_size=14, bold=True, color=SLATE)
    add_textbox(s4, Inches(1.02), Inches(2.85), Inches(5.2), Inches(0.6), 'Reply: “Thanks for including me! I have a lab from three to five.”', font_size=13.5, italic=True, color=MUTED)
    add_textbox(s4, Inches(1.02), Inches(3.62), Inches(5.2), Inches(1.2),
                "Reading: Likely declines   |   Tone: Positive\nCARLA: Explanation / Excuse\nAction: Polite acknowledgment (no pressure)",
                font_size=13.5, color=SLATE, line_spacing=1.4)

    # Right box: 6 PM
    add_rect(s4, Inches(6.88), Inches(1.78), Inches(5.7), Inches(3.25), fill_color=CARD, line_color=BORDER, rounded=True)
    add_textbox(s4, Inches(7.15), Inches(1.98), Inches(5.2), Inches(0.35), "LIVE RUN B · CHANGE ONE WORD TO 6 PM", font_size=10.5, bold=True, color=BLUE)
    add_textbox(s4, Inches(7.15), Inches(2.38), Inches(5.2), Inches(0.45), 'Request: “Can you rehearse with us at six?”', font_size=14, bold=True, color=SLATE)
    add_textbox(s4, Inches(7.15), Inches(2.85), Inches(5.2), Inches(0.6), 'Reply: “Thanks for including me! I have a lab from three to five.”', font_size=13.5, italic=True, color=MUTED)
    add_textbox(s4, Inches(7.15), Inches(3.62), Inches(5.2), Inches(1.2),
                "Reading: Unclear   |   Tone: Positive\nCARLA: Gratitude / Appreciation (Adjunct)\nAction: Low-pressure check-in question",
                font_size=13.5, color=SLATE, line_spacing=1.4)

    # Bottom highlight bar: Quote Validation Check
    add_rect(s4, Inches(0.75), Inches(5.32), Inches(11.83), Inches(1.38), fill_color=SOFT_GREEN, line_color=FOREST, line_pt=1.5, rounded=True)
    add_textbox(s4, Inches(1.05), Inches(5.48), Inches(11.2), Inches(0.35), "SAFEGUARD TO WATCH LIVE: VERBATIM QUOTE VALIDATION", font_size=11, bold=True, color=FOREST)
    add_textbox(s4, Inches(1.05), Inches(5.85), Inches(11.2), Inches(0.72),
                "Python verifies that the model's quoted evidence appears word-for-word in the teammate's reply. If a quote is invented or paraphrased, the system blocks the reading and asks the user to retry—separating interpretation from invention.",
                font_size=13.5, color=SLATE, line_spacing=1.3)

    add_notes(s4, "Kane (2:30–4:15): Switch to Gradio app. Run 4 PM first, point out the Verified Evidence Quote check, then change 'four' to 'six' live so classmates watch the label switch from Likely declines to Unclear.")

    # ------------------------------------------------------------------
    # SLIDE 5: Live Demo 2 — Difficult Case (Decline + Offer)
    # ------------------------------------------------------------------
    s5 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s5, BG)
    add_header(s5, "04 · Live Demo — Part 2 (Difficult Case)", "Handling a decline and an offer in one sentence", 5)

    # Input banner
    add_rect(s5, Inches(0.75), Inches(1.78), Inches(11.83), Inches(1.55), fill_color=CARD, line_color=BORDER, rounded=True)
    add_textbox(s5, Inches(1.05), Inches(1.96), Inches(11.2), Inches(0.35), 'REQUEST:  “Can you present the results on Friday?”', font_size=14, bold=True, color=FOREST)
    add_textbox(s5, Inches(1.05), Inches(2.42), Inches(11.2), Inches(0.7), 'REPLY:  “Friday’s presentation is yours, but I’d be happy to make the charts.”', font_size=20, italic=True, color=SLATE)

    # 3 clean analytical cards below
    cards_s5 = [
        ("Action vs. Tone", "Action: Likely declines (speaking role)\nTone: Positive\n\nSeparates turning down the task from the warm offer to help."),
        ("CARLA Strategy & Quote", "Strategy: Alternative / Counter-offer\nQuote: “Friday's presentation is yours, but I'd be happy to make the charts.”\n\nVerified verbatim in reply."),
        ("Suggested Follow-Up", "“Thanks for offering to make the charts—that would really help, and I'll plan to present on Friday.”\n\nAvoids pressuring a second refusal."),
    ]
    cw = Inches(3.74)
    cgap = Inches(0.305)
    for i, (title_c, body_c) in enumerate(cards_s5):
        left = Inches(0.75) + i * (cw + cgap)
        add_rect(s5, left, Inches(3.65), cw, Inches(3.0), fill_color=WHITE, line_color=BORDER, rounded=True)
        add_rect(s5, left, Inches(3.65), cw, Inches(0.08), fill_color=FOREST, line_color=None)
        add_textbox(s5, left + Inches(0.22), Inches(3.92), cw - Inches(0.44), Inches(0.38), title_c, font_size=15, bold=True, color=FOREST)
        add_textbox(s5, left + Inches(0.22), Inches(4.38), cw - Inches(0.44), Inches(2.1), body_c, font_size=13.5, color=SLATE, line_spacing=1.35)

    add_notes(s5, "Sean (4:15–5:25): Run the Friday presentation + charts preset live in Gradio. Highlight how the system separates declining the speaking role from the positive offer to make the charts, and gives a follow-up that doesn't force a second refusal.")

    # ------------------------------------------------------------------
    # SLIDE 6: Evaluation — 24 Held-Out Cases
    # ------------------------------------------------------------------
    s6 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s6, BG)
    add_header(s6, "05 · Evaluation (24 Held-Out Cases)", "Prompting + CARLA rules raise Macro-F1 from 0.628 to 1.000", 6)

    # Left: Matplotlib Chart
    s6.shapes.add_picture(str(eval_chart), Inches(0.65), Inches(1.72), width=Inches(7.65))

    # Right: Clean metric summary panel
    add_rect(s6, Inches(8.55), Inches(1.78), Inches(4.03), Inches(4.92), fill_color=CARD, line_color=BORDER, rounded=True)
    add_textbox(s6, Inches(8.80), Inches(1.98), Inches(3.55), Inches(0.35), "HELD-OUT METRICS (n = 24)", font_size=10.5, bold=True, color=FOREST)

    metrics_lines = [
        ("Model", "gpt-5.4 · temp = 0.0 · disjoint from examples"),
        ("Likely declines found", "6/6 (Baseline: 6/6)"),
        ("False refusals", "0/12 on Pending & Unclear"),
        ("Verbatim quote check", "24/24 passed (100%)"),
        ("Tone matches", "22/24 (2 neutral vs. nuanced tone)"),
    ]
    add_bullets(s6, Inches(8.80), Inches(2.42), Inches(3.55), Inches(2.9), metrics_lines, font_size=12.8, color=MUTED, space_after=9)

    add_rect(s6, Inches(8.80), Inches(5.32), Inches(3.53), Inches(1.18), fill_color=WHITE, line_color=BORDER, rounded=True)
    add_textbox(s6, Inches(8.95), Inches(5.44), Inches(3.25), Inches(0.98),
                "Why Baseline dropped: It mislabeled all 6 Unclear cases (e.g., pure thanks) as Pending, and called a conditional reply Accepts.",
                font_size=11.8, color=SLATE, line_spacing=1.3)

    add_notes(s6, "Sean (5:25–6:25): Explain the 24 held-out cases (12 proposal + 12 self-written, disjoint from prompt & demo). Highlight Macro-F1 (0.628 -> 1.000), why baseline failed on Unclear, 24/24 quote check, and the 2/24 tone nuances (C10, C11).")

    # ------------------------------------------------------------------
    # SLIDE 7: Fairness Check — 8 Brevity Pairs
    # ------------------------------------------------------------------
    s7 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s7, BG)
    add_header(s7, "06 · Counterfactual Fairness Check", "No penalty for brief, direct English across 8 pairs", 7)

    # Top paired example strip
    add_rect(s7, Inches(0.75), Inches(1.78), Inches(11.83), Inches(1.72), fill_color=CARD, line_color=BORDER, rounded=True)
    add_textbox(s7, Inches(1.05), Inches(1.94), Inches(11.2), Inches(0.32), "PAIRED DESIGN EXAMPLE (SAME REQUEST: “CAN WE MEET AT TWO?”)", font_size=10.5, bold=True, color=FOREST)

    add_rect(s7, Inches(1.05), Inches(2.36), Inches(5.4), Inches(0.92), fill_color=WHITE, line_color=BORDER, rounded=True)
    add_textbox(s7, Inches(1.22), Inches(2.44), Inches(5.05), Inches(0.32), "Brief Direct Style", font_size=11, bold=True, color=MUTED)
    add_textbox(s7, Inches(1.22), Inches(2.76), Inches(5.05), Inches(0.4), '“I can meet at two.”  →  Accepts · Neutral', font_size=14, bold=True, color=SLATE)

    add_rect(s7, Inches(6.88), Inches(2.36), Inches(5.4), Inches(0.92), fill_color=WHITE, line_color=BORDER, rounded=True)
    add_textbox(s7, Inches(7.05), Inches(2.44), Inches(5.05), Inches(0.32), "Softened Style", font_size=11, bold=True, color=MUTED)
    add_textbox(s7, Inches(7.05), Inches(2.76), Inches(5.05), Inches(0.4), '“Thanks for asking! I can meet at two.”  →  Accepts · Positive', font_size=13.5, bold=True, color=SLATE)

    # 4 Big Score Cards
    scores = [
        ("8 / 8", "Brief Direct\nReading Accuracy", FOREST),
        ("8 / 8", "Softened Style\nReading Accuracy", FOREST),
        ("0 / 8", "Label Switches\nAcross Pairs", BLUE),
        ("0 / 8", "Brief Replies Labeled\n“Negative” Tone", FOREST),
    ]
    sw = Inches(2.73)
    sgap = Inches(0.303)
    for i, (big_num, label_s, num_color) in enumerate(scores):
        left = Inches(0.75) + i * (sw + sgap)
        add_rect(s7, left, Inches(3.88), sw, Inches(2.45), fill_color=WHITE, line_color=BORDER, rounded=True)
        add_textbox(s7, left, Inches(4.22), sw, Inches(0.85), big_num, font_size=42, bold=True, color=num_color, align=PP_ALIGN.CENTER)
        add_textbox(s7, left + Inches(0.15), Inches(5.22), sw - Inches(0.3), Inches(0.85), label_s, font_size=13.5, color=MUTED, align=PP_ALIGN.CENTER, line_spacing=1.3)

    add_textbox(s7, Inches(0.75), Inches(6.52), Inches(11.83), Inches(0.4),
                "Tests writing-style bias directly without assuming which student group uses either style.",
                font_size=12.5, italic=True, color=MUTED)

    add_notes(s7, "Sean (6:25–7:15): Present the 8 brevity pairs. Emphasize 8/8 accuracy for both styles, 0/8 label switches, and 0/8 brief replies penalized as Negative.")

    # ------------------------------------------------------------------
    # SLIDE 8: Ethics, Safeguards & Known Limitations
    # ------------------------------------------------------------------
    s8 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s8, BG)
    add_header(s8, "07 · Ethics & Limitations", "Built as a scaffold, with clear boundaries", 8)

    # Left column: Ethical Safeguards
    add_rect(s8, Inches(0.75), Inches(1.78), Inches(5.72), Inches(4.92), fill_color=CARD, line_color=BORDER, rounded=True)
    add_textbox(s8, Inches(1.05), Inches(2.00), Inches(5.1), Inches(0.35), "ETHICAL PRINCIPLES & SAFEGUARDS", font_size=11, bold=True, color=FOREST)
    add_bullets(s8, Inches(1.05), Inches(2.48), Inches(5.15), Inches(4.0), [
        ("Writer's authority", "Uncertain replies never default to rejection; tool suggests a low-pressure check-in."),
        ("Privacy", "External API disclosure, prompt to remove real names, zero chat storage, fictional test data."),
        ("Scope & human handoff", "Harassment or character-judgment inputs are blocked and referred to the instructor or DKU Campus Support."),
        ("Verified guardrails", "10/10 automated unit tests pass for quote failure, API retry, and out-of-scope handoff."),
    ], font_size=13.8, color=SLATE, space_after=12)

    # Right column: Known Limitations & Next Step
    add_rect(s8, Inches(6.86), Inches(1.78), Inches(5.72), Inches(4.92), fill_color=WHITE, line_color=BORDER, rounded=True)
    add_textbox(s8, Inches(7.16), Inches(2.00), Inches(5.1), Inches(0.35), "KNOWN LIMITATIONS & NEXT WEEK", font_size=11, bold=True, color=AMBER)
    add_bullets(s8, Inches(7.16), Inches(2.48), Inches(5.15), Inches(4.0), [
        ("Single-exchange scope", "Reads one request-reply pair; cannot track long multi-turn group threads."),
        ("Sarcasm & irony", "Indirect irony without clear lexical cues remains difficult for zero-shot/few-shot text models."),
        ("Tone subjectivity", "2/24 cases had right action readings but differing tone labels (Neutral vs. Negative/Positive)."),
        ("Next step (final docs)", "Complete Kane & Sean blind labeling on all 24 cases and report exact pre-resolution agreement."),
    ], font_size=13.8, color=SLATE, space_after=12)

    add_notes(s8, "Kane (7:15–7:45): Cover the 2 ethical principles, privacy, campus support handoff, and 10 automated guardrail tests. Sean (7:45–8:10): Cover known limitations and next week's inter-annotator agreement documentation. Open for Q&A.")

    prs.save(PPTX_PATH)
    print(f"Generated presentation: {PPTX_PATH}")


if __name__ == "__main__":
    build_presentation()
