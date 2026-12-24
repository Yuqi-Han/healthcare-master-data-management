"""BI source reconciliation and incremental replay."""

from operations import batch_check
from collections import defaultdict


def reports(d, data):
    data["batches"] = batch_check(data["normalized"])
    rows = []
    for a in ["Enrollment", "Clinic", "Claims", "Pharmacy", "Laboratory", "Migration"]:
        ids = {r["record"] for r in data["normalized"] if r["source"] == a}
        x = [r for r in data["crosswalk"] if r["record"] in ids]
        y = [r for r in data["after_crosswalk"] if r["record"] in ids]
        z = [r for r in data["queue"] if r["left_id"] in ids]
        rows.append(
            dict(
                source=a,
                records=len(x),
                before_distinct=len({r["mpi"] for r in x}),
                after_distinct=len({r["mpi"] for r in y}),
                cases=len(z),
                breaches=sum(r["breached"] for r in z),
                closed=sum(r["status"] == "Closed" for r in z),
            )
        )
    assert sum(r["cases"] for r in rows) == len(data["queue"])
    data["bi"] = rows
    data["performance"] = []
    import csv
    from pathlib import Path

    with Path(__file__).with_name("performance.csv").open() as f:
        data["performance"] = list(csv.DictReader(f))
    data["cohorts"] = []
    for attr in ["source", "day"]:
        for value in (
            sorted({r["source"] for r in data["normalized"]})
            if attr == "source"
            else ["Earlier", "Recent"]
        ):
            ids = {
                r["record"]
                for r in data["normalized"]
                if (
                    r["source"]
                    if attr == "source"
                    else "Earlier" if r["day"] < 180 else "Recent"
                )
                == value
            }
            relevant = [
                r for r in data["errors"] if r["left_id"] in ids or r["right_id"] in ids
            ]
            data["cohorts"].append(
                dict(
                    grouping=attr,
                    cohort=value,
                    records=len(ids),
                    misses=sum(r["problem"] == "Missed link" for r in relevant),
                    false_links=sum(r["problem"] == "False merge" for r in relevant),
                )
            )
    return data
