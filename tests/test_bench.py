import unittest
from copy import deepcopy

from silencio import bench


class BenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results, cls.summary = bench.run()

    def test_catalog_results_are_stable(self):
        s = self.summary
        self.assertEqual((s["errors_to_catch"], s["missed"], s["wrong_rule"]), (13, 0, 0))
        self.assertEqual((s["valid_changes"], s["wrongly_blocked"], s["missing_signal"]), (8, 0, 0))
        self.assertEqual({b["id"] for b in s["blind_spots"] if not b["caught"]},
                         {"perdida-5-bajo-umbral", "error-en-la-fuente"})

    def test_repeatable(self):
        self.assertEqual(self.results, bench.run()[0])

    def test_cases_do_not_mutate_source(self):
        source = bench.load_source()
        before = deepcopy(source)
        for case in bench.validate_catalog(bench.json.loads(bench.CATALOG.read_text(encoding="utf-8"))):
            bench.run_case(case, source)
        self.assertEqual(source, before)

    def test_catalog_validation(self):
        ok = {"id": "a", "transform": "clean", "expect": {"decision": "approve", "kind": "error"}}
        self.assertEqual(len(bench.validate_catalog({"version": 1, "cases": [ok]})), 1)
        for bad in ({"version": 2, "cases": [ok]}, {"version": 1, "cases": [ok, ok]},
                    {"version": 1, "cases": [{**ok, "transform": "x"}]},
                    {"version": 1, "cases": [{**ok, "expect": {"decision": "maybe", "kind": "error"}}]},
                    {"version": 1, "cases": [{"id": "z"}]}):
            with self.assertRaises(ValueError):
                bench.validate_catalog(bad)

    def test_rates_are_none_without_denominator(self):
        s = bench.summarize([])
        self.assertIsNone(s["recall"])
        self.assertIsNone(s["false_positive_rate"])

    def test_wrong_rule_and_false_positive_are_distinguished(self):
        source = bench.load_source()
        wrong_rule = {"id": "w", "transform": "drop", "params": {"pct": 20}, "expect": {"decision": "retain", "kind": "error", "rules": ["freshness"]}}
        self.assertEqual(bench.run_case(wrong_rule, source)["verdict"], "detected_other_rule")
        fp = {"id": "f", "transform": "drop", "params": {"pct": 20}, "expect": {"decision": "approve", "kind": "valid_change"}}
        self.assertEqual(bench.run_case(fp, source)["verdict"], "false_positive")


if __name__ == "__main__":
    unittest.main()
