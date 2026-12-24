# Identity resolution study guide

## Boundaries

The input is generated locally from seed 707. Each of 120 fictional households contains two identities. Each identity has exactly one enrollment, clinic and claims record. This is intentionally difficult for similarity scoring and favorable to source constraints. Synthetic strings, date changes, typographical errors, sparse phones and shared demographics exercise specific failure modes. There is no upload or write endpoint on the site. Never replace the generator with private records for a public build.

Household index modulo three assigns 40 households to test and 80 to training before blocking. Identifiers are shuffled. Each household and its noisy copies stay together. Synthetic labels supervise model training and score held-out predictions. Labels also select a known negative for the isolated override example. They are excluded from production-style matching features, link rules and field selection. The reference file is public, so the exercise is open book.

## Decision logic

1. Standardize to uppercase ASCII alphanumerics. Birth dates in these fixtures are year-first. Blank strings cannot agree. This simple normalizer does not handle multilingual names or arbitrary date formats.
2. Retain pairs that agree on a populated phone, date of birth or five-character family prefix. Evaluate pairs across the entire split, including same-source pairs. The generator makes those pairs negative by construction. The broad prefix produces many hard negatives.
3. Compare exact full name and birth date, normalized Levenshtein similarity at 0.90 and Jaro-Winkler at 0.95. Name similarities use concatenated given and family names. Missing given names can inflate similarity.
4. The independent probabilistic baseline multiplies training prior odds by Laplace-smoothed match versus nonmatch likelihood ratios for name agreement (Jaro ≥ 0.95 and edit ≥ 0.85), date, phone and zone. The name signals are correlated, so conditional independence is a weak assumption. The logistic model learns six coefficients from candidate pairs. Neither score is clinically calibrated. Both standalone cutoffs are 0.90.
5. Tentatively link when logistic score ≥ 0.90, birth date agrees and either phone agrees or edit similarity ≥ 0.90. Review other scores ≥ 0.35. Process tentative links by descending score and record key. Reject a union into review if it would duplicate a source in the component. Real feeds often have multiple valid records per source. Reassess this constraint before generalizing.
6. NetworkX computes connected components. MPI keys derive from the smallest record ID and are snapshot identifiers. Majority among nonblank values wins. Ties prefer enrollment for names and birth date, clinic for phone and zone, claims last. Every choice carries its field donor, support and conflict indicator. The crosswalk preserves the input keys.
7. The simulated steward can defer or compare a judgment with truth. No decision is written back. The isolated replay deliberately bypasses the guard. A supervisor removes just the override edge. Graph equality and restored membership are checked before export. The persistent audit lists accepted baseline edges, while pairs.csv includes separate and review outcomes.

## Metric definitions

Precision divides true links by predicted links. Recall divides true links by all true pairs, including eight lost to blocking. F1 is twice true links divided by twice true links plus false links and misses. False match rate divides false links by all 28,440 negative pairs. False non-match rate divides misses by all 240 positive pairs. Graph metrics count all pairs sharing a component. Review rate divides queued pairs by candidates. Incorrect merge rate divides multi-record masters containing more than one true person by all multi-record masters. Empty denominators display a dash. Rates are percentages.

Threshold scenarios vary the upper cutoff in increments of five percentage points before graph enforcement. At 0.90 there are 289 reviews before the source constraint and 337 afterward. Threshold comparisons are descriptive sensitivity checks, not validation of an optimal cutoff. Investigate misses by stage before accepting the workload. An operational evaluation would require independent samples, subgroup checks and human agreement measurement.

## Engineering checks

Run the README commands first. Use python -m pip install playwright and python -m playwright install chromium before python smoke.py. Add --capture to refresh the screenshot. The browser suite covers 16 views at two widths, review, replay, threshold changes, filtered export and all complete downloads.

For the local service install fastapi and uvicorn and run python -m uvicorn api:app --host 127.0.0.1. Try /docs, /records/R1173 or /reports/benchmark. The API reads the generated SQLite database in read-only mode.

For replica checks set CATALOG_DEMO_PASSWORD to a disposable alphanumeric password and run docker compose up --build --exit-code-from verify. Remove disposable resources with docker compose down -v. PostgreSQL uses temporary tables and exposes no host port. Splink independently counts blocked candidates using DuckDB. The probabilistic estimator is implemented separately in identity.py. The replica job also checks every API record lookup, compares the Parquet crosswalk and reruns sql/reconcile.sql in PostgreSQL.

Pushes and pull requests trigger validation. Publishing requires the main branch and passing Linux, Windows and container jobs. Only docs/ is published. python online.py compares every live artifact byte for byte against the matching release. After local regeneration the Excel archive may have different packaging metadata. Use verify.py for cell comparisons or the original release for byte comparisons. Restore a known good Git revision to roll back the entire site.
