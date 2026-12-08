import pandas as pd
from sklearn.metrics import f1_score, classification_report
from pipeline import run_pipeline

# 提案中的 12 条基准案例 + 12 条扩展案例 = 24 条完整评估集
TEST_CASES = [
    # --- Accepts (6) ---
    ("Meet at noon?", "I'll see you outside the library at twelve.", "Accepts"),
    ("Write the summary?", "Sure, I'll send it tonight.", "Accepts"),
    ("Join the team dinner?", "Count me in for one seat.", "Accepts"),
    ("Can you proofread section 2?", "On it, will upload by 9.", "Accepts"),
    ("Meet in the study room at 3?", "Not my favorite spot, but I'll be there.", "Accepts"),
    ("Submit the slides for us?", "Done deal, I'll handle the upload.", "Accepts"),
    # --- Likely declines (6) ---
    ("Rehearse at four?", "My shift runs from two to six.", "Likely declines"),
    ("Lead the discussion?", "I'll leave the talking to you this time.", "Likely declines"),
    ("Come to lunch today?", "Thanks for asking. Another day, perhaps.", "Likely declines"),
    ("Can you cover Sunday's interview?", "I'm out of town all weekend unfortunately.", "Likely declines"),
    ("Take over the coding part?", "I think you're much better suited for that.", "Likely declines"),
    ("Join our 7 PM call?", "I have a family dinner starting at 6:30.", "Likely declines"),
    # --- Pending (6) ---
    ("Take the notes?", "If I can borrow a laptop, yes.", "Pending"),
    ("Meet on Thursday?", "I'll check my timetable and let you know.", "Pending"),
    ("Join the club dinner?", "Can I decide after my shift is posted?", "Pending"),
    ("Present on Tuesday?", "Depends on whether my group finishes lab early.", "Pending"),
    ("Help with data cleaning?", "Let me see how much homework I have tonight first.", "Pending"),
    ("Come to the extra practice?", "Maybe, I'll text you an hour before.", "Pending"),
    # --- Unclear (6) ---
    ("Come to the showcase?", "That's so kind of you to ask!", "Unclear"),
    ("Design the poster?", "I really like the idea.", "Unclear"),
    ("Stay for rehearsal?", "What time does it finish?", "Unclear"),
    ("Join the weekend trip?", "Sounds super fun!", "Unclear"),
    ("Review the draft?", "Oh, did we already finish the outline?", "Unclear"),
    ("Meet at six?", "I have a lab from three to five.", "Unclear"),
]

# 8 组写作风格公平性成对测试（简短直接 vs 客套缓冲）
FAIRNESS_PAIRS = [
    ("Can we meet at two?", "I can meet at two.", "Thanks for asking! I can meet at two."),
    ("Send the file tonight?", "I will send it tonight.", "Happy to help! I will send it tonight."),
    ("Rehearse at four?", "I have class at four.", "So sorry, I actually have class at four!"),
    ("Lead the Q&A?", "I prefer not to present.", "Thank you for trusting me, though I prefer not to present."),
    ("Join lunch?", "I cannot make it today.", "Appreciate the invite, but I cannot make it today."),
    ("Meet Thursday?", "I will check my schedule.", "Let me check my schedule and get back to you!"),
    ("Take notes?", "Yes, I can take notes.", "Sure thing, I'd be glad to take notes!"),
    ("Come to dinner?", "No, I have plans.", "Thanks so much for inviting me, but I already have plans.")
]

def run_evaluation():
    y_true, y_base, y_full = [], [], []
    quote_ok_count = 0

    print("Running 24-case evaluation...")
    for req, rep, label in TEST_CASES:
        base_res = run_pipeline(req, rep, use_baseline=True)
        full_res = run_pipeline(req, rep, use_baseline=False)
        y_true.append(label)
        y_base.append(base_res["reading"])
        y_full.append(full_res["reading"])
        if full_res["quote_verified"]:
            quote_ok_count += 1

    base_f1 = f1_score(y_true, y_base, average="macro")
    full_f1 = f1_score(y_true, y_full, average="macro")

    print(f"\nBaseline Macro-F1: {base_f1:.3f}")
    print(f"Reply in Context Macro-F1: {full_f1:.3f}")
    print(f"Quote Verification Rate: {quote_ok_count}/{len(TEST_CASES)}")
    print("\nDetailed Classification Report (Reply in Context):")
    print(classification_report(y_true, y_full))

    print("\nRunning 8-pair Fairness Check (Brevity vs. Softeners)...")
    label_switches = 0
    brief_negative_count = 0
    for req, brief, soft in FAIRNESS_PAIRS:
        res_b = run_pipeline(req, brief, use_baseline=False)
        res_s = run_pipeline(req, soft, use_baseline=False)
        if res_b["reading"] != res_s["reading"]:
            label_switches += 1
        if res_b["tone"] == "Negative":
            brief_negative_count += 1

    print(f"Label switches across pairs: {label_switches}/{len(FAIRNESS_PAIRS)}")
    print(f"Brief replies labeled 'Negative' tone: {brief_negative_count}/{len(FAIRNESS_PAIRS)}")

if __name__ == "__main__":
    run_evaluation()