from identity import *
from pathlib import Path
import sqlite3, json, csv, xlsxwriter
from contextlib import closing

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "docs"
DB = ROOT / "work" / "identity.db"
SQL = (ROOT / "sql/reconcile.sql").read_text()


def legacy_study():
    raw, t = generate()
    train, test = [
        [standard(r) for r in raw if r["split"] == s] for s in ["Train", "Test"]
    ]
    pairs, n = candidates(test, t)
    training, _ = candidates(train, t)
    weights = fit(training, pairs)
    records = {r["record"]: r for r in test}
    g, events = partition(records, pairs)
    gold, cross, history, member = masters(g, records, t)
    total = math.comb(len(test), 2)

    def measure(name, fn):
        return metrics(name, pairs, n, total, fn)

    scores = [
        measure(k, lambda p: p[k] >= v)
        for k, v in [
            ("exact", 1),
            ("edit", 0.9),
            ("jaro", 0.95),
            ("probabilistic", 0.9),
            ("logistic", 0.9),
        ]
    ]
    scores.append(measure("Guarded links", lambda p: p["decision"] == "Link"))
    same_cluster = [
        dict(actual=int(t[a] == t[b]))
        for a, b in combinations(records, 2)
        if member[a] == member[b]
    ]
    scores.append(metrics("Graph closure", same_cluster, n, total, lambda p: True))
    queue = sorted(
        [x for x in pairs if x["decision"] == "Review"],
        key=lambda p: abs(p["logistic"] - 0.5),
    )
    cases = [
        dict(
            case_id=f"Q{i:04}",
            left_id=p["left_id"],
            right_id=p["right_id"],
            score=p["logistic"],
            reason=p["reason"],
            owner="Identity steward",
            outcome="Open",
            within_cluster=int(member[p["left_id"]] == member[p["right_id"]]),
        )
        for i, p in enumerate(queue, 1)
    ]
    sample = next(
        p
        for p in queue
        if not p["actual"] and member[p["left_id"]] != member[p["right_id"]]
    )
    trace = replay(g, sample["left_id"], sample["right_id"])
    thresholds = []
    for i in range(50, 101, 5):
        item = measure(str(i), lambda p: decide(p, i / 100) == "Link")
        count = sum(decide(p, i / 100) == "Review" for p in pairs)
        item.update(review=count, review_pct=rate(count, len(pairs)))
        thresholds.append(item)
    errors = []
    index = {(p["left_id"], p["right_id"]): p for p in pairs}
    for a, b in combinations(records, 2):
        if (member[a] == member[b]) != (t[a] == t[b]):
            p = index.get((a, b))
            errors.append(
                dict(
                    left_id=a,
                    right_id=b,
                    problem="False merge" if t[a] != t[b] else "Missed link",
                    stage=p["decision"] if p else "Blocking",
                )
            )
    stats = [
        dict(
            test_records=len(test),
            identities=len(set(t[x] for x in records)),
            all_pairs=total,
            positive_pairs=n,
            candidates=len(pairs),
            retained=sum(x["actual"] for x in pairs),
            masters=len(gold),
            review=len(queue),
            review_pct=rate(len(queue), len(pairs)),
            wrong_merge_pct=rate(
                sum(x["mixed"] for x in gold), sum(x["size"] > 1 for x in gold)
            ),
        )
    ]
    quality = []
    for src in SOURCES:
        for field in FIELDS:
            subset = [r for r in raw if r["source"] == src and r["split"] == "Test"]
            quality.append(
                dict(
                    source=src,
                    attribute=field,
                    records=len(subset),
                    missing=sum(not r[field] for r in subset),
                    standardized=sum(r[field] != standard(r)[field] for r in subset),
                )
            )
    return dict(
        summary=stats,
        benchmark=scores,
        thresholds=thresholds,
        quality=quality,
        weights=weights,
        inputs=[r for r in raw if r["split"] == "Test"],
        normalized=test,
        pairs=pairs,
        queue=cases,
        golden=gold,
        crosswalk=cross,
        survivorship=history,
        audit=events,
        replay=trace,
        errors=errors,
        truth=[dict(record=x, synthetic_person="SIM" + str(t[x])) for x in records],
    )


def study():
    from experiment import run
    from assurance import assemble
    from bridge import reports

    d = run(full=True)
    seeds = [d["report"]] + [run(seed=i) for i in range(713, 717)]
    return reports(d, assemble(d, seeds, legacy_study()["benchmark"]))


def save(db, data):
    for table, rows in data.items():
        columns = ",".join(
            '"'
            + k
            + '" '
            + ("INTEGER" if type(v) == int else "REAL" if type(v) == float else "TEXT")
            for k, v in rows[0].items()
        )
        db.execute(f'create table "{table}" ({columns})')
        db.executemany(
            f'insert into "{table}" values (' + ",".join("?" for _ in rows[0]) + ")",
            [tuple(r.values()) for r in rows],
        )
    db.execute("create unique index by_record on crosswalk(record)")
    db.execute("create unique index by_master on golden(mpi)")
    if 'bi' in data:
        assert db.execute((ROOT/'sql/bi.sql').read_text()).fetchall()==db.execute('select source,cases,breaches,closed from bi order by source').fetchall()
    cursor = db.execute(SQL)
    data["reconciliation"] = [
        dict(zip([d[0] for d in cursor.description], r)) for r in cursor
    ]
    db.commit()


def render(data, path):
    path.mkdir(exist_ok=True)
    with xlsxwriter.Workbook(
        path / "identity.xlsx", {"strings_to_formulas": False, "strings_to_urls": False}
    ) as book:
        fmt = book.add_format(
            {
                "bold": True,
                "font_size": 14,
                "font_color": "white",
                "bg_color": "#163552",
                "valign": "vcenter",
            }
        )
        idx = book.add_worksheet("Index")
        idx.set_column(0, 1, 28)
        idx.write_row(0, 0, ["Identity lab", "Rows"], fmt)
        for i, (k, rows) in enumerate(data.items(), 1):
            with (path / (k + ".csv")).open("w", encoding="utf8", newline="") as f:
                writer = csv.DictWriter(
                    f, fieldnames=list(rows[0]), lineterminator="\n"
                )
                writer.writeheader()
                writer.writerows(rows)
            idx.write_url(i, 0, "internal:" + k + "!A1", string=k)
            idx.write(i, 1, len(rows))
            s = book.add_worksheet(k)
            s.merge_range(
                0, 0, 0, len(rows[0]) - 1, "SYNTHETIC    /    " + k.upper(), fmt
            )
            s.set_row(0, 32)
            s.freeze_panes(3, 1)
            s.add_table(
                2,
                0,
                len(rows) + 2,
                len(rows[0]) - 1,
                {
                    "columns": [{"header": a} for a in rows[0]],
                    "style": "Table Style Medium 2",
                },
            )
            for j, a in enumerate(rows[0]):
                s.set_column(
                    j, j, max([18, len(a) + 3] + [len(str(r[a])) + 2 for r in rows])
                )
            for j, r in enumerate(rows, 3):
                s.write_row(j, 0, list(r.values()))
    from exchange import bundle

    (path / "bundle.json").write_bytes(bundle(data).encode())
    text = (
        (ROOT / "template.html")
        .read_text(encoding="utf8")
        .replace(
            "__DATA__", json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
        )
    )
    (path / "index.html").write_bytes(text.encode())


def build():
    data = study()
    DB.parent.mkdir(exist_ok=True)
    new = DB.with_suffix(".new")
    new.unlink(missing_ok=True)
    with closing(sqlite3.connect(new)) as db:
        save(db, data)
    render(data, SITE)
    new.replace(DB)
    print(data["summary"], data["benchmark"])


if __name__ == "__main__":
    build()
