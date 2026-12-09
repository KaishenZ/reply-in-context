"""
Structured pragmatic knowledge source for Reply in Context.

Source:
University of Minnesota, Center for Advanced Research on Language Acquisition (CARLA).
"Refusals: Functions and Classifications" (Beebe, Takahashi, & Uliss-Weltz, 1990 taxonomy).
https://carla.umn.edu/speechacts/refusals/american.html
"""

from typing import Dict, List

CARLA_CITATION = (
    "University of Minnesota, CARLA — Refusals: Functions and Classifications "
    "(Beebe, Takahashi, & Uliss-Weltz taxonomy)"
)

CARLA_STRATEGIES: Dict[str, Dict[str, str]] = {
    "Direct Acceptance": {
        "category": "Commitment",
        "description": "Explicitly commits to the requested action or time, regardless of whether the wording sounds enthusiastic or reluctant.",
        "citation": CARLA_CITATION,
    },
    "Explanation / Excuse": {
        "category": "Indirect Refusal (CARLA)",
        "description": "Conveys a refusal indirectly by stating an external schedule conflict, obligation, or constraint that prevents participation.",
        "citation": CARLA_CITATION,
    },
    "Alternative / Counter-offer": {
        "category": "Indirect Refusal (CARLA)",
        "description": "Declines the specific requested task or time while proposing a different contribution or substitute option.",
        "citation": CARLA_CITATION,
    },
    "Delegation / Role Redirection": {
        "category": "Indirect Refusal (CARLA)",
        "description": "Indirectly declines a requested role by handing it back to the requester or suggesting someone else is better suited.",
        "citation": CARLA_CITATION,
    },
    "Postponement / Indefinite Deferral": {
        "category": "Indirect Refusal (CARLA)",
        "description": "Softens a refusal by deferring vaguely to an unspecified future time (e.g., 'another day, perhaps') without committing.",
        "citation": CARLA_CITATION,
    },
    "Conditional / Hedged Commitment": {
        "category": "Pending / Conditional",
        "description": "Makes participation contingent on an unresolved condition, schedule check, or upcoming event.",
        "citation": CARLA_CITATION,
    },
    "Gratitude / Appreciation (Adjunct)": {
        "category": "Adjunct to Refusals (CARLA)",
        "description": "Expresses thanks or warmth to maintain rapport. In CARLA's framework, appreciation can accompany a refusal and does not by itself confirm attendance.",
        "citation": CARLA_CITATION,
    },
    "Statement of Regret / Apology (Adjunct)": {
        "category": "Adjunct to Refusals (CARLA)",
        "description": "Uses an apology or expression of regret (e.g., 'so sorry') to soften a decline or constraint.",
        "citation": CARLA_CITATION,
    },
    "Clarification / Information Request": {
        "category": "Unclear / Information Seeking",
        "description": "Asks a logistical question about the plan without stating whether they will accept or decline.",
        "citation": CARLA_CITATION,
    },
    "Missing Context / Unresolved Reference": {
        "category": "Context Required",
        "description": "Mentions a time window or constraint whose conflict with the plan cannot be determined without the original invitation or request.",
        "citation": CARLA_CITATION,
    },
}

VALID_CARLA_STRATEGIES: List[str] = list(CARLA_STRATEGIES.keys())


def get_carla_card(strategy_name: str) -> Dict[str, str]:
    """Return the structured CARLA strategy metadata for a given strategy name."""
    if strategy_name in CARLA_STRATEGIES:
        return {"name": strategy_name, **CARLA_STRATEGIES[strategy_name]}
    return {
        "name": strategy_name,
        "category": "Pragmatic Strategy",
        "description": "Pragmatic strategy identified from the wording of the exchange.",
        "citation": CARLA_CITATION,
    }
