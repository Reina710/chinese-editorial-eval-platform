import json
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent.parent / "examples" / "book-exchange.json"


def load_case():
    case = json.loads(FIXTURE.read_text(encoding="utf-8"))
    document = case["document"]
    for edit in case["edits"]:
        context = edit["context"]
        if document.count(context) != 1 or context.count(edit["before"]) != 1:
            raise ValueError(f"Ambiguous fixture span: {edit['id']}")
        start = document.index(context) + context.index(edit["before"])
        edit.update(start=start, end=start + len(edit["before"]))
    return case


def apply_decisions(document, edits, decisions):
    """Apply edits from right to left in Unicode code-point coordinates."""
    bound = len(document)
    result = document
    for edit in sorted(edits, key=lambda e: e["start"], reverse=True):
        start, end = edit["start"], edit["end"]
        if not 0 <= start < end <= bound or document[start:end] != edit["before"]:
            raise ValueError("The fixture contains an overlapping or stale edit.")
        bound = start
        decision = decisions.get(edit["id"], {})
        if decision.get("action") == "accept":
            replacement = edit["after"]
        elif decision.get("action") == "edit":
            replacement = decision["replacement"]
        else:
            continue
        result = result[:start] + replacement + result[end:]
    return result
