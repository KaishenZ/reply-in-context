# WOC 224 Presentation Script — Reply in Context
**Target Length:** ~8 minutes (7–10 minute window) + Q&A  
**Speakers:** Kane (~4 min) & Sean (~4 min)  
**Style:** Simple, spoken English — short sentences, natural pacing, clear cues for Live Demo clicks.

---

## Slide 1 — Title (0:00–0:20 · Kane)

> Hi everyone. I'm Kane, and this is Sean.  
> Today we are presenting **Reply in Context**, a small AI tool for reading polite refusals in student group chats.

---

## Slide 2 — Problem & Target Users (0:20–1:25 · Kane)

> Let's start with a real-life situation.  
> Imagine you ask a classmate, *"Can you rehearse with us at four?"*  
> And they reply, *"Thanks for including me! I have a lab from three to five."*
>
> Two students can read this very differently.  
> One student sees *"Thanks for including me!"* and puts them on the rehearsal list.  
> Another student checks the time, sees the lab overlaps with four o'clock, and takes them off the list.  
> Now change just one word: *"Can you rehearse at six?"*  
> The exact same reply no longer conflicts, so attendance is still open.
>
> Our target users are students in intercultural project teams who use English as a shared language.  
> Everyone understands the words, but people have different habits for saying "no" directly or indirectly.  
> We focus on three common situations: scheduling a meeting, assigning a task, and inviting classmates to an optional event.

---

## Slide 3 — Architecture & Intervention Ladder (1:25–2:30 · Kane)

> Here is how our system works.  
> A student enters two things: the teammate's reply, and—optionally—the original request.  
> Keeping the original request optional lets us show how missing context changes the reading.
>
> On the intervention ladder, we chose **Rung 1: structured prompting with six worked examples**, using `gpt-5.4` at temperature zero.  
> Why did we stay at prompting instead of adding RAG or training a model?  
> Because the evidence is already inside the short chat message. Searching a document database would not tell us what time the rehearsal is. Prompting also lets us adjust a clear decision rule and test its effect right away.
>
> Our rules come from the **University of Minnesota's CARLA guide** on refusal strategies, and every answer cites the strategy it matched.  
> Finally, Python runs two guardrails after the model replies: it checks that the labels are valid, and it runs a **verbatim quote check**—which I'll show you right now.

---

## Slide 4 — Live Demo 1: Rehearsal Context Shift + Quote Check (2:30–4:15 · Kane)

*[Switch to Gradio app]*

> Let's run the rehearsal example live.  
> First, I click the **4 PM** preset: *"Can you rehearse with us at four?"* with *"Thanks for including me! I have a lab from three to five."*  
> *[Click **Analyze Reply**]*
>
> Look at the result. The action reading is **Likely declines**, while the tone is **Positive**.  
> It separates what the person decided from how polite they sounded.  
> It cites the CARLA strategy **Explanation / Excuse**, and suggests a polite acknowledgment instead of pushing them.
>
> Now look at this box: **Verified Evidence Quote**.  
> Before showing any answer, Python checks whether the quoted phrase—*"I have a lab from three to five."*—appears word-for-word in the original reply.  
> This is the safeguard that separates **interpretation** from **invention**. If the model ever invents a quote that isn't there, our code blocks the output and asks the user to retry.
>
> Now, I will change only one word—from **four** to **six**—and run it again.  
> *[Change "four" to "six", click **Analyze Reply**]*
>
> Watch the label change: it switches from **Likely declines** to **Unclear**, with a reminder: *"do not assume rejection."*  
> And the suggested follow-up becomes a low-pressure question: *"Would you still be able to rehearse with us at six?"*  
> Now I'll hand it over to Sean for a harder case and our evaluation.

---

## Slide 5 — Live Demo 2: Difficult Case (Decline + Offer) (4:15–5:25 · Sean)

*[Stay in Gradio app]*

> Thanks, Kane. Now let's test a harder message that contains both a decline and an offer.  
> The request is: *"Can you present the results on Friday?"*  
> The reply is: *"Friday's presentation is yours, but I'd be happy to make the charts."*  
> *[Click **Analyze Reply**]*
>
> This is tricky because the tone is warm and helpful, so a quick reader might miss that they turned down the speaking role.  
> Reply in Context catches both parts:  
> - Action reading: **Likely declines** the speaking role.  
> - Tone: **Positive**.  
> - CARLA strategy: **Alternative / Counter-offer**.  
> - And look at the suggested follow-up: *"Thanks for offering to make the charts—I'll plan to present on Friday."*  
> It accepts their help without forcing them to say "no" a second time.

---

## Slide 6 — Evaluation: 24 Held-Out Cases (5:25–6:25 · Sean)

*[Switch back to slides — Slide 6]*

> To test the system fairly, we built 24 fictional exchanges—six for each label.  
> All 24 cases are completely separate from our six prompt examples and our live demo.  
> We compared a simple **baseline**—same model, same temperature, just the four label names—against our full **Reply in Context** pipeline.
>
> On **Macro-F1**, the baseline scored **0.628**, while Reply in Context scored **1.000**.  
> Why was the baseline so much lower?  
> It mislabeled all six **Unclear** replies—like *"That's so kind of you to ask!"*—as **Pending**, and it called a conditional reply an **Accepts**.  
> Our system found **6 out of 6** likely declines, made **0 false refusals** on uncertain replies, and passed **24 out of 24** verbatim quote checks.
>
> On tone, we matched **22 out of 24** expected labels. The two differences—like *"I'm out of town all weekend unfortunately"*—got the action right, but the model read the wording as Neutral instead of Negative. That's a useful reminder that tone is more subjective than action.

---

## Slide 7 — Fairness Check: 8 Brevity Pairs (6:25–7:15 · Sean)

> We also tested one specific fairness risk: does the tool punish students who write brief, direct English by calling them "Negative"?  
> We wrote **eight pairs** with the exact same meaning—one brief, like *"I can meet at two,"* and one softened, like *"Thanks for asking! I can meet at two."*
>
> Here are the results:  
> - **8 out of 8** correct action readings for brief replies, and **8 out of 8** for softened replies.  
> - **0 out of 8** label switches between pairs.  
> - Most importantly, **0 out of 8** brief replies were labeled **Negative**—every brief message was fairly labeled **Neutral**.

---

## Slide 8 — Ethics, Safeguards & Limitations (7:15–8:10 · Kane & Sean)

> **[Kane]** Before we wrap up, two ethical rules guide this tool.  
> First, **the writer owns their meaning**. We never tell a user to assume rejection when evidence is weak; we suggest a polite check-in.  
> Second, **privacy and scope**. We remind users to remove real names, we store no chat history, and if someone submits a harassment complaint or asks the tool to judge a classmate's character, our scope guardrail blocks it and refers them to the instructor or DKU Campus Support. We also verified quote-failure, API-retry, and out-of-scope paths with 10 automated tests.
>
> **[Sean]** Finally, our known limitations.  
> The tool looks at one exchange at a time, so it cannot read long multi-turn threads or heavy sarcasm, and tone labels still have grey areas.  
> For next week's final documentation, Kane and I will finish our independent blind labeling and report our exact inter-annotator agreement rate.  
> Thank you—we're happy to take your questions!

---

## Quick Timing & Backup Checklist
- **Before class:** Run `.venv/bin/python app.py --share` and test the 3 presets once.
- **If campus Wi-Fi hiccups:** Mention our API retry guardrail (it retries automatically and shows a clean retry button) and use the pre-run screenshots/results in `results/eval_summary.md`.
- **Total spoken length:** ~930 words ≈ **6.5 min speaking + 1.5 min live clicks = ~8.0 minutes**.
