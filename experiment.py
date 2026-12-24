"""Household-disjoint evaluation. Only test reports are published."""

import random, unicodedata, math, statistics
from decimal import Decimal, ROUND_HALF_DOWN
from collections import Counter, defaultdict
from itertools import combinations
from datetime import date, timedelta
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.metrics import adjusted_rand_score
from identity import FIELDS, FEATURES, features, fit, metrics, rate, same, nx
from sklearn.linear_model import LogisticRegression

FEATURES = FEATURES + ["membership"]


def decide(p, upper=0.90, lower=0.35):
    corroborated = (
        p["membership"] and (p["dob"] or p["contact"] or p["edit"] >= 0.80)
    ) or (p["dob"] and p["edit"] >= 0.9)
    if p["logistic"] >= upper and corroborated:
        return "Link"
    return "Review" if p["logistic"] >= lower else "Separate"


FEEDS = ["Enrollment", "Clinic", "Claims", "Pharmacy", "Laboratory", "Migration"]
NAMES = [
    "Léna",
    "Zoe",
    "李明",
    "Amir",
    "Mira",
    "Nora",
    "Toni",
    "Ren",
    "Alex",
    "Iván",
    "Sofia",
    "Will",
]


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.upper()) if c.isalnum())


def generate_v2(seed=712, n=5000):
    rng = random.Random(seed)
    order = list(range(n // 2))
    random.Random(seed + 915).shuffle(order)
    groups = [
        (
            "Train"
            if i < len(order) * 0.7
            else "Validation" if i < len(order) * 0.9 else "Test"
        )
        for i in order
    ]
    rows = []
    truth = {}
    households = []
    confirmation = {}
    followup = random.Random(seed + 81)
    for h, split in enumerate(groups):
        shared = rng.random() < 0.42
        twins = rng.random() < 0.15
        households.append((split, shared))
        for j in (0, 1):
            pid = h * 2 + j
            base = NAMES[(h + j) % len(NAMES)]
            surname = "Vale" + str(h % 1373)
            dob = date(1945, 1, 1) + timedelta(
                days=(h * 37 + (0 if twins else j * 425)) % 25000
            )
            phone = "D" + str(300000 + (2 * h if shared else pid))
            sources = rng.sample(FEEDS, 4)
            if rng.random() < 0.18:
                sources[3] = sources[0]
            for i, src in enumerate(sources):
                given = base
                family = surname
                birth = dob
                tel = phone
                zone = "Z" + str(h % 401)
                if i:
                    if rng.random() < 0.12:
                        given = given[::-1]
                    if rng.random() < 0.08:
                        given = {"Will": "Bill", "Alex": "Lex"}.get(base, base[:1])
                    if rng.random() < 0.05:
                        given, family = family, given
                    if rng.random() < 0.10:
                        family = "Lake" + str(pid)
                    if rng.random() < 0.08:
                        birth += timedelta(days=1)
                    if rng.random() < 0.12:
                        zone = "Z" + str((h + 1) % 401)
                    if rng.random() < 0.28:
                        tel = ""
                    if rng.random() < 0.06:
                        tel = "NEW" + str(pid)
                    if rng.random() < 0.05:
                        given = ""
                if i == 3 and pid % 29 == 0:
                    family = "Old" + str(pid)
                    tel = ""
                    birth += timedelta(days=32)
                if j and h % 47 == 0 and i == 2:
                    given = NAMES[h % len(NAMES)]
                    birth = dob - timedelta(days=0 if twins else 425)
                rows.append(
                    dict(
                        record="",
                        source=src,
                        split=split,
                        given=given.lower() if i else given,
                        family=family,
                        birth=(
                            birth.isoformat() if i % 2 else birth.strftime("%Y/%m/%d")
                        ),
                        phone=tel,
                        zone=zone,
                        verified=int(rng.random() < 0.72),
                        day=rng.randrange(365),
                        member=(
                            ""
                            if i == 2 and pid % 5 == 0
                            else "ID" + str(pid if i != 3 or pid % 15 else pid + 1)
                        ),
                    )
                )
                truth[len(rows) - 1] = pid
                confirmation[len(rows) - 1] = (
                    ""
                    if followup.random() < 0.08
                    else "F" + str(pid if followup.random() > 0.02 else pid ^ 1)
                )
    keys = list(range(100000, 100000 + len(rows)))
    rng.shuffle(keys)
    for r, key in zip(rows, keys):
        r["record"] = "R" + str(key)
    labels = {r["record"]: truth[i] for i, r in enumerate(rows)}
    return (
        rows,
        labels,
        households,
        {r["record"]: confirmation[i] for i, r in enumerate(rows)},
    )


def standardize(r):
    return {k: norm(v) if k in FIELDS else v for k, v in r.items()}


def blocked(rows):
    buckets = defaultdict(list)
    pairs = set()
    for r in rows:
        for f in ["phone", "birth", "family", "member"]:
            if r[f]:
                ids = buckets[f, r[f]]
                for a in ids:
                    pairs.add(tuple(sorted((a, r["record"]))))
                ids.append(r["record"])
    return sorted(pairs)


def positive(t):
    by = defaultdict(list)
    for k, v in t.items():
        by[v].append(k)
    return {p for group in by.values() for p in combinations(sorted(group), 2)}


def compare(records, t):
    result = []
    for x, y in blocked(records.values()):
        a, b = records[x], records[y]
        result.append(
            dict(
                left_id=x,
                right_id=y,
                **dict(
                    zip(FEATURES, features(a, b) + [same(a["member"], b["member"])])
                ),
                exact=int(all(same(a[f], b[f]) for f in FIELDS[:3])),
                actual=int(t[x] == t[y]),
            )
        )
    return result


def fit_all(train, val, test, full, release=False):
    both = val + test
    weights = fit(train, both)

    def X(pairs):
        return [[r[k] for k in FEATURES] for r in pairs]

    model = LogisticRegression(C=2, solver="liblinear", random_state=7).fit(
        X(train), [r["actual"] for r in train]
    )
    params = [*map(float, model.coef_[0]), float(model.intercept_[0])]
    if release:
        # Versioned fit on the 14,000 training rows for seed 712.
        # Always retrain and check parameter parity before using the saved model.
        frozen = [
            10.891466816966613,
            -5.449713217214625,
            4.046486536830106,
            1.7109999765451447,
            1.5643910697202867,
            3.259906656967039,
            5.839026786077583,
            -13.02168248177693,
        ]
        if (
            len(params) != len(frozen)
            or max(abs(a - b) for a, b in zip(params, frozen)) > 1e-5
        ):
            raise ValueError(
                "Release model drift. Review training data and refit the snapshot."
            )
        params = frozen
    for p in both:
        log_odds = math.fsum(
            [params[-1]] + [p[k] * w for k, w in zip(FEATURES, params)]
        )
        probability = 1 / (1 + math.exp(-log_odds))
        p["logistic"] = float(
            Decimal(f"{probability:.8f}").quantize(
                Decimal("0.00001"), rounding=ROUND_HALF_DOWN
            )
        )
    weights = [
        dict(feature=k, coefficient=round(v, 5))
        for k, v in zip(FEATURES + ["intercept"], params)
    ]
    if full:
        for k, model in [
            (
                "forest",
                RandomForestClassifier(n_estimators=40, max_depth=7, random_state=42),
            ),
            (
                "boost",
                GradientBoostingClassifier(
                    n_estimators=40, max_depth=3, random_state=42
                ),
            ),
        ]:
            model.fit(X(train), [r["actual"] for r in train])
            for p, s in zip(both, model.predict_proba(X(both))[:, 1]):
                p[k] = round(float(s), 4)
        for p in both:
            p["ensemble"] = round((p["logistic"] + p["forest"] + p["boost"]) / 3, 4)
    return weights


def splink_scores(records, pairs):
    import pandas as pd
    from splink import Linker, SettingsCreator, DuckDBAPI
    import splink.comparison_library as cl

    settings = SettingsCreator(
        link_type="dedupe_only",
        unique_id_column_name="record",
        probability_two_random_records_match=0.0015,
        blocking_rules_to_generate_predictions=[
            "(l.phone=r.phone and l.phone<>'') or l.birth=r.birth or l.family=r.family or l.member=r.member"
        ],
        comparisons=[
            cl.ExactMatch(k).configure(
                m_probabilities=[m, 1 - m], u_probabilities=[u, 1 - u]
            )
            for k, m, u in [
                ("given", 0.65, 0.12),
                ("family", 0.82, 0.002),
                ("birth", 0.84, 0.0005),
                ("phone", 0.75, 0.001),
                ("zone", 0.8, 0.003),
                ("member", 0.85, 0.001),
            ]
        ],
    )
    frame = pd.DataFrame(records.values()).replace("", None)
    linker = Linker(frame, settings, DuckDBAPI(), set_up_basic_logging=False)
    df = linker.inference.predict().as_pandas_dataframe()
    idx = {
        (x.record_l, x.record_r): round(float(x.match_probability), 5)
        for x in df.itertuples()
    }
    assert len(idx) == len(pairs)
    for p in pairs:
        p["splink"] = idx[p["left_id"], p["right_id"]]


def resolve(records, pairs, cut, policy="Conditional"):
    graph = nx.Graph()
    graph.add_nodes_from(records)
    events = []
    for p in sorted(pairs, key=lambda x: (-x["logistic"], x["left_id"], x["right_id"])):
        x, y = p["left_id"], p["right_id"]
        a, b = records[x], records[y]
        decision = decide(p, cut)
        reason = (
            "Below review floor" if decision == "Separate" else "Needs corroboration"
        )
        if decision == "Link":
            ids = nx.node_connected_component(graph, x) | nx.node_connected_component(
                graph, y
            )
            repeated = len({records[k]["source"] for k in ids}) < len(ids)
            conflict = (
                len({records[k]["given"] for k in ids if records[k]["given"]}) > 1
            )
            if (policy == "Strict" and repeated) or (
                policy == "Conditional"
                and (
                    (conflict or repeated)
                    and not p["membership"]
                    and not p["exact"]
                    or len({records[k]["member"] for k in ids if records[k]["member"]})
                    > 1
                )
            ):
                decision = "Review"
                reason = "Conflicting names" if conflict else "Source collision"
            else:
                graph.add_edge(x, y)
                reason = "Criteria met"
                events.append(
                    dict(
                        event=len(events) + 1,
                        action="Accept edge",
                        left_id=x,
                        right_id=y,
                        actor="Rule engine",
                        reason=reason,
                    )
                )
        p.update(decision=decision, reason=reason)
    return graph, events


def groups(g):
    return sorted(sorted(s) for s in nx.connected_components(g))


def graph_stats(g, t):
    cc = groups(g)
    member = {x: i for i, c in enumerate(cc) for x in c}
    predicted = positive(member)
    actual = positive(t)
    hits = len(actual & predicted)
    mixed = multi = whole = 0
    prec = rec = purity = 0
    sizes = Counter(t.values())
    for c in cc:
        counts = Counter(t[x] for x in c)
        multi += len(c) > 1
        mixed += len(counts) > 1
        whole += len(counts) == 1 and len(c) == sizes[t[c[0]]]
        purity += max(counts.values())
        for k, m in counts.items():
            prec += m * m / len(c)
            rec += m * m / sizes[k]
    return dict(
        masters=len(cc),
        complete_pct=rate(whole, len(sizes)),
        split_pct=rate(
            sum(len({member[x] for x in ids}) > 1 for ids in grouped(t).values()),
            len(sizes),
        ),
        wrong_merge_pct=rate(mixed, multi),
        purity=rate(purity, len(t)),
        b3_precision=rate(prec, len(t)),
        b3_recall=rate(rec, len(t)),
        b3_f1=rate(2 * prec * rec / (prec + rec), len(t)),
        ari=round(
            float(adjusted_rand_score(list(t.values()), [member[x] for x in t])), 5
        ),
        tp=hits,
        fp=len(predicted) - hits,
        recall=rate(hits, len(actual)),
        precision=rate(hits, len(predicted)),
    )


def grouped(t):
    out = defaultdict(list)
    for k, v in t.items():
        out[v].append(k)
    return out


def run(seed=712, n=5000, full=False):
    raw, t, homes, confirmation = generate_v2(seed, n)
    splits = []
    sets = []
    for part in ["Train", "Validation", "Test"]:
        records = {r["record"]: standardize(r) for r in raw if r["split"] == part}
        labels = {k: t[k] for k in records}
        candidates = compare(records, labels)
        true = len(positive(labels))
        hs = [flag for s, flag in homes if s == part]
        splits.append(
            dict(
                split=part,
                records=len(records),
                households=len(hs),
                shared_phone_pct=rate(sum(hs), len(hs)),
                pairs=len(candidates),
                blocking_recall=rate(sum(p["actual"] for p in candidates), true),
            )
        )
        sets.append(candidates)
    train, val, test = sets
    weights = fit_all(train, val, test, full, seed == 712 and n == 5000)

    def cost(c):
        errors = Counter((decide(p, c), p["actual"]) for p in val)
        return (
            20 * errors["Link", 0]
            + 4 * errors["Separate", 1]
            + errors["Review", 0]
            + errors["Review", 1]
        )

    costs = [dict(cut=i / 100, loss=cost(i / 100)) for i in range(50, 100, 5)]
    cut = min(costs, key=lambda x: (x["loss"], -x["cut"]))["cut"]
    if full:
        splink_scores(records, test)
    policies = []
    for policy in (
        ["Strict", "Permissive", "Conditional"] if full else ["Conditional"]
    ):
        g, events = resolve(records, test, cut, policy)
        policies.append(
            dict(
                policy=policy,
                review=sum(p["decision"] == "Review" for p in test),
                **graph_stats(g, labels),
            )
        )
    report = dict(
        seed=seed,
        threshold=cut,
        blocking_recall=splits[-1]["blocking_recall"],
        review_pct=rate(policies[-1]["review"], len(test)),
        **policies[-1],
    )
    if not full:
        return report
    return {
        k: v
        for k, v in locals().items()
        if k
        in "confirmation raw records labels test costs cut weights events g splits policies report".split()
    }
