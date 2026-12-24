"""Independent counting and database parity checks."""

from api import app, query
from fastapi.testclient import TestClient
from pipeline import SQL, DB
from splink import DuckDBAPI
from splink.blocking_analysis import count_comparisons_from_blocking_rule
import pandas as pd
import os, sys, duckdb

if __name__ == "__main__":
    client = TestClient(app)
    for item in query("select * from crosswalk"):
        resp = client.get("/records/" + item["record"])
        assert resp.json()["golden"]["mpi"] == item["mpi"]
    assert client.post("/records/R1000").status_code == 405
    assert client.get("/masters/missing").status_code == 404
    frame = pd.DataFrame(query("select * from normalized"))
    rule = "(l.phone=r.phone and l.phone<>'') or l.birth=r.birth or l.family=r.family or (l.member=r.member and l.member<>'')"
    counts = count_comparisons_from_blocking_rule(
        table_or_tables=[frame],
        blocking_rule=rule,
        link_type="dedupe_only",
        db_api=DuckDBAPI(),
        unique_id_column_name="record",
    )
    print(counts)
    assert counts["number_of_comparisons_to_be_scored_post_filter_conditions"] == len(
        query("select * from pairs")
    )
    dest = DB.with_name("crosswalk.parquet")
    dest.unlink(missing_ok=True)
    warehouse = duckdb.connect()
    warehouse.from_df(pd.DataFrame(query("select * from crosswalk"))).write_parquet(
        str(dest)
    )
    assert warehouse.execute(
        "select record,mpi from read_parquet(?) order by record", [str(dest)]
    ).fetchall() == [
        (r["record"], r["mpi"])
        for r in query("select * from crosswalk order by record")
    ]
    if "--postgres" in sys.argv:
        import psycopg

        with psycopg.connect(os.environ["CATALOG_DSN"]) as pg:
            for tab in ("crosswalk", "golden"):
                rows = query("select * from " + tab)
                cols = ",".join(
                    '"' + k + '" ' + ("integer" if type(x) == int else "text")
                    for k, x in rows[0].items()
                )
                pg.execute(f'create temp table "{tab}"({cols})')
                with pg.cursor().copy(f'copy "{tab}" from stdin') as stream:
                    for r in rows:
                        stream.write_row(tuple(r.values()))
            assert pg.execute(SQL).fetchall() == [tuple(r.values()) for r in query(SQL)]
    print("Replica checks passed")
