"""Local generated batches and standalone benchmark. No external data connections."""

import argparse, time, tracemalloc, sqlite3, json
from pathlib import Path
from stewardship import generate_v2, ingest, standardize, blocked
from contextlib import closing


def batch_check(rows):
    with closing(sqlite3.connect(":memory:")) as db:
        ingest(db, rows)
        late = dict(rows[0], day=-1)
        ingest(db, [late])
        assert (
            json.loads(
                db.execute(
                    "select payload from source where record=?", (late["record"],)
                ).fetchone()[0]
            )
            == rows[0]
        )
        try:
            ingest(db, [dict(rows[0], day=1001), dict(rows[1], record="")])
        except ValueError:
            pass
        else:
            raise AssertionError("Bad event accepted")
        assert db.execute("select max(day) from source").fetchone()[0] < 1001
        upd = [dict(r, day=500) for r in rows[:50]]
        ingest(db, upd)
        before = db.total_changes
        ingest(db, upd)
        assert before == db.total_changes
        assert db.execute("select count(*) from source").fetchone()[0] == len(rows)
        return [
            dict(batch=k, records=n, check_name=c)
            for k, n, c in [
                ("Initial", len(rows), "Reconcile"),
                ("Late", 1, "Ignore stale event"),
                ("Invalid", 2, "Roll back batch"),
                ("Update", 50, "Advance watermark"),
                ("Retry", 0, "No changes"),
            ]
        ]


def measure(n):
    rows, _, _, _ = generate_v2(n=n)
    start = time.perf_counter()
    with closing(sqlite3.connect(":memory:")) as db:
        ingest(db, rows)
        load = time.perf_counter() - start
        start = time.perf_counter()
        ingest(db, [dict(r, day=500) for r in rows[:50]])
        inc = time.perf_counter() - start
        start = time.perf_counter()
        for r in rows[:500]:
            db.execute("select * from source where record=?", (r["record"],)).fetchone()
        lookup = (time.perf_counter() - start) * 2
    records = [standardize(r) for r in rows if r["split"] == "Test"]
    tracemalloc.start()
    start = time.perf_counter()
    pairs = blocked(records)
    seconds = time.perf_counter() - start
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(
        rows=len(rows),
        test_rows=len(records),
        candidate_pairs=len(pairs),
        block_seconds=round(seconds, 4),
        python_peak_mb=round(peak / 1e6, 2),
        load_seconds=round(load, 4),
        increment_50_ms=round(inc * 1000, 2),
        lookup_ms=round(lookup, 5),
        rows_sec=int(len(rows) / load),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--people", type=int, choices=[500, 5000, 20000, 50000], default=5000
    )
    print(json.dumps(measure(p.parse_args().people)))
