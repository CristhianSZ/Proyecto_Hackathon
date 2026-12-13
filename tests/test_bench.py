import json
import unittest
from copy import deepcopy

from silencio import bench


class BenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results, cls.summary = bench.run()

    def test_catalog_results_are_stable(self):
        s = self.summary
        self.assertEqual((s["errors_to_catch"], s["missed"], s["wrong_rule"]), (25, 0, 0))
        self.assertEqual((s["valid_changes"], s["wrongly_blocked"], s["missing_signal"]), (12, 0, 0))
        self.assertEqual({b["id"] for b in s["blind_spots"] if not b["caught"]},
                         {"perdida-5-bajo-umbral", "error-en-la-fuente", "categoria-inesperada", "precio-negativo-fuente",
                          "precio-atipico-fuente", "anio-imposible", "combustible-mayusculas", "texto-corrupto"})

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

    def test_export_import_roundtrip_without_data_rows(self):
        exported = bench.export_catalog(results=self.results)
        self.assertEqual(exported["sample_sha256"], bench.sample_hash())
        self.assertNotIn("price", json.dumps(exported["results"]))
        cases, sample = bench.import_catalog(json.dumps(exported))
        self.assertEqual((len(cases), sample), (45, bench.sample_hash()))

    def test_import_rejects_unsafe_input(self):
        base = {"id": "a", "transform": "clean", "expect": {"decision": "approve", "kind": "error"}}
        for bad in ("x" * (bench.MAX_CATALOG_BYTES + 1), "{no es json",
                    json.dumps({"version": 1, "cases": [{**base, "code": "import os"}]}),
                    json.dumps({"version": 1, "cases": [{**base, "params": {"n": [1]}}]}),
                    json.dumps({"version": 1, "cases": [{**base, "id": str(i)} for i in range(bench.MAX_CASES + 1)]})):
            with self.assertRaises(ValueError):
                bench.import_catalog(bad)

    def test_policy_change_shows_regression_and_limits(self):
        cases = bench.validate_catalog(json.loads(bench.CATALOG.read_text(encoding="utf-8")))
        base = bench.run_cases(cases)
        strict = bench.run_cases(cases, {"min_coverage": 0.99}, base["results"])
        self.assertIn("perdida-5-bajo-umbral", {c["id"] for c in strict["changes"]})
        self.assertEqual(strict["summary"]["blind_spots"][0]["caught"], True)
        for bad in ({"max_age_hours": 1}, {"min_coverage": 5}, {"min_coverage": "0.5"}):
            with self.assertRaises(ValueError):
                bench.run_cases(cases, bad)

    def test_every_blind_spot_explains_why_it_passes(self):
        blind = [r for r in self.results if r["kind"] == "blind_spot"]
        self.assertEqual(len(blind), 8)
        self.assertTrue(all(r["gap"] and r["description"] for r in blind))
        base = {"id": "a", "transform": "clean", "expect": {"decision": "approve", "kind": "valid_change"}}
        self.assertEqual(len(bench.import_catalog(json.dumps({"version": 1, "cases": [{**base, "gap": "texto"}]}))[0]), 1)
        for bad in ({"gap": 5}, {"gap": "x" * 401}):
            with self.assertRaises(ValueError):
                bench.import_catalog(json.dumps({"version": 1, "cases": [{**base, **bad}]}))

    def test_unstable_reference_is_not_comparable_and_not_loss(self):
        by_id = {r["id"]: r for r in self.results}
        self.assertFalse(by_id["referencia-sin-claves"]["observed"]["comparable"])
        self.assertEqual(by_id["referencia-sin-claves"]["verdict"], "approved")
        self.assertTrue(by_id["clave-estable-configurable"]["observed"]["comparable"])


if __name__ == "__main__":
    unittest.main()
