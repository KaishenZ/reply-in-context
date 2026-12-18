# 💬 Reply in Context

**Did a teammate say yes, turn down the request, or leave it open?** Reply in Context reads an English invitation or task request alongside the reply. It separates the decision from the tone, quotes the relevant words and suggests a low-pressure response.

[▶ Watch the 1:43 demo](https://github.com/SeanWan514/reply-in-context/raw/refs/heads/main/docs/WOC224_ReplyInContext_Demo.mp4) · [📄 Read the report](https://github.com/SeanWan514/reply-in-context/blob/main/docs/WOC224_ReplyInContext_Report.pdf) · [⬇ Download the prototype](https://github.com/SeanWan514/reply-in-context/raw/refs/heads/main/docs/WOC224_ReplyInContext_Prototype.zip) · [Demo transcript](results/demo/transcript.md)

> “Thanks for including me! I have a lab from three to five.”

| The organizer asks | Action | Tone | Why the time matters |
| --- | --- | --- | --- |
| Can you rehearse with us at **four**? | Likely declines | Positive | The lab overlaps rehearsal. |
| Can you rehearse with us at **six**? | Unclear | Positive | The lab ends first. The writer still hasn’t committed. |

[![Recorded Gradio session showing the four o’clock invitation, the exact lab quotation, a positive tone and a likely refusal](docs/rehearsal.png)](https://github.com/SeanWan514/reply-in-context/raw/refs/heads/main/docs/WOC224_ReplyInContext_Demo.mp4)

*Sean Wan and Kaishen Zhang · WOC 224 · Duke Kunshan University · Fall 2026*

## 🔎 Explore the project in two minutes

1. **Watch the recording.** At 0:04, change the rehearsal time. At 0:28, watch a speaker offer to make charts. At 0:41, try a conditional invitation. At 0:54, a student complains about a queue and still agrees to pick up name tags. At 1:12, see three safeguards in action. The video has captions and no audio.
2. **Open the offline casebook.** Extract the [prototype ZIP](https://github.com/SeanWan514/reply-in-context/raw/refs/heads/main/docs/WOC224_ReplyInContext_Prototype.zip) and double-click `Casebook.html`. No installation, account or network connection is needed. The casebook lets you inspect saved results. The live application below accepts new messages.
3. **Select “Inspect C21.”** Switch between the December 9 and December 18 reference sets. For an example of a wrong inference that prompted a product change, select **8 challenge cases** and open **N07**.

[Two-page evidence appendix](appendix/WOC224_ReplyInContext_Evidence.pdf) · [Case-by-case results](results/comparison.csv) · [Original ratings](data/ratings.csv) · [Test log](results/tests.txt)

## 🧪 What changed with the guide?

We compared two prompts on the same 24 fictional exchanges using Qwen3.6 Plus through OpenRouter. The short prompt predicted an action. The guide added decision rules, six examples and structured fields for tone, literal evidence, context and an explanation. The comparison measures the whole change.

| December 18 first run | Short prompt | Full guide |
| --- | ---: | ---: |
| Action macro-F1 | 0.764 | **0.958** |
| Correct actions | 20/24 | **23/24** |
| Unclear replies recognized | 1/5 | **5/5** |
| Pending replies recognized | **7/7** | 6/7 |
| Likely declines detected | 6/6 | 6/6 |
| Pending or unclear replies called refusals | 1/12 | **0/12** |
| Separate challenge cases | 7/8 | 7/8 |

**The clearest gain was knowing when a decision was still open.** For “Join the weekend trip?” the short prompt treated “Sounds super fun!” as a yes. The guide recognized enthusiasm and left attendance open. Both prompts missed the same challenge case, a roommate’s registration.

The guide matched 22 of 24 tone judgments. All 24 quotations occurred in the original replies. A literal quotation can still support a mistaken conclusion.

<details>
<summary><strong>Why did the presentation show 1.000?</strong></summary>

The December 9 pilot used GPT-5.4. The December 18 comparison used Qwen3.6 Plus. We joined the two logs by ID and checked the exact text of each request and reply. All 24 guided **actions** agreed across runs.

| Saved guided actions | Pilot labels | Final labels |
| --- | ---: | ---: |
| December 9 | 24/24 (1.000) | 23/24 (0.958) |
| December 18 | 24/24 (1.000) | 23/24 (0.958) |

Only the action reference for C21 changed. Both students read “What time does it finish?” as a request for information needed to decide and chose **Pending**. The guide required an explicit condition or promise to confirm and chose **Unclear**. We retained the human judgment. The short prompts and tone predictions differed between runs.

[Matched predictions and scores](results/reference_sensitivity.json) · [Four timing probes](results/timing.json) · [December 9 pilot](archive/dec09.json)

</details>

<details>
<summary><strong>How did the two students rate the replies?</strong></summary>

The 24 primary cases comprise twelve proposal exchanges and twelve additional team cases. Sean and Kaishen each completed a separate sheet without model predictions. The pilot had already taken place. The exchanges were familiar to the team.

| Before resolving differences | Agreement | Cohen’s kappa |
| --- | ---: | ---: |
| Action | 23/24 (95.8%) | 0.944 |
| Tone | 19/24 (79.2%) | 0.620 |

We kept matching judgments and used AI-assisted rules for the six disputed labels across five exchanges. The [decision record](data/reference.csv) keeps both original ratings. We [froze the reference set](data/freeze.json) before the December 18 runs. The challenge and style checks have constructed expectations.

</details>

<details>
<summary><strong>What did the fairness check establish?</strong></summary>

For each of [eight matched pairs](data/fairness.csv), we prefixed the same reply with a courtesy phrase. Both styles matched 8/8 expected actions. No action changed. Seven tones changed from Neutral to Positive, and none of the brief replies was labeled Negative.

Courtesy and length changed together. The test covers one writing-style contrast in fictional English exchanges. It cannot establish fairness across cultures. The primary set also has only one negative tone reference and no mixed reference.

</details>

## 🚀 Run locally

We tested Python 3.12 on macOS. Start in the extracted prototype folder or the root of a checkout. To get a small checkout of the latest version, use `git clone --depth 1 https://github.com/SeanWan514/reply-in-context.git`, then `cd reply-in-context`.

**macOS or Linux**

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python verify.py
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe verify.py
```

Installation needs package access. Verification then runs **offline**. It checks input hashes, human agreement, 80 saved readings, both reference sets, the casebook, release checks, timing probes and 63 automated tests.

**For a new message**, run `.venv/bin/python launch.py` or `.\.venv\Scripts\python.exe launch.py`. Enter your own OpenRouter key at the hidden prompt. An account with credit and access to `qwen/qwen3.6-plus` is required. A preconfigured `OPENROUTER_API_KEY` also works. Never commit a key.

The app opens a local Gradio page. If a tab does not open, use the loopback address printed in the terminal. Select **Rehearsal**, click **Read the reply**, then change *four* to *six* and run again. Stop with Ctrl+C. A missing key or denied model access produces a visible setup message.

## 🛠 How a reading is built

| Step | Implementation |
| --- | --- |
| 1. Enter an exchange | [Gradio](app.py) accepts an optional request and a required reply. Editing clears the previous output. Presets contain text only. |
| 2. Check scope | [Python](pipeline.py) screens for missing context, common identifiers, inappropriate requests and high-risk language. |
| 3. Interpret | The [guide](guide.txt) and [six examples](data/examples.json) go through the OpenRouter Responses API. The four actions are Accepts, Likely declines, Pending and Unclear. Tone is assessed separately. |
| 4. Validate | Python checks the structured fields and literal quotations. One retry covers a recoverable failure. A repeated failure withholds the reading. |
| 5. Respond | [Display rules](display.py) replace model-written drafts with local suggestions. A [separate check](grounding.py) blocks detected unsupported times and quantities. The user decides whether to reply. |

The application uses a static decision guide. A document search could not recover a missing private invitation. The University of Minnesota’s [CARLA refusal guide](https://archive.carla.umn.edu/speechacts/refusals/functions.html) informed how we handle reasons, alternatives and appreciation. The action labels and timing rules are project decisions.

**Privacy and limits.** Use fictional or anonymized text. Ordinary messages go to OpenRouter and its model provider. The app keeps no chat history. A filter can miss sensitive text. The system cannot determine intention, recognize every expression of time or catch every incorrect inference. Check with the writer before changing plans. For harassment, safety or character judgments, contact an instructor or the [DKU Office of Case Management](https://campus-life.dukekunshan.edu.cn/office-of-case-management/about/).

<details>
<summary><strong>Developer notes and reproducibility</strong></summary>

Use the virtual environment’s Python interpreter for each command.

| Command | Purpose |
| --- | --- |
| `python evaluate.py --inputs` | Validate frozen inputs, original ratings and exact-overlap checks. |
| `python evaluate.py` | Recompute [first-run scores](results/first/scores.json), including confusion matrices, from the [saved predictions](results/first/predictions.jsonl). |
| `python sensitivity.py` | Reproduce the two-by-two guided action comparison. |
| `python casebook.py` | Compare the offline casebook and CSV with a fresh rendering. Add `--write` to rebuild these derived files. |
| `python release_check.py` | Replay eight targeted checks. Raw actions matched 7/8, displayed actions 8/8. R07 changed. |
| `python timing_probe.py` | Check the four exploratory calls motivated by C21. |
| `python -m unittest discover -s tests -v` | Run the offline suite with simulated failures. |

The frozen first comparison used a fixed shuffle, temperature 0, reasoning effort `none` and a 640-token cap. All 80 calls returned usable results on the first attempt. Automated failure checks use simulated responses. Later display rules leave the original model scores intact. The distribution omits provider request identifiers and billing fields. The file digest covers the distributed log.

**Optional paid experiments.** Set `OPENROUTER_API_KEY` privately. Use fresh destinations and keep the resulting logs private. These commands start 80, eight and four readings respectively. Each reading allows at most one retry. Model routing and fresh responses can change.

```sh
python evaluate.py --new runs/comparison-01
python release_check.py --new runs/release-01
python timing_probe.py --new runs/timing-01.json
```

</details>

## Sources and acknowledgements

The [December 9 project](https://github.com/SeanWan514/reply-in-context/tree/e18c6b763f95af4d94acf5d7c646d124c850e66d) and [presentation](https://github.com/SeanWan514/reply-in-context/tree/main/presentation) document the pilot. Regional access to the proposed GPT-5.4 Mini was denied. We selected [Qwen3.6 Plus](https://openrouter.ai/qwen/qwen3.6-plus) via the [Responses API](https://openrouter.ai/docs/api/reference/responses/overview) before the final comparison. DeepSeek V3.2 was tried during development.

Sean Wan and Kaishen Zhang supplied the ratings. OpenAI Codex assisted with design options, code, additional fictional tests, rule-based tie resolution, analysis checks, documentation and recording automation. Playwright operated the live demonstration. FFmpeg added captions. We used scikit-learn to cross-check the scores, ReportLab for the report and LaTeX for the appendix.
