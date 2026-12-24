"""Evaluation and release controls for generated records only."""

from stewardship import *
from exchange import bundle, read_bundle
from identity import replay
from contextlib import closing


def protect(rows, mode):
    sorted_values = {
        f: {x: i for i, x in enumerate(sorted({r[f] for r in rows.values()}))}
        for f in ["phone", "member"]
    }
    out = {}
    for k, r in rows.items():
        x = r.copy()
        if mode in ("Hide names", "Minimal"):
            x.update(given="", family="")
        if mode == "Year only":
            x["birth"] = r["birth"][:4]
        if mode == "Minimal":
            x.update(phone="", zone="")
        if mode == "Tokens":
            for f in ["phone", "member"]:
                x[f] = "" if not r[f] else f[:1] + str(sorted_values[f][r[f]])
        out[k] = x
    return out


def privacy(d):
    records = d["records"]
    labels = d["labels"]
    results = []
    for mode in ["Baseline", "Hide names", "Year only", "Tokens", "Minimal"]:
        data = protect(records, mode)
        hits = fp = 0
        for p in d["test"]:
            a, b = [data[p[k]] for k in ("left_id", "right_id")]
            agreements = sum(same(a[f], b[f]) for f in FIELDS + ["member"])
            if agreements >= 4:
                hits += p["actual"]
                fp += 1 - p["actual"]
        results.append(
            dict(
                mode=mode,
                links=hits + fp,
                precision=rate(hits, hits + fp),
                recall=rate(hits, len(positive(labels))),
                raw_cells=sum(
                    bool(r[f]) and r[f] == records[k][f]
                    for k, r in data.items()
                    for f in FIELDS + ["member"]
                ),
            )
        )
    return results


def scan(records, out):
    return sum(
        bool(records[k][f]) and records[k][f] == r[f]
        for k, r in out.items()
        for f in ["given", "family", "phone", "member", "birth"]
    )


def checks(d, data):
    records = d["records"]
    test = protect(records, "Tokens")
    for x in test.values():
        x.update(given="", family="", birth=x["birth"][:4])
    k = next(k for k, r in records.items() if r["given"])
    test[k]["given"] = records[k]["given"]
    checks = []
    for stage in ["Incident", "Remediated"]:
        if stage == "Remediated":
            test[k]["given"] = ""
        ids = [r["record"] for r in data["crosswalk"]]
        keys = {r["mpi"] for r in data["golden"]}
        failures = {
            "Residual raw cells": scan(records, test),
            "Source reconciliation": len(set(ids) ^ set(records)),
            "Crosswalk duplicates": len(ids) - len(set(ids)),
            "Orphan masters": sum(r["mpi"] not in keys for r in data["crosswalk"]),
            "Incomplete identifiers": sum(not r["record"] for r in records.values()),
            "Invalid dates": sum(len(r["birth"]) != 8 for r in records.values()),
            "Mixed synthetic identities": sum(r["mixed"] for r in data["golden"]),
            "Old contacts": sum(r["day"] < 30 for r in records.values()),
            "External signoff": None,
        }
        for name, n in failures.items():
            status = (
                "Not evaluated"
                if n is None
                else (
                    "Pass"
                    if not n
                    else (
                        "Warning"
                        if name in ("Old contacts", "Mixed synthetic identities")
                        else "Fail"
                    )
                )
            )
            checks.append(
                dict(
                    stage=stage,
                    control=name,
                    findings=n if n is not None else "",
                    status=status,
                )
            )
        checks.append(
            dict(
                stage=stage,
                control="Synthetic extract",
                findings="",
                status=(
                    "HOLD"
                    if any(
                        x["stage"] == stage and x["status"] == "Fail" for x in checks
                    )
                    else "RELEASED"
                ),
            )
        )
    return checks


def assemble(d, seeds, legacy):
    records = d["records"]
    t = d["labels"]
    pairs = d["test"]
    n = len(positive(t))
    total = math.comb(len(records), 2)
    result = workflow(d)

    def score(name, fn):
        return metrics(name, pairs, n, total, fn)

    methods = [
        score(k, lambda p: p[k] >= v)
        for k, v in [
            ("exact", 1),
            ("edit", 0.90),
            ("jaro", 0.95),
            ("probabilistic", 0.9),
            ("logistic", d["cut"]),
            ("forest", 0.9),
            ("boost", 0.9),
            ("ensemble", 0.9),
            ("splink", 0.9),
        ]
    ]
    methods.append(score("Guarded links", lambda p: p["decision"] == "Link"))
    m = {r["record"]: r["mpi"] for r in result["crosswalk"]}
    pred = positive(m)
    actual = positive(t)
    methods.append(
        metrics(
            "Graph closure",
            [dict(actual=int(k in actual)) for k in sorted(pred)],
            n,
            total,
            lambda p: True,
        )
    )
    for r in methods:
        r["false_match_pct"] = round(100 * r["fp"] / (total - n), 7)
    errors = []
    index = {(p["left_id"], p["right_id"]): p for p in pairs}
    for a, b in sorted(pred ^ actual):
        errors.append(
            dict(
                left_id=a,
                right_id=b,
                problem="False merge" if (a, b) in pred else "Missed link",
                stage=index[a, b]["decision"] if (a, b) in index else "Blocking",
            )
        )
    thresholds = []
    for u in range(50, 101, 5):
        item = score(str(u), lambda p: decide(p, u / 100) == "Link")
        count = sum(decide(p, u / 100) == "Review" for p in pairs)
        item.update(review=count, review_pct=rate(count, len(pairs)))
        thresholds.append(item)
    raw = [r for r in d["raw"] if r["split"] == "Test"]
    quality = []
    for src in FEEDS:
        subset = [r for r in raw if r["source"] == src]
        for field in FIELDS + ["member"]:
            quality.append(
                dict(
                    source=src,
                    attribute=field,
                    records=len(subset),
                    missing=sum(not r[field] for r in subset),
                    standardized=sum(
                        r[field] != records[r["record"]][field] for r in subset
                    ),
                )
            )
    sample = next(
        p
        for p in result["queue"]
        if t[p["left_id"]] != t[p["right_id"]] and m[p["left_id"]] != m[p["right_id"]]
    )
    trace = replay(d["g"], sample["left_id"], sample["right_id"])
    intervals = []
    for metric in [
        "precision",
        "recall",
        "complete_pct",
        "review_pct",
        "blocking_recall",
    ]:
        values = [s[metric] for s in seeds]
        mean = statistics.mean(values)
        err = 2.776 * statistics.stdev(values) / math.sqrt(len(values))
        intervals.append(
            dict(
                metric=metric,
                mean=round(mean, 3),
                low=round(mean - err, 3),
                high=round(mean + err, 3),
            )
        )
    cal = []
    for i in range(10):
        bucket = [p for p in pairs if min(9, int(10 * p["logistic"])) == i]
        if bucket:
            cal.append(
                dict(
                    bin=i,
                    records=len(bucket),
                    estimate=round(
                        100 * statistics.mean(x["logistic"] for x in bucket), 3
                    ),
                    observed=rate(sum(x["actual"] for x in bucket), len(bucket)),
                )
            )
    stats = dict(
        test_records=len(records),
        identities=len(set(t.values())),
        all_pairs=total,
        positive_pairs=n,
        candidates=len(pairs),
        retained=sum(x["actual"] for x in pairs),
        **d["report"]
    )
    data = dict(
        summary=[stats],
        benchmark=methods,
        thresholds=thresholds,
        quality=quality,
        weights=d["weights"],
        inputs=raw,
        normalized=list(records.values()),
        pairs=pairs,
        audit=d["events"],
        replay=trace,
        errors=errors,
        truth=[dict(record=k, synthetic_person="SIM" + str(v)) for k, v in t.items()],
        **result,
        policies=d["policies"],
        splits=d["splits"],
        seeds=seeds,
        intervals=intervals,
        tuning=d["costs"],
        calibration=cal,
        privacy=privacy(d),
        legacy=legacy
    )
    data["controls"] = checks(d, data)
    data["exchange"] = read_bundle(bundle(data))
    assert all(m[x["record"]] == x["mpi"] for x in data["exchange"])
    data["operations"] = [
        dict(
            stage="Before" if not x["processed"] else "After " + str(x["processed"]),
            backlog=len(result["queue"])
            - sum(r["status"] == "Closed" for r in result["queue"][: x["processed"]]),
            breaches=sum(r["breached"] for r in result["queue"][: x["processed"]]),
            hours=round(x["processed"] * 6 / 60, 1),
            cost_usd=round(x["processed"] * 6 / 60 * 45, 2),
        )
        for x in result["progress"]
    ]
    data["lineage"] = [
        dict(
            record=r["record"],
            original=r["mpi"],
            current=u["mpi"],
            status="Retired link" if r["mpi"] != u["mpi"] else "Retained",
        )
        for r, u in zip(result["crosswalk"], result["after_crosswalk"])
    ]
    return data
