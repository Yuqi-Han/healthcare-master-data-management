# Healthcare Master Data Management & Patient Identity Resolution

[Yuqi Han](https://github.com/Yuqi-Han) · **07 / Master data** · Synthetic study · [Read-only demo](https://yuqi-han.github.io/healthcare-master-data-management/)

[**Open Identity Lab V2**](https://yuqi-han.github.io/healthcare-master-data-management/) · [Excel evidence](docs/identity.xlsx) · [Methods](RUNBOOK.md) · [BI setup](BI.md) · [Release checks](https://github.com/Yuqi-Han/healthcare-master-data-management/actions/workflows/checks.yml)

**When should two records become one?** This study follows a candidate from initial scoring through steward review, master reassignment and rollback. It also tests whether an identifier left in a simulated non-production extract stops release.

## Dashboard walkthrough

Inspect **Pair evidence**, **Review desk** and **Golden records**. Follow-up increased exact unification from 79.0% to 91.6% in the simulation. Inspect incorrect links before accepting that gain.

[![Patient identity walkthrough, with numbered steps and captions](https://raw.githubusercontent.com/Yuqi-Han/Yuqi-Han/main/assets/p7.gif)](https://yuqi-han.github.io/healthcare-master-data-management/)

<details>
<summary>Static preview</summary>

![Review impact, release decision and three source policies](overview.png)

</details>

### Decision flow

```mermaid
flowchart TD
    A["Standardized identities"] --> C["Candidate pairs"]
    B["Blocking keys"] --> C
    C --> D{"Match decision"}
    D -->|Review| E["Steward review"]
    D -->|Pass| F["Golden record"]
```


## What changed after review?

The generator creates 20,000 records from six feeds for 5,000 synthetic identities. The primary test split contains 2,000 rows for 500 people. Each household stays in a single partition. An independent split permutation removes the V1 coupling between shared phones and test assignment.

| Primary test set | Before | After simulated follow-up |
|---|---:|---:|
| Provisional master IDs | 628 | 540 |
| People correctly unified with no outsiders | 79.0% | 91.6% |
| Pair recall | 87.767% | 95.833% |
| Pair precision | 99.810% | 99.826% |
| Incorrect pairs | 5 | 5 |

The rule-based follow-up simulation closed 362 of 459 cases. Another 78 need escalation and 19 reopened. Five incorrect pairs remain in two mixed clusters. A privacy check on a separate masked fixture cannot clear those identity errors. [Review results](docs/progress.csv) · [False links and misses](docs/errors.csv) · [Release evidence](docs/controls.csv)

## Try three decisions

1. In **Review desk**, compare the two records, inspect the logistic evidence and preview a judgment. In **Merge replay**, undo a deliberately incorrect override. The baseline stays intact.
2. In **Validation**, compare a contaminated synthetic extract with the corrected version. In **Privacy**, examine the effect of field suppression on a fixed agreement rule.
3. In **Robustness**, inspect five seeds and the frozen V1 study. In **Benchmarks**, compare Splink, logistic regression, fuzzy matching, tree models and the constrained graph. V1 and V2 use different cohorts. Their raw scores are not a controlled comparison.

## Reproduce

Use Python 3.12. The generated dashboard opens offline from docs/index.html.

~~~bash
python -m pip install -r requirements.txt
python -m unittest
python pipeline.py
python verify.py
~~~

[Local review and API](RUNBOOK.md) · [FHIR R4B sample](docs/bundle.json) · [Cohort checks](docs/cohorts.csv) · [Benchmark measurements](performance.csv) · [V1 release](https://github.com/Yuqi-Han/healthcare-master-data-management/tree/935113519ee9ca09d69b2fdb78373df088fd9067)

Independent portfolio study by Yuqi Han. Generated fixtures only. No real patients, client systems, clinical decisions or production approvals.

---

**Related studies** · [Data catalog](https://github.com/Yuqi-Han/healthcare-data-governance-catalog) · [FHIR intake](https://github.com/Yuqi-Han/fhir-prior-authorization) · [Quality & masking](https://github.com/Yuqi-Han/healthcare-data-quality-framework)

[Back to Yuqi Han’s portfolio](https://github.com/Yuqi-Han)
