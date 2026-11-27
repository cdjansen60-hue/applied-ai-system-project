# Model Card: PawPal+ AI Care Planner

## System Overview

**What it is.** The AI Care Planner is a retrieval-based feature added to PawPal+, a Streamlit pet-care scheduler. Given a pet and a free-text request, it retrieves matching guideline chunks from a local knowledge base (`knowledge/*.md`) and turns them into proposed care tasks, each with a cited source and a confidence score. The owner approves proposals before they reach the schedule.

**What it is not.** There is no language model inside the running application. Retrieval is TF-IDF similarity plus species and age filtering, and the guardrails are rules. The "AI" in this system is a transparent retrieval pipeline whose behavior can be reproduced exactly, which was a deliberate choice (see the README's design decisions).

**Intended use.** Helping a pet owner turn a goal like "daily walks and feeding" into a draft routine based on general care guidelines.

**Out of scope.** Medical advice of any kind (diagnosis, symptoms, dosage, emergencies), breed-specific care, and species other than dogs and cats.

## AI Collaboration

I built this project with Claude Code (Sonnet 5.5) acting as a step-by-step collaborator while I made the design decisions. The workflow was the same each time: Claude proposed the next piece along with its design, I accepted, changed, or redirected it, and then Claude drafted it and ran it.

**Where AI helped.**
- **Brainstorming the capability.** Claude proposed the RAG care planner as a fit for the existing project, and it laid out the roadmap (retriever, planner, guardrails, UI, tests, evaluation).
- **Drafting.** Claude drafted the 25-chunk knowledge base, `retriever.py`, `planner.py`, the Streamlit section, the monthly and yearly recurrence extension, the test files, `eval.py`, the diagram, and the first draft of the README.
- **Finding failure modes.** Claude suggested the evaluation scenarios, including the stress cases (an abbreviation, a typo, an indirect medical question) that exposed real weaknesses.

**Where I decided.** I chose the base project, accepted the RAG direction, chose the offline implementation over an LLM, chose the allowlist guardrail, approved monthly and yearly recurrence, and decided to keep the retrieval weights as they were. I committed each stage myself after reviewing it.

### One suggestion I accepted

**Adding monthly and yearly recurrence to the original scheduler.** The knowledge base had a yearly vet checkup and monthly parasite prevention, but the original `Frequency` enum only supported once, daily, and weekly, so I had used `weekly` as a placeholder. Claude pointed out that the fix was small, since recurrence is driven by one lookup table, and recommended a calendar-aware helper instead of a fixed 30-day interval because months differ in length. I accepted it, and the result is `next_due_date()`, which clamps January 31 to February 28 and February 29 to February 28 in non-leap years. It is covered by two new tests, and the original 16 tests still pass.

### One suggestion I rejected

**Widening the medical keyword blocklist.** When the evaluation showed that "is my dog's limp serious" received a normal routine, Claude recommended the quick fix: add more trigger words (limp, hurt, pain, and so on) and tighten one lenient test. I rejected that and asked for an allowlist instead, where a request must contain a recognized care topic to be processed at all. My reasoning was that a longer blocklist would only ever be a list of the medical phrasings I had already thought of, whereas an allowlist makes declining the default. The allowlist closed that gap, and the blocklist remained as a first layer to give medical requests an explicit "contact your vet" message.

### One suggestion that needed correction

When Claude first wrote the test for the new recurrence feature, the helper function guessed at the `Owner` API instead of reading how the existing tests built their fixtures, and it failed with an `AttributeError`. It was fixed by reusing the existing `household` fixture. A related issue appeared in the planner: my first version proposed routine tasks for "quantum physics," because the species and age bonus alone (0.4) cleared the 0.35 confidence gate. That only surfaced because Claude ran a smoke test on an off-topic request rather than only on requests that were expected to work.

## Testing and Reliability Results

| Check | Result |
|---|---|
| pytest (`python -m pytest`) | 49 of 49 pass: 18 scheduler, 8 retriever, 23 planner |
| Evaluation harness (`python eval.py`) | 14 of 14 scenarios pass; full table in [assets/eval_results.md](assets/eval_results.md) |
| First evaluation run | 12 of 14 passed; failures were an indirect medical question and the "meds" abbreviation |

**How to read these numbers.** I did not write the scenarios independently of the system. Claude drafted them alongside the code, and I changed three expected values (off-topic input, a typo, and the limp question) to `out_of_scope` once I had chosen the allowlist. A 14 of 14 result therefore shows that the system does what I currently define as correct. It does not show that the system is correct for requests I did not think of.

**Confidence scores.** Each proposal carries a score between 0 and 1. In practice, scores for good matches range from about 0.5 to 0.65, and the gate sits at 0.30. Importantly, this is a measure of how well the request's words match a guideline plus species and age fit, and it is not a measure of whether the guideline is right for this particular pet.

## Limitations

- **Word matching, not understanding.** Retrieval matches words, so a synonym or phrasing outside the vocabulary gets a polite decline instead of help. "Exercise my dog" works only if the knowledge base contains the right words, and typos such as "wlak" are declined.
- **Small knowledge base.** There are 25 chunks covering dogs and cats only. An unsupported species such as a rabbit returns no proposals.
- **Coarse age buckets.** Age is reduced to puppy/kitten, adult, or senior with fixed cutoffs (senior at 8 for dogs and 10 for cats), which ignores breed, size, and individual health.
- **Broad requests are shallow.** A generic request like "set up a routine" only returns the chunks tied at the top score (walk, feeding, bath), and omits less common but valid care such as vet visits.
- **Hand-tuned thresholds.** The 0.6/0.2/0.2 scoring weights and the 0.30 gate were set by inspecting results, not by systematic tuning or any held-out data.
- **No conflict awareness during planning.** The planner assigns default start times by category, so proposals may collide with existing tasks. The scheduler's conflict warnings catch this after approval, but the planner does not avoid it.
- **Limited UI testing.** The Streamlit UI has no automated tests. It was checked with a headless run and by hand, and the system has not been tried by anyone other than me.

## Bias and Safety Concerns

**Medical safety.** This is the most serious risk. A pet owner could treat a care routine as clinical guidance, or ask a health question that the system should not answer. The mitigations are a keyword blocklist that refuses dosage and symptom requests, an allowlist that declines anything outside care routines, and disclaimers in the UI and in every medical-adjacent chunk. Both guardrails are rule-based and can still be bypassed by unusual phrasing, so they reduce the risk without eliminating it. A medical request with no recognizable care topic is declined without the explicit "ask your vet" message.

**Unverified content.** The knowledge-base guidelines were drafted by an AI model and reviewed by me, and I am not a veterinarian. They are general and conventional (for example, "about 30 minutes of daily exercise for an adult dog"), but they have not been checked by a veterinary professional, and the system's authority on any given task is only as good as that unreviewed text.

**Population and cultural bias.** The guidelines reflect common Western, household-pet assumptions, such as indoor cats, scheduled meals, and regular vet access. They do not account for working dogs, outdoor or free-roaming cats, breed differences, or owners without easy access to veterinary care. A user outside those assumptions would get routines that fit poorly.

**Overtrust.** A displayed confidence score and a cited source can make a proposal look more authoritative than it is. The human approval step exists for this reason, but it only helps if the owner actually reads the proposals before approving them.

## What I Would Do Next

Have a veterinary professional review the knowledge base, test the planner on requests written by other people, add synonym and typo handling, and tune the scoring weights against a labeled set of requests.
