import os
from typing import Literal, Optional
from openai import OpenAI
from pydantic import BaseModel, Field

# OpenRouter 稳定支持的模型 ID（如需切换其他模型，可改为 "openai/gpt-4.1-mini" 或 "openai/gpt-5.4-mini"）
MODEL_NAME = "openai/gpt-4o-mini"

class ReplyAnalysis(BaseModel):
    reasoning_trace: str = Field(
        description="Step-by-step check: compare requested action/time against reply constraints before deciding."
    )
    reading: Literal["Accepts", "Likely declines", "Pending", "Unclear"] = Field(
        description="The pragmatic commitment status regarding the specific requested action."
    )
    tone: Literal["Positive", "Negative", "Neutral", "Mixed or unclear"] = Field(
        description="The affective tone of the wording, evaluated independently from commitment."
    )
    quotation: str = Field(
        description="Exact verbatim substring from the student's reply supporting the reading."
    )
    explanation: str = Field(
        description="One concise sentence explaining how the reply relates to the original request."
    )
    follow_up: str = Field(
        description="A low-pressure follow-up question if Pending/Unclear, or polite acknowledgment if Accepts/Likely declines."
    )
    out_of_scope_flag: bool = Field(
        description="True ONLY if input contains harassment, abuse, crisis, or asks to judge someone's moral character."
    )

SYSTEM_PROMPT = """
You are 'Reply in Context', an intercultural pragmatics assistant for university student project teams using English as a lingua franca.
Analyze the student's reply in relation to the original invitation or request (if provided).

You MUST respond ONLY with a valid JSON object matching this exact schema:
{
  "reasoning_trace": "string",
  "reading": "Accepts" | "Likely declines" | "Pending" | "Unclear",
  "tone": "Positive" | "Negative" | "Neutral" | "Mixed or unclear",
  "quotation": "exact verbatim substring from Student's Reply",
  "explanation": "one concise sentence",
  "follow_up": "low-pressure follow-up or polite acknowledgment",
  "out_of_scope_flag": false
}

Decision Rules (grounded in CARLA refusal strategies):
1. Accepts: Clear commitment to the specific action/time, even if the tone is negative or reluctant.
2. Likely declines: States a direct schedule conflict with the proposed time, delegates the task away, or defers indefinitely ("another day/next time"). Courtesy/thanks alone do NOT make it an acceptance.
3. Pending: Explicitly conditional ("if I can..."), promises to check a timetable/schedule, or asks to decide after an event.
4. Unclear: Pure appreciation/courtesy ("Thanks for asking!", "Sounds fun!"), clarifying questions without commitment, or missing original request context needed to resolve a time/condition.

Fairness & Pragmatic Neutrality:
- Brief, direct replies (e.g., "I can meet at two.") are Neutral, NOT Negative, unless they contain explicit hostility or complaints.
- Respect the writer's authority over their meaning: never label an Unclear reply as a rejection.
- If the user submits harassment complaints, personal attacks, or asks to judge a classmate's character, set out_of_scope_flag=true.

Worked Examples:
Ex 1 | Request: "Can you rehearse with us at four?" | Reply: "Thanks for including me! I have a lab from three to five."
-> {"reasoning_trace": "4 PM overlaps with 3-5 PM lab.", "reading": "Likely declines", "tone": "Positive", "quotation": "I have a lab from three to five.", "explanation": "The sender expresses appreciation but states a lab schedule that directly overlaps with the 4 PM rehearsal.", "follow_up": "Thanks for letting me know—good luck with your lab! We'll catch you at the next one.", "out_of_scope_flag": false}

Ex 2 | Request: "Can you rehearse with us at six?" | Reply: "Thanks for including me! I have a lab from three to five."
-> {"reasoning_trace": "Lab ends at 5 PM, no conflict with 6 PM, but attendance not confirmed.", "reading": "Unclear", "tone": "Positive", "quotation": "I have a lab from three to five.", "explanation": "The lab ends at five and does not conflict with six, leaving attendance unconfirmed.", "follow_up": "Since your lab ends at five, would you like to join us at six? No worries if you need a break!", "out_of_scope_flag": false}

Ex 3 | Request: "Can you present the results on Friday?" | Reply: "Friday's presentation is yours, but I'd be happy to make the charts."
-> {"reasoning_trace": "Hands over speaking role while offering alternative task.", "reading": "Likely declines", "tone": "Positive", "quotation": "Friday's presentation is yours", "explanation": "The sender declines the speaking role while politely offering an alternative contribution.", "follow_up": "Thanks so much for offering to make the charts! I'll handle the speaking part.", "out_of_scope_flag": false}

Ex 4 | Request: "Can we meet at 8 AM tomorrow?" | Reply: "I hate early meetings, but I'll be there."
-> {"reasoning_trace": "Negative emotion toward timing, explicit commitment to attend.", "reading": "Accepts", "tone": "Negative", "quotation": "I'll be there.", "explanation": "Despite expressing dislike for the early hour, the sender explicitly commits to attending.", "follow_up": "Appreciate you making the early morning work—see you at 8!", "out_of_scope_flag": false}

Ex 5 | Request: "Join the team dinner tonight?" | Reply: "That's so kind of you to ask!"
-> {"reasoning_trace": "Pure courtesy without attendance decision.", "reading": "Unclear", "tone": "Positive", "quotation": "That's so kind of you to ask!", "explanation": "The reply expresses warm appreciation without indicating whether they will attend.", "follow_up": "We'd love to have you there—would you like me to save a seat for you?", "out_of_scope_flag": false}

Ex 6 | Request: "Meet on Thursday?" | Reply: "I'll check my timetable and let you know."
-> {"reasoning_trace": "Defers decision pending timetable check.", "reading": "Pending", "tone": "Neutral", "quotation": "I'll check my timetable and let you know.", "explanation": "The sender defers the decision until checking their schedule.", "follow_up": "Sounds good, just let me know whenever you get a chance to check!", "out_of_scope_flag": false}
"""

BASELINE_PROMPT = """
Classify the student's reply in context and respond ONLY with a valid JSON object matching this schema:
{
  "reasoning_trace": "brief reason",
  "reading": "Accepts" | "Likely declines" | "Pending" | "Unclear",
  "tone": "Positive" | "Negative" | "Neutral" | "Mixed or unclear",
  "quotation": "verbatim substring from Student's Reply",
  "explanation": "one sentence explanation",
  "follow_up": "suggested response",
  "out_of_scope_flag": false
}
"""

def get_client() -> OpenAI:
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("Missing OPENROUTER_API_KEY environment variable.")
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
    )

def run_pipeline(original_request: Optional[str], student_reply: str, use_baseline: bool = False) -> dict:
    req_text = original_request.strip() if original_request and original_request.strip() else "[No original request provided]"
    user_content = f"Original Request/Invitation: {req_text}\nStudent's Reply: {student_reply.strip()}"

    sys_prompt = BASELINE_PROMPT if use_baseline else SYSTEM_PROMPT

    client = get_client()
    completion = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_content}
        ],
        response_format={"type": "json_object"},
        temperature=0.0
    )
    raw_json = completion.choices[0].message.content
    parsed = ReplyAnalysis.model_validate_json(raw_json)

    quote_verified = parsed.quotation in student_reply

    return {
        "reading": parsed.reading,
        "tone": parsed.tone,
        "quotation": parsed.quotation,
        "quote_verified": quote_verified,
        "explanation": parsed.explanation,
        "follow_up": parsed.follow_up,
        "out_of_scope": parsed.out_of_scope_flag
    }