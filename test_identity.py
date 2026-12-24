import unittest
from pipeline import legacy_study as study, save, sqlite3
from identity import *

data = study()


class IdentityTests(unittest.TestCase):
    def test_truth_disjoint(self):
        raw, t = generate()
        train, test = [
            {t[x["record"]] // 2 for x in raw if x["split"] == s}
            for s in ["Train", "Test"]
        ]
        self.assertFalse(train & test)
        self.assertEqual((len(train), len(test)), (80, 40))

    def test_no_truth_features(self):
        self.assertFalse(set(FEATURES) & {"actual", "record", "source", "split"})
        self.assertFalse(any("actual" in x for x in data["queue"]))

    def test_blank(self):
        self.assertFalse(same("", ""))
        self.assertFalse(block(dict.fromkeys(FIELDS, ""), dict.fromkeys(FIELDS, "")))

    def test_clean(self):
        self.assertEqual(clean("  te-st/3 "), "TEST3")
        self.assertEqual(clean(None), "")

    def test_conflict(self):
        self.assertTrue(any(p["reason"] == "Source collision" for p in data["pairs"]))

    def test_forms(self):
        for x, y in zip(data["inputs"], data["normalized"]):
            self.assertEqual(standard(x), y)
            self.assertEqual(standard(y), y)

    def test_queue(self):
        self.assertEqual(len(data["queue"]), 337)
        self.assertEqual(
            {(r["left_id"], r["right_id"]) for r in data["queue"]},
            {
                (r["left_id"], r["right_id"])
                for r in data["pairs"]
                if r["decision"] == "Review"
            },
        )

    def test_rollback(self):
        a, b, c = data["replay"]
        self.assertEqual(a["members"], c["members"])
        self.assertEqual(b["components"] + 1, c["components"])
        with self.assertRaises(ValueError):
            replay(nx.path_graph(3), 0, 2)

    def test_crosswalk(self):
        self.assertEqual(
            Counter(r["record"] for r in data["crosswalk"]),
            Counter(r["record"] for r in data["normalized"]),
        )

    def test_metrics(self):
        for m in data["benchmark"]:
            self.assertEqual(m["tp"] + m["missed"], 240)
            self.assertEqual(m["false_match_pct"], rate(m["fp"], 28440))
        self.assertEqual(len(data["errors"]), 102)
        self.assertEqual(sum(r["stage"] == "Blocking" for r in data["errors"]), 8)

    def test_no_link(self):
        self.assertIsNone(data["thresholds"][-1]["precision"])
        with self.assertRaises(ValueError):
            decide({}, 0.2, 0.5)

    def test_db(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        d = dict(data)
        save(db, d)
        self.assertEqual(sum(x["records"] for x in d["reconciliation"]), 240)
        self.assertFalse(any(x["orphaned"] for x in d["reconciliation"]))
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("insert into crosswalk select * from crosswalk")

    def test_symmetry(self):
        for a, b in combinations(data["normalized"][:30], 2):
            self.assertEqual(features(a, b), features(b, a))

    def test_guard(self):
        self.assertEqual(
            decide(dict(logistic=0.95, dob=0, contact=1, edit=1)), "Review"
        )

    def test_boundaries(self):
        for s, r in [
            (0.349, "Separate"),
            (0.35, "Review"),
            (0.899, "Review"),
            (0.90, "Link"),
        ]:
            self.assertEqual(decide(dict(logistic=s, dob=1, contact=1), 0.9), r)


def check_cluster(master):
    def test(self):
        k = master["mpi"]
        rows = [x for x in data["crosswalk"] if x["mpi"] == k]
        self.assertEqual(len(rows), master["size"])
        self.assertEqual(len({x["source"] for x in rows}), len(rows))
        ids = {x["record"] for x in rows}
        records = [x for x in data["normalized"] if x["record"] in ids]
        fields = [x for x in data["survivorship"] if x["mpi"] == k]
        self.assertEqual({x["attribute"] for x in fields}, set(FIELDS))
        for field in fields:
            attr = field["attribute"]
            counts = Counter(x[attr] for x in records if x[attr])
            self.assertEqual(field["value"], master[attr])
            self.assertEqual(field["support"], max(counts.values(), default=0))
            if counts:
                self.assertTrue(
                    any(
                        x["record"] == field["donor"] and x[attr] == field["value"]
                        for x in records
                    )
                )
            else:
                self.assertEqual(field["donor"], "")

    return test


for master in data["golden"]:
    setattr(
        IdentityTests,
        "test_master_" + master["mpi"].replace("-", "_"),
        check_cluster(master),
    )
