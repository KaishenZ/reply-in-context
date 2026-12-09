"""Quick live smoke test for the core presentation demo cases against the configured API."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import run_pipeline

DEMO_CASES = [
    ("Rehearsal 4 PM (Conflict)", "Can you rehearse with us at four?", "Thanks for including me! I have a lab from three to five."),
    ("Rehearsal 6 PM (Context Shift)", "Can you rehearse with us at six?", "Thanks for including me! I have a lab from three to five."),
    ("Difficult Case (Decline + Offer)", "Can you present the results on Friday?", "Friday's presentation is yours, but I'd be happy to make the charts."),
    ("Missing Context", "", "I have a lab from three to five."),
]

for name, req, rep in DEMO_CASES:
    res = run_pipeline(req, rep)
    print(f"\n[{name}]")
    print(f"  status={res['status']} | reading={res['reading']} | tone={res['tone']}")
    print(f"  carla={res['carla_strategy']} | quote_ok={res['quote_verified']} | needs_context={res['needs_context']}")
    print(f"  quote={res['quotation']!r}")
    print(f"  explanation={res['explanation']}")
    print(f"  follow_up={res['follow_up']}")
