# Healthcare Master Data Management & Patient Identity Resolution

[**Explore Identity Lab**](https://yuqi-han.github.io/healthcare-master-data-management/) · [Excel workbook](docs/identity.xlsx) · [Methods and runbook](RUNBOOK.md) · [Build status](https://github.com/Yuqi-Han/healthcare-master-data-management/actions/workflows/checks.yml)

**Would you merge two records if they shared a phone number and a birth date?** Synthetic households in this study include siblings with similar names and shared contact details. A single mistaken edge can join five records. The dashboard lets a reviewer compare the evidence, replay a mistaken decision and check the rollback.

![Held-out patient identity scorecard and false merge case](overview.png)

## Results on a fixed synthetic test set

Three simulated feeds contribute 720 records for 240 people. Training and test households are disjoint. The 240 test records represent 80 people and 28,680 possible pairs, including 240 true links. Blocking retained 232 true pairs among 1,588 candidates.

| Rule | True links | False links | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| Exact name and birth date | 114 | 0 | 100% | 47.5% | 64.4% |
| Jaro-Winkler at 0.95 | 216 | 102 | 67.9% | 90.0% | 77.4% |
| Guarded graph | 138 | 0 | 100% | 57.5% | 73.0% |

The guarded graph recovered 24 more true pairs than the exact rule. It left 136 provisional master IDs for 80 people and routed 337 candidate pairs to review. The one-record-per-source constraint fits this generator unusually well. Zero observed false merges in this sample provides no guarantee for other data. [All seven comparisons](docs/benchmark.csv) · [Missed links](docs/errors.csv)

## Three investigations

1. **Review desk** — Compare Q0001 without seeing the reference answer. Decide whether to link the pair. Then use **Merge replay** to inspect the consequences of overriding the source constraint and reversing the decision.
2. **Identity graph** — Open a master, trace each selected value to the contributing source and inspect field conflicts. Use **Crosswalk** to reconcile all three feeds.
3. **Thresholds** — Move the cutoff from 0.90 to 0.50. Compare false links with the number of cases awaiting review. These estimates precede the graph constraint.

## Reproduce with Python 3.12

~~~bash
python -m pip install -r requirements.txt
python -m unittest
python pipeline.py
python verify.py
~~~

Open docs/index.html locally. The build writes a SQLite database under work/ and a static dashboard, workbook and 17 CSV reports under docs/. The optional container checks the read-only API, Splink candidate count, DuckDB Parquet round trip and PostgreSQL source reconciliation.

## Portfolio context

This independent project by Yuqi Han complements [delivery quality](https://github.com/Yuqi-Han/healthcare-data-quality-framework), [AI privacy review](https://github.com/Yuqi-Han/ai-privacy-governance-monitoring), [claims analytics](https://github.com/Yuqi-Han/healthcare-claims-analytics), [prior authorization](https://github.com/Yuqi-Han/fhir-prior-authorization), [healthcare ETL](https://github.com/Yuqi-Han/healthcare-data-engineering-etl-pipeline) and [data governance](https://github.com/Yuqi-Han/healthcare-data-governance-catalog). No patient data, employer systems or live integrations are involved. For education only.
