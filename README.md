# Reply in Context

**Reading polite refusals and indirect replies in intercultural student group chats**  
WOC 224: AI for Intercultural Communication (Fall 2026) — Team Reply in Context

## Overview

`Reply in Context` is a low-code AI prototype designed for university students using English as a lingua franca in intercultural project teams. Given an optional original invitation/request and a teammate's reply, the tool:

1. Separates **Action Reading** (`Accepts`, `Likely declines`, `Pending`, `Unclear`) from **Affective Tone** (`Positive`, `Negative`, `Neutral`, `Mixed or unclear`).
2. Grounds its interpretation in the **University of Minnesota CARLA** taxonomy (*Refusals: Functions and Classifications*) and displays the matched strategy and citation.
3. Enforces **Python deterministic guardrails**:
   - **Verbatim Quote Validation**: confirms the cited evidence appears word-for-word in the reply; blocks unverified outputs and prompts retry.
   - **API Retry & Graceful Degradation**: automatically retries transient API errors and displays a clean retry notice without crashing.
   - **Missing Context Detection**: asks the user to supply the earlier message when a reply refers to an unresolved time or plan.
   - **Out-of-Scope / Human Handoff**: blocks harassment, abuse, or character-judgment queries and refers users to their course instructor or Duke Kunshan University Campus Support.

## Architecture (Intervention Ladder)

- **Rung 1 — Prompt Engineering with Worked Examples (Few-Shot Prompting)**: structured system instructions + 6 disjoint worked examples + Pydantic JSON schema enforcement + CARLA pragmatic knowledge grounding + Python post-processing guardrails.
- **Model**: Configurable via `.env` (default `gpt-5.4`, `temperature=0.0`) through an OpenAI-compatible API endpoint.

## Quick Start

### 1. Configure API Credentials

Copy `.env.example` to `.env` and set your credentials:

```bash
cp .env.example .env
```

### 2. Run the Gradio Web App

```bash
# Local only (http://127.0.0.1:7860)
.venv/bin/python app.py

# With public Gradio share link (recommended for live demo)
.venv/bin/python app.py --share
```

### 3. Run Automated Guardrail & Retry Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Tests verify:
- Verbatim quote-verification failure blocking & retry recovery
- API transient error retry & exhausted-retry graceful fallback
- Out-of-scope harassment & character-judgment handling with DKU Campus Support referral
- Empty input and missing-context detection

### 4. Run 24-Case Evaluation & 8-Pair Fairness Check

```bash
# Run full Baseline vs. Reply in Context evaluation + 8 brevity fairness pairs
.venv/bin/python evaluate.py

# Export dual-annotator template for Kane & Sean
.venv/bin/python evaluate.py --export-template

# Compute inter-annotator agreement (raw % and Cohen's kappa) after labeling
.venv/bin/python evaluate.py --agreement data/annotation_template.csv
```

Frozen evaluation outputs are saved to `results/eval_results.json` and `results/eval_summary.md`.

## Sources & AI Assistance

- University of Minnesota, Center for Advanced Research on Language Acquisition (CARLA). *Refusals: Functions and Classifications* (Beebe, Takahashi, & Uliss-Weltz taxonomy).
- OpenAI-compatible API (`gpt-5.4`, `temperature=0.0`).
