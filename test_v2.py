import unittest
from assurance import *
from operations import batch_check
from exchange import read_bundle, bundle
from experiment import *

dataset = run(full=True)
cases = workflow(dataset)


class V2(unittest.TestCase):
    def test_isolation(self):
        partitions = defaultdict(set)
        for i, r in enumerate(dataset["raw"]):
            partitions[i // 8].add(r["split"])
        self.assertTrue(all(len(x) == 1 for x in partitions.values()))
        self.assertTrue(all(25 < x["shared_phone_pct"] < 60 for x in dataset["splits"]))

    def test_index_equivalence(self):
        sample = list(dataset["records"].values())[:70]
        brute = {
            tuple(sorted((a["record"], b["record"])))
            for a, b in combinations(sample, 2)
            if any(same(a[k], b[k]) for k in ["family", "birth", "phone", "member"])
        }
        self.assertEqual(set(blocked(sample)), brute)

    def test_replay(self):
        self.assertEqual(batch_check(dataset["raw"])[-1]["records"], 0)

    def test_stable(self):
        r = Registry()
        g = nx.Graph()
        g.add_node("Z")
        key = r.assign(g, 1)["Z"]
        g.add_edge("A", "Z")
        self.assertEqual(r.assign(g, 2)["Z"], key)

    def test_truth_not_feature(self):
        self.assertFalse({"actual", "record", "confirmation", "split"} & set(FEATURES))

    def test_review(self):
        self.assertTrue(any(x["status"] == "Reopened" for x in cases["queue"]))
        self.assertGreater(cases["progress"][-1]["tp"], cases["progress"][0]["tp"])
        self.assertEqual(len(cases["after_crosswalk"]), len(dataset["records"]))

    def test_privacy(self):
        result = checks(dataset, cases)
        self.assertEqual(
            [r["status"] for r in result if r["control"] == "Synthetic extract"],
            ["HOLD", "RELEASED"],
        )

    def test_fhir(self):
        payload = bundle(dict(cases, normalized=list(dataset["records"].values())))
        ref = json.loads(payload)["entry"][0]["fullUrl"]
        self.assertTrue(read_bundle(payload))
        with self.assertRaises(ValueError):
            read_bundle(payload.replace(ref, "urn:uuid:broken", 1))

    def test_unicode(self):
        self.assertEqual(norm(" 李 明 "), "李明")
        self.assertEqual(norm("Léna"), "LENA")

    def test_splink(self):
        self.assertTrue(all(0 <= p["splink"] <= 1 for p in dataset["test"]))

    def test_cut(self):
        self.assertEqual(
            dataset["cut"],
            min(dataset["costs"], key=lambda x: (x["loss"], -x["cut"]))["cut"],
        )

    def test_reconciliation(self):
        self.assertEqual(sum(r["size"] for r in cases["golden"]), 2000)
        self.assertEqual(dataset["report"]["fp"], 5)


def check_master(master):
    def test(self):
        key = master["mpi"]
        ids = [r["record"] for r in cases["crosswalk"] if r["mpi"] == key]
        self.assertEqual(master["size"], len(ids))
        rows = [r for r in cases["survivorship"] if r["mpi"] == key]
        self.assertEqual(len(rows), 6)
        for row in rows:
            field = row["attribute"]
            donor = row["donor"]
            if donor:
                self.assertIn(donor, ids)
                self.assertEqual(master[field], dataset["records"][donor][field])
            self.assertEqual(
                row["conflict"],
                int(
                    len(
                        {
                            dataset["records"][k][field]
                            for k in ids
                            if dataset["records"][k][field]
                        }
                    )
                    > 1
                ),
            )

    return test


for r in cases["golden"]:
    setattr(V2, "test_v2_" + r["mpi"].replace("-", "_"), check_master(r))
