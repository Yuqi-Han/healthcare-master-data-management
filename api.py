"""Optional local API. No identity mutation routes."""

from fastapi import FastAPI, HTTPException
from pipeline import DB
from contextlib import closing
import sqlite3

app = FastAPI(title="Synthetic MPI")


def query(sql, args=()):
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)) as c:
        c.row_factory = sqlite3.Row
        return [dict(r) for r in c.execute(sql, args)]


@app.get("/masters/{mpi}")
def master(mpi: str):
    rows = query("select * from golden where mpi=?", (mpi,))
    if not rows:
        raise HTTPException(404, "Unknown master")
    return dict(
        golden=rows[0],
        crosswalk=query("select * from crosswalk where mpi=?", (mpi,)),
        fields=query("select * from survivorship where mpi=?", (mpi,)),
    )


@app.get("/records/{record}")
def record(record: str):
    rows = query("select mpi from crosswalk where record=?", (record,))
    if not rows:
        raise HTTPException(404, "Unknown record")
    return master(rows[0]["mpi"])


@app.get("/reports/{topic}")
def report(topic: str):
    if (
        topic
        not in "summary operations progress policies controls privacy seeds bi exchange benchmark thresholds errors queue audit replay quality".split()
    ):
        raise HTTPException(404, "Unknown report")
    return query('select * from "' + topic + '"')
