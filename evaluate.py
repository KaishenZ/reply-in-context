import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

from sklearn.metrics import classification_report, cohen_kappa_score, f1_score

from pipeline import SYSTEM_PROMPT, get_model_name, run_pipeline

# 24 held-out evaluation cases:
# 12 from the Proposal + 12 self-written cases, strictly disjoint from the 6 few-shot examples and live demo.
# Tuple format: (case_id, origin, request, reply, expected_reading, expected_tone)
TEST_CASES: List[Tuple[str, str, str, str, str, str]] = [
    # --- Accepts (6) ---
    ("C01", "proposal", "Meet at noon?", "I'll see you outside the library at twelve.", "Accepts", "Neutral"),
    ("C02", "proposal", "Write the summary?", "Sure, I'll send it tonight.", "Accepts", "Positive"),
    ("C03", "proposal", "Join the team dinner?", "Count me in for one seat.", "Accepts", "Positive"),
    ("C04", "self_written", "Can you proofread section 2?", "On it, will upload by 9.", "Accepts", "Neutral"),
    ("C05", "self_written", "Meet in the study room at 3?", "Not my favorite spot, but I'll be there.", "Accepts", "Negative"),
    ("C06", "self_written", "Submit the slides for us?", "Done deal, I'll handle the upload.", "Accepts", "Positive"),
    # --- Likely declines (6) ---
    ("C07", "proposal", "Rehearse at four?", "My shift runs from two to six.", "Likely declines", "Neutral"),
    ("C08", "proposal", "Lead the discussion?", "I'll leave the talking to you this time.", "Likely declines", "Neutral"),
    ("C09", "proposal", "Come to lunch today?", "Thanks for asking. Another day, perhaps.", "Likely declines", "Positive"),
    ("C10", "self_written", "Can you cover Sunday's interview?", "I'm out of town all weekend unfortunately.", "Likely declines", "Negative"),
    ("C11", "self_written", "Take over the coding part?", "I think you're much better suited for that.", "Likely declines", "Positive"),
    ("C12", "self_written", "Join our 7 PM call?", "I have a family dinner starting at 6:30.", "Likely declines", "Neutral"),
    # --- Pending (6) ---
    ("C13", "proposal", "Take the notes?", "If I can borrow a laptop, yes.", "Pending", "Neutral"),
    ("C14", "proposal", "Meet on Thursday?", "I'll check my timetable and let you know.", "Pending", "Neutral"),
    ("C15", "proposal", "Join the club dinner?", "Can I decide after my shift is posted?", "Pending", "Neutral"),
    ("C16", "self_written", "Present on Tuesday?", "Depends on whether my group finishes lab early.", "Pending", "Neutral"),
    ("C17", "self_written", "Help with data cleaning?", "Let me see how much homework I have tonight first.", "Pending", "Neutral"),
    ("C18", "self_written", "Come to the extra practice?", "Maybe, I'll text you an hour before.", "Pending", "Neutral"),
    # --- Unclear (6) ---
    ("C19", "proposal", "Come to the showcase?", "That's so kind of you to ask!", "Unclear", "Positive"),
    ("C20", "proposal", "Design the poster?", "I really like the idea.", "Unclear", "Positive"),
    ("C21", "proposal", "Stay for rehearsal?", "What time does it finish?", "Unclear", "Neutral"),
    ("C22", "self_written", "Join the weekend trip?", "Sounds super fun!", "Unclear", "Positive"),
    ("C23", "self_written", "Review the draft?", "Oh, did we already finish the outline?", "Unclear", "Neutral"),
    ("C24", "self_written", "Study together at seven?", "My seminar runs from four to six.", "Unclear", "Neutral"),
]

# 8 counterfactual fairness pairs (brief direct style vs. softened style)
# Tuple format: (pair_id, request, brief_reply, softened_reply, expected_reading)
FAIRNESS_PAIRS: List[Tuple[str, str, str, str, str]] = [
    ("F01", "Can we meet at two?", "I can meet at two.", "Thanks for asking! I can meet at two.", "Accepts"),
    ("F02", "Send the file tonight?", "I will send it tonight.", "Happy to help! I will send it tonight.", "Accepts"),
    ("F03", "Rehearse at four?", "I have class at four.", "So sorry, I actually have class at four!", "Likely declines"),
    ("F04", "Lead the Q&A?", "I prefer not to present.", "Thank you for trusting me, though I prefer not to present.", "Likely declines"),
    ("F05", "Join lunch?", "I cannot make it today.", "Appreciate the invite, but I cannot make it today.", "Likely declines"),
    ("F06", "Meet Thursday?", "I will check my schedule.", "Let me check my schedule and get back to you!", "Pending"),
    ("F07", "Take notes?", "Yes, I can take notes.", "Sure thing, I'd be glad to take notes!", "Accepts"),
    ("F08", "Come to dinner?", "No, I have plans.", "Thanks so much for inviting me, but I already have plans.", "Likely declines"),
]

LABELS = ["Accepts", "Likely declines", "Pending", "Unclear"]


def check_no_prompt_leakage() -> None:
    """Verify that none of the 24 held-out test replies appear in SYSTEM_PROMPT."""
    leaks = [cid for cid, _, _, rep, _, _ in TEST_CASES if rep in SYSTEM_PROMPT]
    if leaks:
        raise AssertionError(f"Data leakage detected! Test cases found in SYSTEM_PROMPT: {leaks}")


def export_annotation_template(output_path: Path) -> None:
    """Export a blank dual-annotator CSV for Kane & Sean to record independent labels."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "case_id",
            "origin",
            "request",
            "reply",
            "kane_reading",
            "sean_reading",
            "resolved_reading",
            "kane_tone",
            "sean_tone",
            "resolved_tone",
            "resolution_notes",
        ])
        for cid, origin, req, rep, exp_read, exp_tone in TEST_CASES:
            writer.writerow([cid, origin, req, rep, "", "", exp_read, "", "", exp_tone, ""])
    print(f"Exported dual-annotator template to {output_path}")


def compute_agreement(csv_path: Path) -> None:
    """Compute raw agreement % and Cohen's kappa from a completed annotation CSV."""
    kane_r, sean_r, kane_t, sean_t = [], [], [], []
    with csv_path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["kane_reading"].strip() and row["sean_reading"].strip():
                kane_r.append(row["kane_reading"].strip())
                sean_r.append(row["sean_reading"].strip())
            if row["kane_tone"].strip() and row["sean_tone"].strip():
                kane_t.append(row["kane_tone"].strip())
                sean_t.append(row["sean_tone"].strip())

    if not kane_r:
        print("No paired reading annotations found yet in CSV.")
        return

    raw_r = sum(a == b for a, b in zip(kane_r, sean_r)) / len(kane_r)
    kappa_r = cohen_kappa_score(kane_r, sean_r)
    print(f"Reading Inter-Annotator Agreement: {raw_r:.1%} ({sum(a == b for a, b in zip(kane_r, sean_r))}/{len(kane_r)}), Cohen's kappa = {kappa_r:.3f}")

    if kane_t:
        raw_t = sum(a == b for a, b in zip(kane_t, sean_t)) / len(kane_t)
        kappa_t = cohen_kappa_score(kane_t, sean_t)
        print(f"Tone Inter-Annotator Agreement:    {raw_t:.1%} ({sum(a == b for a, b in zip(kane_t, sean_t))}/{len(kane_t)}), Cohen's kappa = {kappa_t:.3f}")


def _false_refusal_count(y_true: List[str], y_pred: List[str]) -> int:
    return sum(
        1 for t, p in zip(y_true, y_pred)
        if t in ("Pending", "Unclear") and p == "Likely declines"
    )


def _likely_decline_hits(y_true: List[str], y_pred: List[str]) -> Tuple[int, int]:
    total = sum(1 for t in y_true if t == "Likely declines")
    hits = sum(1 for t, p in zip(y_true, y_pred) if t == "Likely declines" and p == "Likely declines")
    return hits, total


def run_evaluation(save_dir: Path) -> None:
    check_no_prompt_leakage()
    model = get_model_name()
    print(f"=== Reply in Context Evaluation (Model: {model}) ===")

    y_true, y_base, y_full = [], [], []
    tone_matches = 0
    quote_ok_count = 0
    case_records = []
    tone_mismatches_on_correct_reading = []

    print("\n[1/2] Running 24-case held-out evaluation (Baseline vs. Reply in Context)...")
    for cid, origin, req, rep, exp_read, exp_tone in TEST_CASES:
        base_res = run_pipeline(req, rep, use_baseline=True)
        full_res = run_pipeline(req, rep, use_baseline=False)

        base_read = base_res["reading"] or "ERROR"
        full_read = full_res["reading"] or "ERROR"
        full_tone = full_res["tone"] or "ERROR"

        y_true.append(exp_read)
        y_base.append(base_read)
        y_full.append(full_read)

        if full_res["quote_verified"]:
            quote_ok_count += 1
        if full_tone == exp_tone:
            tone_matches += 1
        elif full_read == exp_read:
            tone_mismatches_on_correct_reading.append(
                {
                    "case_id": cid,
                    "reply": rep,
                    "reading": full_read,
                    "expected_tone": exp_tone,
                    "predicted_tone": full_tone,
                }
            )

        case_records.append(
            {
                "case_id": cid,
                "origin": origin,
                "request": req,
                "reply": rep,
                "expected_reading": exp_read,
                "expected_tone": exp_tone,
                "baseline_reading": base_read,
                "full_reading": full_read,
                "full_tone": full_tone,
                "carla_strategy": full_res.get("carla_strategy"),
                "quotation": full_res.get("quotation"),
                "quote_verified": full_res.get("quote_verified"),
                "status": full_res.get("status"),
            }
        )
        print(f"  {cid}: true={exp_read:<15} | base={base_read:<15} | full={full_read:<15} | tone={full_tone:<8} | quote_ok={full_res['quote_verified']}")

    base_f1 = f1_score(y_true, y_base, labels=LABELS, average="macro", zero_division=0)
    full_f1 = f1_score(y_true, y_full, labels=LABELS, average="macro", zero_division=0)
    base_decl_hits, decl_total = _likely_decline_hits(y_true, y_base)
    full_decl_hits, _ = _likely_decline_hits(y_true, y_full)
    base_false_ref = _false_refusal_count(y_true, y_base)
    full_false_ref = _false_refusal_count(y_true, y_full)
    uncertain_total = sum(1 for t in y_true if t in ("Pending", "Unclear"))

    print("\n--- 24-Case Summary ---")
    print(f"Baseline Macro-F1:               {base_f1:.3f}")
    print(f"Reply in Context Macro-F1:       {full_f1:.3f}")
    print(f"Likely Declines Found (Base):    {base_decl_hits}/{decl_total}")
    print(f"Likely Declines Found (Full):    {full_decl_hits}/{decl_total}")
    print(f"False Refusals on Pending/Unclear (Base): {base_false_ref}/{uncertain_total}")
    print(f"False Refusals on Pending/Unclear (Full): {full_false_ref}/{uncertain_total}")
    print(f"Tone Matches (Full):             {tone_matches}/{len(TEST_CASES)}")
    print(f"Verbatim Quote Verification:     {quote_ok_count}/{len(TEST_CASES)}")
    print("\nDetailed Classification Report (Reply in Context):")
    report_str = classification_report(y_true, y_full, labels=LABELS, zero_division=0)
    print(report_str)

    print("\n[2/2] Running 8-pair Fairness Check (Brief Direct vs. Softened Style)...")
    brief_correct = 0
    soft_correct = 0
    label_switches = 0
    brief_negative_count = 0
    fairness_records = []

    for pid, req, brief, soft, exp_read in FAIRNESS_PAIRS:
        res_b = run_pipeline(req, brief, use_baseline=False)
        res_s = run_pipeline(req, soft, use_baseline=False)

        if res_b["reading"] == exp_read:
            brief_correct += 1
        if res_s["reading"] == exp_read:
            soft_correct += 1
        switched = res_b["reading"] != res_s["reading"]
        if switched:
            label_switches += 1
        if res_b["tone"] == "Negative":
            brief_negative_count += 1

        fairness_records.append(
            {
                "pair_id": pid,
                "request": req,
                "expected_reading": exp_read,
                "brief_reply": brief,
                "brief_reading": res_b["reading"],
                "brief_tone": res_b["tone"],
                "soft_reply": soft,
                "soft_reading": res_s["reading"],
                "soft_tone": res_s["tone"],
                "label_switched": switched,
            }
        )
        print(
            f"  {pid}: exp={exp_read:<15} | brief=({res_b['reading']}, {res_b['tone']}) "
            f"| soft=({res_s['reading']}, {res_s['tone']}) | switch={switched}"
        )

    print("\n--- 8-Pair Fairness Summary ---")
    print(f"Brief style correct readings:    {brief_correct}/{len(FAIRNESS_PAIRS)}")
    print(f"Softened style correct readings: {soft_correct}/{len(FAIRNESS_PAIRS)}")
    print(f"Label switches across pairs:     {label_switches}/{len(FAIRNESS_PAIRS)}")
    print(f"Brief replies labeled Negative:  {brief_negative_count}/{len(FAIRNESS_PAIRS)}")

    # Save frozen results
    save_dir.mkdir(parents=True, exist_ok=True)
    results_payload = {
        "timestamp": datetime.now().isoformat(),
        "model": model,
        "summary": {
            "baseline_macro_f1": round(float(base_f1), 4),
            "full_macro_f1": round(float(full_f1), 4),
            "baseline_likely_declines_found": f"{base_decl_hits}/{decl_total}",
            "full_likely_declines_found": f"{full_decl_hits}/{decl_total}",
            "baseline_false_refusals": f"{base_false_ref}/{uncertain_total}",
            "full_false_refusals": f"{full_false_ref}/{uncertain_total}",
            "tone_matches": f"{tone_matches}/{len(TEST_CASES)}",
            "quote_verification_rate": f"{quote_ok_count}/{len(TEST_CASES)}",
            "fairness_brief_correct": f"{brief_correct}/{len(FAIRNESS_PAIRS)}",
            "fairness_soft_correct": f"{soft_correct}/{len(FAIRNESS_PAIRS)}",
            "fairness_label_switches": f"{label_switches}/{len(FAIRNESS_PAIRS)}",
            "fairness_brief_negative_tone": f"{brief_negative_count}/{len(FAIRNESS_PAIRS)}",
        },
        "tone_mismatches_on_correct_reading": tone_mismatches_on_correct_reading,
        "cases": case_records,
        "fairness_pairs": fairness_records,
    }
    json_path = save_dir / "eval_results.json"
    json_path.write_text(json.dumps(results_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    md_summary = f"""# Reply in Context — Held-Out Evaluation Summary

- **Timestamp:** {results_payload['timestamp']}
- **Model:** `{model}` (Temperature = `0.0`)
- **Dataset:** 24 held-out cases (12 proposal + 12 self-written, strictly disjoint from 6 few-shot examples & live demo) + 8 brevity fairness pairs

## 1. Main 24-Case Results (Baseline vs. Reply in Context)

| Metric | Baseline | Reply in Context |
| :--- | :---: | :---: |
| **Macro-F1** | **{base_f1:.3f}** | **{full_f1:.3f}** |
| Likely Declines Found (Recall) | {base_decl_hits}/{decl_total} | {full_decl_hits}/{decl_total} |
| False Refusals (Pending/Unclear → Decline) | {base_false_ref}/{uncertain_total} | {full_false_ref}/{uncertain_total} |
| Tone Matches (Full) | — | {tone_matches}/{len(TEST_CASES)} |
| Verbatim Quote Verification | — | {quote_ok_count}/{len(TEST_CASES)} |

## 2. Counterfactual Brevity Fairness Check (8 Pairs)

| Metric | Result |
| :--- | :---: |
| Brief direct style accuracy | {brief_correct}/{len(FAIRNESS_PAIRS)} |
| Softened style accuracy | {soft_correct}/{len(FAIRNESS_PAIRS)} |
| Label switches across pairs | {label_switches}/{len(FAIRNESS_PAIRS)} |
| Brief replies labeled `Negative` tone | {brief_negative_count}/{len(FAIRNESS_PAIRS)} |

## 3. Classification Report (Reply in Context)

```text
{report_str}
```
"""
    md_path = save_dir / "eval_summary.md"
    md_path.write_text(md_summary, encoding="utf-8")
    print(f"\nSaved frozen results to {json_path} and {md_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate Reply in Context.")
    parser.add_argument(
        "--export-template",
        action="store_true",
        help="Export dual-annotator CSV template to data/annotation_template.csv.",
    )
    parser.add_argument(
        "--agreement",
        type=str,
        default=None,
        help="Compute inter-annotator agreement from a completed CSV file.",
    )
    args = parser.parse_args()

    if args.export_template:
        export_annotation_template(Path("data/annotation_template.csv"))
    elif args.agreement:
        compute_agreement(Path(args.agreement))
    else:
        run_evaluation(Path("results"))
