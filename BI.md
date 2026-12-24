# Identity operations scorecard

Use the UTF-8 files under docs or the links in the dashboard. All inputs are synthetic.

## Power BI Desktop

Paste PowerQuery.pq into the Advanced Editor of a blank query named Scorecard. For offline use, import docs/bi.csv as Scorecard instead and set numeric fields to whole numbers. Import crosswalk.csv as Before and after_crosswalk.csv as AfterReview. Use Scorecard[source] on the one side of two single-direction relationships to the corresponding source columns. Create the individual measures in Measures.dax. Format the two rates as percentages.

## Tableau

Connect to docs/bi.csv. Add the first three expressions in Tableau.txt. Use source on Rows, SUM(cases) on Columns and SLA Breach Rate on Color. Add Closed and Open Cases to Tooltip. Create two independent master count sheets with the corresponding CSV files. Use source as a filter. Avoid a physical join between the two crosswalks.

## Reconciliation

At all sources expect 2,000 rows, 459 cases, 362 closed, 97 unresolved, 115 breaches, 628 baseline distinct masters and 540 reviewed distinct masters. Each case is assigned to the left source once. The two distinct counts are non-additive. Compare against operations.csv, progress.csv and the BI view. The queries and formulas are import materials. Desktop rendering has not been tested.
