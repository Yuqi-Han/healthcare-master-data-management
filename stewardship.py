"""Synthetic stewardship, replayable source events and versioned masters."""

from experiment import *
import sqlite3, json


def ingest(db, batch):
    db.execute(
        "create table if not exists source(record text primary key,day integer,payload text)"
    )
    with db:
        for r in batch:
            if not r["record"] or type(r["day"]) != int:
                raise ValueError("Invalid source event")
            db.execute(
                "insert into source values (?,?,?) on conflict(record) do update set payload=excluded.payload, day=excluded.day where excluded.day>source.day",
                (r["record"], r["day"], json.dumps(r, sort_keys=True)),
            )


class Registry:
    def __init__(self):
        self.next = 0
        self.members = {}
        self.archive = []

    def assign(self, g, version):
        prior = self.members.copy()
        used = set()
        result = {}
        for ids in sorted(groups(g), key=lambda ids: (-len(ids), ids)):
            existing = sorted({prior[x] for x in ids if x in prior} - used)
            if existing:
                key = existing[0]
            else:
                self.next += 1
                key = f"MPI-{self.next:05}"
            used.add(key)
            for x in ids:
                if x in prior and prior[x] != key:
                    self.archive.append(
                        dict(
                            record=x, previous=prior[x], current=key, effective=version
                        )
                    )
                result[x] = key
        self.members = result
        return result.copy()


def canonical(mapping, records):
    gold = []
    history = []
    for key, ids in sorted(grouped(mapping).items()):
        row = dict(mpi=key, size=len(ids))
        for field in FIELDS + ["member"]:
            counts = Counter(records[x][field] for x in ids if records[x][field])

            def priority(x):
                r = records[x]
                fav = "Clinic" if field in ("zone", "phone") else "Enrollment"
                return round(
                    0.30 * (1 if r["source"] == fav else 0.6)
                    + 0.25 * r["verified"]
                    + 0.2 * r["day"] / 364
                    + 0.15 * sum(bool(r[f]) for f in FIELDS) / 5
                    + 0.1 * counts[r[field]] / len(ids),
                    5,
                )

            choices = [x for x in ids if records[x][field]]
            donor = min(choices, key=lambda x: (-priority(x), x)) if choices else ""
            value = records[donor][field] if donor else ""
            row[field] = value
            history.append(
                dict(
                    mpi=key,
                    attribute=field,
                    value=value,
                    donor=donor,
                    conflict=int(len(counts) > 1),
                    support=counts[value],
                    score=priority(donor) if donor else 0,
                )
            )
        gold.append(row)
    return gold, history


def snapshot(g, reg, records, t, version):
    cross = reg.assign(g, version)
    gold, hist = canonical(cross, records)
    for r, ids in zip(gold, [v for k, v in sorted(grouped(cross).items())]):
        r["mixed"] = int(len({t[x] for x in ids}) > 1)
    return (
        gold,
        [
            dict(record=k, source=records[k]["source"], mpi=v)
            for k, v in sorted(cross.items())
        ],
        hist,
    )


def apply_review(graph, records, x, y, choice):
    copy = graph.copy()
    if choice == "Merge":
        copy.add_edge(x, y)
    elif choice not in ("Reject", "Defer"):
        raise ValueError("Unknown action")
    return copy


def workflow(d):
    records, t, g = d["records"], d["labels"], d["g"]
    reg = Registry()
    gold, cross, hist = snapshot(g, reg, records, t, "V1")
    queue = sorted(
        [p for p in d["test"] if p["decision"] == "Review"],
        key=lambda x: (abs(x["logistic"] - 0.5), x["left_id"]),
    )
    cases = []
    out = []
    timeline = []
    active = g.copy()
    for i, p in enumerate(queue, 1):
        a, b = p["left_id"], p["right_id"]
        x, y = records[a], records[b]
        ca, cb = d["confirmation"][a], d["confirmation"][b]
        approve = same(ca, cb) and (p["dob"] or p["membership"] or p["contact"])
        choice = "Merge" if approve else "Reject" if ca and cb and ca != cb else "Defer"
        sla = 12 if p["reason"] != "Needs corroboration" else 24
        hours = (7 * i) % 31 + 1
        case = f"Q{i:04}"
        status = "Escalated" if choice == "Defer" else "Closed"
        if approve:
            ids = nx.node_connected_component(active, a) | nx.node_connected_component(
                active, b
            )
            if len({d["confirmation"][k] for k in ids if d["confirmation"][k]}) > 1:
                status = "Reopened"
            else:
                active.add_edge(a, b)
        cases.append(
            dict(
                case_id=case,
                left_id=a,
                right_id=b,
                score=p["logistic"],
                reason=p["reason"],
                owner="Senior steward" if status != "Closed" else "Identity steward",
                outcome=choice,
                status=status,
                followup=(
                    "Missing"
                    if not ca or not cb
                    else "Agree" if ca == cb else "Conflict"
                ),
                sla_hours=sla,
                elapsed=hours,
                breached=int(hours > sla),
                priority="High" if sla == 12 else "Normal",
            )
        )
        for event in ["Assigned", choice, status]:
            timeline.append(dict(case_id=case, event=event, sequence=len(timeline) + 1))
        if i in (50, 100, len(queue)):
            out.append(dict(processed=i, **graph_stats(active, t)))
    after, cross2, hist2 = snapshot(active, reg, records, t, "V2")
    return dict(
        golden=gold,
        crosswalk=cross,
        survivorship=hist,
        queue=cases,
        case_events=timeline,
        progress=[dict(processed=0, **graph_stats(g, t))] + out,
        after_masters=after,
        after_crosswalk=cross2,
        after_donors=hist2,
        changes=reg.archive
        or [dict(record="None", previous="None", current="None", effective="V2")],
    )
