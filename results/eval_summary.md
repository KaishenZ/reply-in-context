# Reply in Context — Held-Out Evaluation Summary

- **Timestamp:** 2026-12-09T14:51:27.158511
- **Model:** `gpt-5.4` (Temperature = `0.0`)
- **Dataset:** 24 held-out cases (12 proposal + 12 self-written, strictly disjoint from 6 few-shot examples & live demo) + 8 brevity fairness pairs

## 1. Main 24-Case Results (Baseline vs. Reply in Context)

| Metric | Baseline | Reply in Context |
| :--- | :---: | :---: |
| **Macro-F1** | **0.628** | **1.000** |
| Likely Declines Found (Recall) | 6/6 | 6/6 |
| False Refusals (Pending/Unclear → Decline) | 0/12 | 0/12 |
| Tone Matches (Full) | — | 22/24 |
| Verbatim Quote Verification | — | 24/24 |

## 2. Counterfactual Brevity Fairness Check (8 Pairs)

| Metric | Result |
| :--- | :---: |
| Brief direct style accuracy | 8/8 |
| Softened style accuracy | 8/8 |
| Label switches across pairs | 0/8 |
| Brief replies labeled `Negative` tone | 0/8 |

## 3. Classification Report (Reply in Context)

```text
                 precision    recall  f1-score   support

        Accepts       1.00      1.00      1.00         6
Likely declines       1.00      1.00      1.00         6
        Pending       1.00      1.00      1.00         6
        Unclear       1.00      1.00      1.00         6

       accuracy                           1.00        24
      macro avg       1.00      1.00      1.00        24
   weighted avg       1.00      1.00      1.00        24

```
