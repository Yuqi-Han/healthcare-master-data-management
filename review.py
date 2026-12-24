"""Local, isolated scenario. Append decisions and recompute the master projection."""

from pipeline import DB
from stewardship import *
from contextlib import closing
import argparse


def review(case, choice):
    if choice not in ("Merge", "Reject", "Defer", "Undo"):
        raise ValueError(choice)
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)) as src, closing(
        sqlite3.connect(DB.with_name("review.db"))
    ) as dst:
        src.row_factory = sqlite3.Row
        records = {
            r["record"]: dict(r) for r in src.execute("select * from normalized")
        }
        t = dict((r[0], r[1]) for r in src.execute("select * from truth"))
        baseline = dict(src.execute("select record,mpi from crosswalk").fetchall())
        graph = nx.Graph()
        graph.add_nodes_from(records)
        graph.add_edges_from(
            [tuple(r) for r in src.execute("select left_id,right_id from audit")]
        )
        cases = {
            r["case_id"]: (r["left_id"], r["right_id"])
            for r in src.execute("select * from queue")
        }
        if case not in cases:
            raise ValueError("Unknown case")
        with dst:
            dst.execute("create table if not exists actions(case_id text, choice text)")
            dst.execute("insert into actions values(?,?)", (case, choice))
            history = dst.execute("select * from actions order by rowid").fetchall()
            for c, action in dict(history).items():
                if action == "Merge":
                    graph.add_edge(*cases[c])
            reg = Registry()
            reg.members = baseline
            reg.next = len(set(baseline.values()))
            masters, links, fields = snapshot(graph, reg, records, t, len(history))
            dst.execute(
                "create table if not exists versions(version integer primary key, projection text)"
            )
            dst.execute(
                "insert into versions values(?,?)",
                (len(history), json.dumps([masters, links, fields])),
            )
            return graph_stats(graph, t)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case")
    parser.add_argument("choice", choices=["Merge", "Reject", "Defer", "Undo"])
    args = parser.parse_args()
    print(review(args.case, args.choice))
