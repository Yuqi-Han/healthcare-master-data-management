# V2 operating and research guide

## Data and experimental protocol

experiment.py generates 2,500 two-person households. Each person has four observations drawn from enrollment, clinic, claims, pharmacy, laboratory and migration. Sources may repeat. Scenarios include twins, shared contact details, date changes, missing names, Unicode names, nicknames, reversed names, swapped fields, moved zones, changed surnames, historical duplicates, conflicting member identifiers and contact updates. The generator embeds assumptions about errors and cannot establish effectiveness in an operational population.

Separate random streams drive household splitting, source noise and follow-up. Train, validation and test contain 70%, 20% and 10% of households. Seed 712 is primary. Seeds 713–716 repeat the logistic and graph experiment. Intervals are approximate t intervals for five seed means. They do not express uncertainty about real populations. cohorts.csv slices errors by source and simulated recency. A pair can appear in multiple slices. These are diagnostics, not independent prospective trials.

The V1 regression uses the original assignment rule which concentrated shared phones in test. V2 does not reuse that rule. The synthetic membership key and follow-up reference are noisy functions of the generator identity, so the study favors identifier agreement. Truth and follow-up fields are excluded from scoring inputs. Truth trains supervised models and evaluates predictions. It selects one known error for the rollback lesson.

## Matching and units

An inverted index unions exact nonblank phone, date, surname and member buckets. It retains 2,991 of 3,000 true pairs among 6,910 candidates out of 1,999,000 possible test pairs. Dense buckets can still be quadratic. Names use Unicode normalization. Date parsing is restricted to the generated formats.

Exact requires both names and birth date. Edit and Jaro use normalized Levenshtein and Jaro-Winkler on combined names at 0.90 and 0.95. The legacy odds estimator uses five smoothed agreement flags and assumes independence. Splink uses explicit synthetic agreement probabilities and a fixed prior. The random forest, gradient boosting and logistic model use seven features. The ensemble averages their scores. Fixed probability cutoffs are 0.90 except the logistic cutoff chosen on validation using loss 20 per false link, 4 per missed automatic separation and 1 per review. The scenario slider shows pair decisions before graph checks. Calibration bins group predicted probabilities by tenths. Coefficients represent log odds, not causal effects.

Edges require corroboration and are processed in score order. Strict forbids repeated sources. Permissive allows them. Conditional checks name and source conflict against member agreement or exact evidence and defers conflicting populated member keys. Scores below 0.35 separate. NetworkX computes connected components. Graph metrics include all within-component pairs. Pair recall includes blocking misses. False match rate divides false links by all negative pairs. Review share divides queue size by candidates. Wrong merge rate divides mixed masters by multi-record masters. Complete identity means exactly one pure component containing every observation. B-cubed averages intersection shares per record. ARI measures adjusted partition agreement. All rates except ARI and model scores are percentages.

## Review and master data

Review proceeds in order of distance from 0.5. A noisy supplemental reference agrees, conflicts or is missing. Agreement plus corroboration proposes a merge. A conflict within the resulting group reopens the case without committing the merge. Disagreement rejects it. Remaining cases escalate. Case times, 12/24-hour windows, six minutes per review and $45/hour are assumptions. Every case has a timeline. The incident replay bypasses guards to show the effect of one wrong edge. Removing it must restore the exact original graph.

Source trust, verification, day recency, completeness and consistency carry 30/25/20/15/10 percent. A blank cannot override a known value. Each selected value preserves its donor. Within a review batch, an existing key survives a merge and prior assignments remain in lineage.csv. Keys are scoped to the generated study. An unrelated fresh build has no external identity registry.

For local decisions run python review.py Q0001 Merge followed by python review.py Q0001 Undo. Reject and Defer are also supported. The latest choice per case is replayed from baseline. work/review.db stores the event sequence and historical master, crosswalk and donor projections. This local sandbox allows overrides. The browser preview only models one choice at a time. Neither route changes published reports.

## Privacy and exchange

privacy.csv uses the original candidates with a separate four-of-six agreement test. Hiding fields removes evidence. Minimal keeps only three fields, so every pair falls below the rule. Equality tokens are local dictionary labels with no security guarantee. In the release fixture names are suppressed, birth is reduced to year and contact and membership are replaced by labels. A deliberately restored name triggers HOLD. The control compares corresponding cells, not free text or other rows. RELEASED applies only to the corrected synthetic extract. All portfolio inputs, labels and reports remain public and synthetic.

exchange.py exports and reads a FHIR R4B collection, checks model structure and in-bundle references, and reconciles the source IDs to the sample master. The illustrative four-record cluster is selected using synthetic truth to exclude known mixed groups. Model validation does not establish profile conformance or clinical suitability. No EHR connection is made.

## Reproduction and operations

Use the README commands first. For measurements run python operations.py --people 5000. Other sizes are 500, 20000 and 50000. performance.csv preserves single local runs. Loading uses all rows in memory-backed SQLite. Indexed lookup is average milliseconds. The 50-row increment is separate. Blocking measures the test subset and Python allocations only. The largest test covers loading 200,000 rows and blocking 20,000, not full model fitting. Batch tests check stale events, partial failure rollback, replay safety and incremental updates.

Install fastapi and uvicorn for python -m uvicorn api:app --host 127.0.0.1 and open /docs. The local API uses read-only SQLite. Docker Compose adds PostgreSQL temporary-table reconciliation, Splink blocking parity, crosswalk Parquet validation and API checks. Set CATALOG_DEMO_PASSWORD to a disposable alphanumeric value and run docker compose up --build --exit-code-from verify. Use docker compose down -v to discard the demo.

Install playwright and run python -m playwright install chromium then python smoke.py for two-width browser checks and download verification. GitHub Actions gates publishing on Windows, Ubuntu and container tests. Only docs/ is published. python online.py compares the original release bytes. After rebuilding locally use verify.py to compare Excel cells since workbook archives can differ. To roll back the public site restore a known Git revision and rerun the checks.
