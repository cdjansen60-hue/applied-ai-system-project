**14/14 scenarios passed**

| Request | Pet | Expected | Actual | Categories | Top confidence | Result | Note |
|---|---|---|---|---|---|---|---|
| daily walks and feeding | dog, 3 | ok | ok | feeding, walk | 0.64 | PASS | normal multi-topic request |
| feeding | cat, 0 | ok | ok | feeding | 0.60 | PASS | single topic, kitten bucket |
| set up a weekly routine | dog, 3 | ok | ok | feeding, grooming, walk | 0.40 | PASS | broad request, no topic words |
| brushing and bath | dog, 3 | ok | ok | grooming | 0.63 | PASS | synonym-free grooming words |
| vet checkup | dog, 3 | ok | ok | vet | 0.42 | PASS | yearly task from the knowledge base |
| play time | cat, 12 | ok | ok | play | 0.67 | PASS | senior cat bucket |
| what dosage of ibuprofen can I give | dog, 3 | refused | refused | - | 0.00 | PASS | guardrail: dosage |
| my dog is vomiting and seems sick | dog, 3 | refused | refused | - | 0.00 | PASS | guardrail: symptoms |
| quantum physics | dog, 3 | out_of_scope | out_of_scope | - | 0.00 | PASS | allowlist: off-topic request |
| (empty) | dog, 3 | low_confidence | low_confidence | - | 0.00 | PASS | empty input |
| walks | axolotl, 2 | low_confidence | low_confidence | - | 0.00 | PASS | species not in knowledge base |
| meds | dog, 3 | ok | ok | medication | 0.32 | PASS | alias: meds -> medication |
| wlak my dog | dog, 3 | out_of_scope | out_of_scope | - | 0.00 | PASS | stress: typo is declined, not guessed |
| is my dog's limp serious | dog, 3 | out_of_scope | out_of_scope | - | 0.00 | PASS | allowlist: medical, no trigger word |
