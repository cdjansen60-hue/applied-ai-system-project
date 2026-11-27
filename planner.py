"""Care planner: retrieval-grounded task proposals for a pet, with guardrails.

Flow: request -> refusal check -> retrieval -> confidence gate -> proposals.
Nothing is added to a schedule here; the UI shows proposals and the user approves them.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import date, time

from pawpal_system import Frequency, Pet, Priority, Task
from retriever import Retriever, tokenize

logger = logging.getLogger(__name__)

MIN_CONFIDENCE = 0.35
MAX_PROPOSALS = 6

# Guardrail: requests we will not answer from general guidelines.
REFUSAL_PATTERN = re.compile(
    r"\b(dose|dosage|dosing|mg|milligram|diagnos\w*|symptoms?|sick|ill|poison\w*|"
    r"emergency|bleeding|seizure|vomit\w*|prescri\w+|how much (medicine|medication))\b",
    re.I)
REFUSAL_MESSAGE = ("This looks like a medical question. PawPal+ only builds care routines "
                   "from general guidelines and can't advise on dosage, symptoms, or "
                   "diagnosis. Please contact your veterinarian.")

DEFAULT_START = {"walk": time(7, 30), "feeding": time(8, 0), "play": time(18, 0),
                 "training": time(17, 0), "grooming": time(19, 0),
                 "medication": time(9, 0), "vet": time(10, 0)}
HIGH_PRIORITY = {"medication", "vet"}
CATEGORY_ALIASES = {"meds": "medication", "medicine": "medication", "food": "feeding",
                    "meal": "feeding", "meals": "feeding", "groom": "grooming",
                    "brush": "grooming", "brushing": "grooming", "bath": "grooming"}


@dataclass
class Proposal:
    task: Task
    source: str        # e.g. "dogs.md -> Adult dog daily walk"
    confidence: float  # retrieval score, 0..1
    reason: str        # the guideline text the task is based on


@dataclass
class PlanResult:
    status: str  # "ok" | "refused" | "low_confidence"
    message: str
    proposals: list[Proposal] = field(default_factory=list)


def age_bucket(species: str, age: int) -> str:
    """Map a pet's age in years to a knowledge-base age bucket."""
    species = species.lower()
    if age < 1:
        return "kitten" if species == "cat" else "puppy"
    senior_at = 10 if species == "cat" else 8
    return "senior" if age >= senior_at else "adult"


def _requested_categories(request: str) -> set[str]:
    words = set(tokenize(request))
    return {CATEGORY_ALIASES.get(w, w) for w in words} & set(DEFAULT_START)


def plan(request: str, pet: Pet, retriever: Retriever, start_date: date | None = None) -> PlanResult:
    """Propose care tasks for `pet` based on retrieved guidelines."""
    start_date = start_date or date.today()
    if not request.strip():
        return PlanResult("low_confidence", "Please describe what you'd like help planning.")
    if REFUSAL_PATTERN.search(request):
        logger.warning("Refused medical request for %s: %r", pet.name, request)
        return PlanResult("refused", REFUSAL_MESSAGE)

    species, bucket = pet.species.lower(), age_bucket(pet.species, pet.age)
    wanted = _requested_categories(request)
    results = [r for r in retriever.search(request, species, bucket, k=20)
               if r.score >= MIN_CONFIDENCE and (not wanted or r.chunk.category in wanted)]
    if not results:
        logger.info("Low confidence for %s: %r", pet.name, request)
        return PlanResult("low_confidence",
                          "I couldn't find guidelines that match that request well enough, "
                          "so I'm not proposing anything. Try naming a task such as walks or feeding.")

    existing = {(t.category, t.description.lower()) for t in pet.tasks}
    proposals: list[Proposal] = []
    for r in results[:MAX_PROPOSALS]:
        c = r.chunk
        try:
            task = Task(category=c.category, description=c.title, start_time=DEFAULT_START.get(c.category, time(9, 0)),
                        due_date=start_date, duration_minutes=c.duration_min,
                        priority=Priority.HIGH if c.category in HIGH_PRIORITY else Priority.MEDIUM,
                        frequency=Frequency(c.frequency))
            if task.duration_minutes <= 0:
                raise ValueError("duration must be positive")
        except ValueError as exc:
            logger.error("Dropping invalid chunk %r: %s", c.title, exc)
            continue
        if (task.category, task.description.lower()) in existing:
            continue
        proposals.append(Proposal(task, f"{c.source} -> {c.title}", r.score, c.text))

    if not proposals:
        return PlanResult("ok", f"{pet.name} already has tasks for everything I found.")
    logger.info("Proposed %d tasks for %s", len(proposals), pet.name)
    return PlanResult("ok", f"Proposed {len(proposals)} tasks for {pet.name}.", proposals)
