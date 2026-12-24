"""Controlled synthetic identity study. Truth stays outside the feature matrix."""

from collections import Counter
from itertools import combinations
import random, re, math
from datetime import date, timedelta
from rapidfuzz.distance import JaroWinkler, Levenshtein
from sklearn.linear_model import LogisticRegression
import networkx as nx

SOURCES = ["Enrollment", "Clinic", "Claims"]
FIELDS = ["given", "family", "birth", "phone", "zone"]
FEATURES = ["jaro", "edit", "dob", "contact", "area", "initial"]


def clean(s):
    return re.sub("[^A-Z0-9]", "", (s or "").upper())


def standard(row):
    return {k: clean(v) if k in FIELDS else v for k, v in row.items()}


def same(a, b):
    return int(bool(a) and a == b)


def generate():
    rng = random.Random(707)
    raw = []
    truth = {}
    keys = list(range(1000, 1720))
    rng.shuffle(keys)
    for h in range(120):
        group = "Test" if h % 3 == 0 else "Train"
        for sibling in range(2):
            person = h * 2 + sibling
            for i, source in enumerate(SOURCES):
                rid = "R" + str(keys.pop())
                given = (
                    "Mira",
                    "Nora",
                    "Ivan",
                    "Toni",
                    "Lena",
                    "Evan",
                    "Oren",
                    "Amir",
                )[h % 8]
                if sibling:
                    given = (
                        given[:-1] + ("e" if h % 4 else "a") if h % 2 else given + "s"
                    )
                family = "Vale" + chr(65 + h % 17) + chr(65 + h // 17)
                birth = date(1970, 1, 1) + timedelta(
                    days=143 * h + (0 if h % 4 == 0 else sibling * 530)
                )
                phone = "DEMO-" + str(7000 + h * 2 + (0 if h % 3 == 0 else sibling))
                zone = "Z" + str(h % 23)
                if i:
                    if rng.random() < 0.22:
                        given = given[0] + given[2] + given[1] + given[3:]
                    if rng.random() < 0.13:
                        family = family[:-1] + "X"
                    if rng.random() < 0.12:
                        birth += timedelta(days=1)
                    if rng.random() < 0.26:
                        phone = ""
                    if rng.random() < 0.12:
                        zone = "Z" + str((h + 1) % 23)
                    if rng.random() < 0.04:
                        given = ""
                if i == 2 and person % 31 == 0:
                    family = "OTHER"
                    phone = ""
                    birth += timedelta(days=42)
                raw.append(
                    dict(
                        record=rid,
                        source=source,
                        split=group,
                        given=" " + given.lower() + " " if i == 1 and given else given,
                        family=family,
                        birth=(
                            birth.isoformat() if i != 1 else birth.strftime("%Y/%m/%d")
                        ),
                        phone=phone,
                        zone=zone,
                    )
                )
                truth[rid] = person
    return sorted(raw, key=lambda r: r["record"]), truth


def block(a, b):
    return (
        same(a["phone"], b["phone"])
        or same(a["birth"], b["birth"])
        or same(a["family"][:5], b["family"][:5])
    )


def features(a, b):
    left, right = [r["given"] + r["family"] for r in (a, b)]
    return [
        round(JaroWinkler.similarity(left, right), 5),
        round(Levenshtein.normalized_similarity(left, right), 5),
        *[same(a[f], b[f]) for f in FIELDS[2:]],
        same(a["given"][:1], b["given"][:1]),
    ]


def candidates(rows, truth):
    pairs = []
    positives = 0
    for a, b in combinations(rows, 2):
        real = int(truth[a["record"]] == truth[b["record"]])
        positives += real
        if block(a, b):
            x = features(a, b)
            pairs.append(
                dict(
                    left_id=a["record"],
                    right_id=b["record"],
                    **dict(zip(FEATURES, x)),
                    exact=int(all(same(a[k], b[k]) for k in FIELDS[:3])),
                    actual=real
                )
            )
    return pairs, positives


def fit(train, test):
    def matrix(rows):
        return [[p[k] for k in FEATURES] for p in rows]

    model = LogisticRegression(
        C=2, max_iter=500, solver="liblinear", random_state=7
    ).fit(matrix(train), [p["actual"] for p in train])

    def flags(p):
        return [p["jaro"] >= 0.95, p["edit"] >= 0.85, p["dob"], p["contact"], p["area"]]

    groups = [[flags(p) for p in train if p["actual"] == j] for j in (0, 1)]
    rates = [[(sum(c) + 1) / (len(g) + 2) for c in zip(*g)] for g in groups]
    for p, score in zip(test, model.predict_proba(matrix(test))[:, 1]):
        odds = len(groups[1]) / len(groups[0])
        for bit, u, m in zip(flags(p), *rates):
            odds *= m / u if bit else (1 - m) / (1 - u)
        p.update(
            probabilistic=round(odds / (1 + odds), 5), logistic=round(float(score), 5)
        )
    return [
        dict(feature=f, coefficient=round(float(v), 5))
        for f, v in zip(
            FEATURES + ["intercept"], [*model.coef_[0], model.intercept_[0]]
        )
    ]


def decide(p, upper=0.90, lower=0.35):
    if not 0 <= lower < upper <= 1:
        raise ValueError("Thresholds")
    score = p["logistic"]
    if score >= upper and p["dob"] and (p["contact"] or p["edit"] >= 0.90):
        return "Link"
    return "Review" if score >= lower else "Separate"


def rate(a, b):
    return round(100 * a / b, 3) if b else None


def metrics(name, rows, n, total, fn):
    y = [p for p in rows if fn(p)]
    tp = sum(p["actual"] for p in y)
    fp = len(y) - tp
    miss = n - tp
    return dict(
        method=name,
        tp=tp,
        fp=fp,
        missed=miss,
        precision=rate(tp, len(y)),
        recall=rate(tp, n),
        f1=rate(2 * tp, 2 * tp + fp + miss),
        false_match_pct=rate(fp, total - n),
        false_nonmatch_pct=rate(miss, n),
    )


def partition(records, pairs):
    g = nx.Graph()
    g.add_nodes_from(records)
    events = []
    for p in sorted(pairs, key=lambda x: (-x["logistic"], x["left_id"], x["right_id"])):
        a, b = p["left_id"], p["right_id"]
        p["decision"] = decide(p)
        p["reason"] = (
            "Below review floor"
            if p["decision"] == "Separate"
            else "Needs corroboration"
        )
        if p["decision"] == "Link":
            union = nx.node_connected_component(g, a) | nx.node_connected_component(
                g, b
            )
            if len({records[x]["source"] for x in union}) != len(union):
                p.update(decision="Review", reason="Source collision")
            else:
                g.add_edge(a, b)
                p["reason"] = "Score and evidence pass"
                events.append(
                    dict(
                        event=len(events) + 1,
                        action="Accept edge",
                        left_id=a,
                        right_id=b,
                        actor="Rule engine",
                        reason=p["reason"],
                    )
                )
    return g, events


def masters(g, records, truth):
    gold = []
    cross = []
    history = []
    membership = {}
    for ids in sorted(sorted(x) for x in nx.connected_components(g)):
        key = "MPI-" + ids[0][1:]
        row = dict(mpi=key, size=len(ids), mixed=int(len({truth[x] for x in ids}) > 1))
        for rid in ids:
            membership[rid] = key
            cross.append(dict(record=rid, source=records[rid]["source"], mpi=key))
        for f in FIELDS:
            order = (
                ["Clinic", "Enrollment", "Claims"]
                if f in ("phone", "zone")
                else SOURCES
            )
            counts = Counter(records[x][f] for x in ids if records[x][f])
            donors = sorted(
                [x for x in ids if records[x][f]],
                key=lambda x: (
                    -counts[records[x][f]],
                    order.index(records[x]["source"]),
                    x,
                ),
            )
            donor = donors[0] if donors else ""
            row[f] = records[donor][f] if donor else ""
            history.append(
                dict(
                    mpi=key,
                    attribute=f,
                    value=row[f],
                    donor=donor,
                    conflict=int(len(counts) > 1),
                    support=counts[row[f]],
                )
            )
        gold.append(row)
    return gold, cross, history, membership


def replay(g, a, b):
    if a == b or nx.has_path(g, a, b):
        raise ValueError("Already linked")
    copy = g.copy()
    out = []
    for label, actor in [
        ("Open", "Steward"),
        ("Merge", "Reviewer"),
        ("Unmerge", "Supervisor"),
    ]:
        if label == "Merge":
            copy.add_edge(a, b)
        if label == "Unmerge":
            copy.remove_edge(a, b)
        out.append(
            dict(
                step=label,
                actor=actor,
                left_id=a,
                right_id=b,
                components=nx.number_connected_components(copy),
                connected=int(nx.has_path(copy, a, b)),
                members=" / ".join(sorted(nx.node_connected_component(copy, a))),
            )
        )
    assert nx.utils.graphs_equal(copy, g)
    return out
