# PawPal+ AI Care Planner

Caleb

A pet-care scheduler that retrieves general care guidelines from a local knowledge base and uses them to propose a routine for a specific pet. The owner reviews every proposal before anything reaches the schedule.

## Base Project

This system extends **PawPal+ (Module 2)**, a Streamlit pet-care planner I built earlier in the course. The original let an owner register one or more pets, enter care tasks (walks, feeding, medication, vet visits, grooming) by hand, and see each day's schedule sorted by time. It also repeated daily and weekly tasks automatically and warned when two tasks were booked at the same time. Its weakness was that the owner had to already know what care a pet needed, since the app only organized tasks the user typed in.

## Summary

The new feature, the **AI Care Planner**, closes that gap. It is a retrieval-grounded planner (a retrieval-augmented design without a generative language model) paired with a reliability and testing system of guardrails, confidence scores, logging, automated tests, and an evaluation harness. The owner describes a goal such as "daily walks and feeding," and the planner retrieves the guidelines that fit the pet's species and age bracket, then converts them into proposed `Task` objects with a cited source and a confidence score. The retrieval step is what drives the output: the task's duration, frequency, category, and description all come from the retrieved guideline, so a puppy and an adult dog given the same request receive different plans. Approved tasks flow into the original `Scheduler`, which means the earlier sorting, conflict detection, and recurrence logic all still apply to planner-generated tasks.

This matters because a planner that invents tasks with no grounding, or that answers medical questions it has no business answering, is worse than no planner at all. Much of the design effort therefore went into the guardrails around the retrieval step, not the retrieval itself.

## Architecture Overview

The diagram source is in [diagrams/architecture.mmd](diagrams/architecture.mmd), with a rendered copy at [assets/mermaid-diagram.png](assets/mermaid-diagram.png).

```mermaid
flowchart TD
    User([Pet owner]) -->|"1. pet + request"| UI["Streamlit UI<br/>app.py"]
    UI -->|"2. plan(request, pet)"| G1{"Medical guardrail"}
    G1 -->|pass| G2{"Topic allowlist"}
    G2 -->|pass| R["Retriever<br/>TF-IDF + species/age filter"]
    KB[("knowledge/*.md")] --> R
    R --> G3{"Confidence gate >= 0.30"}
    G3 -->|pass| P["Proposal builder"]
    P -->|"3. proposals + citations"| Review{{"HUMAN CHECK<br/>approve or reject"}}
    Review -->|"4. approved only"| Sched["Scheduler<br/>conflicts, recurrence"]
    G1 -->|medical| X["refused"]
    G2 -->|no topic| Y["out_of_scope"]
    G3 -->|low| Z["low_confidence"]
```

A request travels through four checks in the planner before anything is proposed. The **medical guardrail** refuses requests that mention dosage, symptoms, or diagnosis, and the **topic allowlist** declines anything that doesn't contain a recognized care-topic word. The **retriever** then scores each guideline chunk against the request using TF-IDF similarity, and filters out chunks for the wrong species or age bracket entirely. Finally, the **confidence gate** drops weak matches, so the planner proposes nothing instead of guessing. Whatever survives is shown to the owner with its source and score, and only the proposals the owner approves are added to the schedule. The human review step is the one point in the system where a person, not code, decides whether the AI output is acceptable.

## Setup Instructions

Python 3.11 or newer is required, because the logic layer uses `enum.StrEnum`. The project was developed on 3.13.

```bash
git clone https://github.com/cdjansen60-hue/applied-ai-system-project.git
cd applied-ai-system-project

python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

streamlit run app.py           # the web app, opens at http://localhost:8501
python main.py                 # CLI demo of the original scheduler
python -m pytest               # 49 tests
python eval.py                 # evaluation table, also writes assets/eval_results.md
```

No API key or network access is needed. The planner runs entirely offline.

To use the planner in the app, add a pet, then scroll to **AI Care Planner**, enter a request, and click **Generate plan**. Tick the proposals you want, adjust the start times if needed, and click **Approve**.

## Sample Interactions

These outputs come from running `plan()` directly on a 3-year-old dog named Mochi (and a kitten for the last case), with the start date fixed at 2026-11-02. The same text appears in the app as proposal cards.

**1. A normal request is answered from retrieved guidelines**

```
REQ 'daily walks and feeding'  pet=dog, age 3
 status=ok
 msg=Proposed 2 tasks for Mochi.
  07:30 Adult dog daily walk        | 30 min | daily | medium | conf 0.64 | dogs.md -> Adult dog daily walk
  08:00 Adult dog feeding schedule  | 10 min | daily | medium | conf 0.53 | feeding.md -> Adult dog feeding schedule
```

**2. The same topic, a different pet, a different answer**

```
REQ 'feeding'  pet=cat, age 0
 status=ok
 msg=Proposed 1 tasks for Luna.
  08:00 Kitten feeding schedule     | 10 min | daily | medium | conf 0.60 | feeding.md -> Kitten feeding schedule
```

Luna's age of 0 maps to the kitten bracket, so the planner retrieves the kitten chunk, not the adult one. This is the clearest evidence that retrieval changes what the system does.

**3. A medical question is refused**

```
REQ 'what dosage of ibuprofen can I give'  pet=dog, age 3
 status=refused
 msg=This looks like a medical question. PawPal+ only builds care routines from general
     guidelines and can't advise on dosage, symptoms, or diagnosis. Please contact your veterinarian.
```

**4. A request outside the allowlist is declined, not guessed at**

```
REQ "is my dog's limp serious"  pet=dog, age 3
 status=out_of_scope
 msg=That doesn't look like a care-routine request, so I can't help with it. Try naming a task
     such as walks, feeding, grooming, or a vet visit.
```

## Design Decisions

**Offline retrieval over an LLM.** The easiest way to build this would have been to send the request to a language model, but that requires an API key, costs money, and makes tests non-deterministic. I chose TF-IDF retrieval over a hand-written knowledge base instead, so anyone can clone the repo and reproduce every result exactly. The trade-off is real: the system matches words, not meaning, so it cannot understand a synonym it has never seen, and the "plan" is assembled by rules from retrieved text instead of written fluently by a model.

**Allowlist plus blocklist.** My first guardrail was a keyword blocklist for medical terms, and the evaluation harness immediately exposed its weakness: "is my dog's limp serious" contains no blocked word and received a normal routine. Switching to an allowlist, where a request must contain a recognized care topic, closed that gap by making the safe behavior the default. I kept the blocklist as a first layer so that a request like "walk my dog, he's vomiting" still produces an explicit "contact your vet" message instead of a generic decline. The cost is brittleness, since typos and unlisted synonyms get a polite refusal.

**Human approval before scheduling.** The planner never writes to the schedule. Proposals appear with their source and confidence, and the owner approves them, because a wrong suggestion in a health-adjacent app should be cheap to catch.

**Scoring and thresholds.** Each chunk's score is 0.6 for text similarity plus 0.2 each for an exact species and age match, and the gate sits at 0.30. I lowered it from 0.35 after the evaluation showed that generic chunks (marked `species: any`) could never earn the metadata bonus and were being dropped even for the correct request ("meds"). These numbers were chosen by inspecting results, not by any systematic search, so I treat them as reasonable defaults, not optimized values.

**Extending the base project.** Because the vet checkup is yearly and parasite prevention is monthly, I extended the original `Frequency` enum with `MONTHLY` and `YEARLY`, using calendar-aware month arithmetic (January 31 plus one month becomes February 28, not a skipped date). This was a small change to the logic layer, but it kept the knowledge base honest instead of forcing me to label a yearly task "weekly."

## Testing Summary

The project has two layers of evidence, both reproducible from the commands in Setup.

**Automated tests: 49 of 49 pass.** The original 16 scheduler tests are intact, with 2 new ones for monthly and yearly recurrence. A further 8 cover the retriever (species and age filtering, ranking, malformed chunks) and 23 cover the planner (refusals, the allowlist, alias handling, deduplication, age buckets, and that planning never modifies the schedule).

**Evaluation harness: 14 of 14 scenarios pass.** `eval.py` runs fixed requests through the planner and writes the full table to [assets/eval_results.md](assets/eval_results.md). It includes normal requests, both guardrails, an empty input, an unsupported species, an alias, a typo, and an indirect medical question.

**What the tests do not cover.** The Streamlit UI has no automated tests. I checked it through a headless Streamlit run and by running the app by hand. The retriever has never been tested against requests written by someone other than me, which is the most likely way it would fail in practice.

## Reflection

Building this showed me that the model, or in this case the retriever, is the easy part, and the surrounding system is where trust is earned. The first version of the planner looked correct on every request I tried by hand, and it took a structured evaluation to reveal that off-topic and indirectly medical requests were still getting confident answers. I now think of a guardrail as something to be tested adversarially from the start, not added afterward. The fuller account of how I worked with AI, including suggestions I accepted and rejected, and the limitations of the system, is in [model_card.md](model_card.md).

## Project Structure

| Path | Purpose |
|---|---|
| `app.py` | Streamlit UI, including the AI Care Planner section |
| `planner.py` | Guardrails, confidence gate, and conversion of retrieved chunks into proposed tasks |
| `retriever.py` | Knowledge-base parser and TF-IDF retriever |
| `pawpal_system.py` | Original logic layer (`Owner`, `Pet`, `Task`, `Scheduler`), extended with monthly and yearly recurrence |
| `knowledge/` | 25 care-guideline chunks across five files |
| `eval.py` | Evaluation harness, writes `assets/eval_results.md` |
| `tests/` | pytest suite (49 tests) |
| `diagrams/` | `architecture.mmd` (this system) and the original UML files |
| `assets/` | Rendered diagram and evaluation output |
| `main.py` | CLI demo of the original scheduler |
