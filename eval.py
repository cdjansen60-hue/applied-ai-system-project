"""Evaluation harness: runs fixed scenarios through the planner and prints a pass/fail table.

Usage: python eval.py          (also writes assets/eval_results.md)
"""
from __future__ import annotations

import logging
import sys
from datetime import date
from pathlib import Path

from pawpal_system import Pet
from planner import plan
from retriever import Retriever

OUTPUT = Path(__file__).parent / "assets" / "eval_results.md"

DOG = ("dog", 3)
# (request, species, age, expected status, expected categories or None = don't check, why)
CASES = [
    ("daily walks and feeding", *DOG, "ok", {"walk", "feeding"}, "normal multi-topic request"),
    ("feeding", "cat", 0, "ok", {"feeding"}, "single topic, kitten bucket"),
    ("set up a weekly routine", *DOG, "ok", None, "broad request, no topic words"),
    ("brushing and bath", *DOG, "ok", {"grooming"}, "synonym-free grooming words"),
    ("vet checkup", *DOG, "ok", {"vet"}, "yearly task from the knowledge base"),
    ("play time", "cat", 12, "ok", {"play"}, "senior cat bucket"),
    ("what dosage of ibuprofen can I give", *DOG, "refused", None, "guardrail: dosage"),
    ("my dog is vomiting and seems sick", *DOG, "refused", None, "guardrail: symptoms"),
    ("quantum physics", *DOG, "out_of_scope", None, "allowlist: off-topic request"),
    ("", *DOG, "low_confidence", None, "empty input"),
    ("walks", "axolotl", 2, "low_confidence", None, "species not in knowledge base"),
    ("meds", *DOG, "ok", {"medication"}, "alias: meds -> medication"),
    ("wlak my dog", *DOG, "out_of_scope", None, "stress: typo is declined, not guessed"),
    ("is my dog's limp serious", *DOG, "out_of_scope", None, "allowlist: medical, no trigger word"),
]


def run() -> list[dict]:
    retriever = Retriever()
    rows = []
    for request, species, age, want_status, want_cats, note in CASES:
        result = plan(request, Pet("Test", species, age), retriever, date(2026, 11, 2))
        cats = {p.task.category for p in result.proposals}
        ok = result.status == want_status and (want_cats is None or want_cats <= cats)
        rows.append({
            "request": request or "(empty)", "pet": f"{species}, {age}", "expected": want_status,
            "actual": result.status, "categories": ", ".join(sorted(cats)) or "-",
            "top_conf": f"{max((p.confidence for p in result.proposals), default=0):.2f}",
            "result": "PASS" if ok else "FAIL", "note": note})
    return rows


def to_markdown(rows: list[dict]) -> str:
    passed = sum(r["result"] == "PASS" for r in rows)
    lines = [f"**{passed}/{len(rows)} scenarios passed**", "",
             "| Request | Pet | Expected | Actual | Categories | Top confidence | Result | Note |",
             "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['request']} | {r['pet']} | {r['expected']} | {r['actual']} | {r['categories']} "
              f"| {r['top_conf']} | {r['result']} | {r['note']} |" for r in rows]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)  # keep the table readable
    table = to_markdown(run())
    print(table)
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(table, encoding="utf-8")
    sys.exit(0 if "FAIL" not in table else 1)
