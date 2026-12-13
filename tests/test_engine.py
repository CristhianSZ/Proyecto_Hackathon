import unittest
from datetime import datetime, timezone

from silencio.engine import evaluate, inject, metrics, simulate


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.source = [
            {"id": "1", "price": 10000, "fuel": "Gasolina"},
            {"id": "2", "price": 20000, "fuel": "Gasolina"},
            {"id": "3", "price": 30000, "fuel": "Híbrido"},
            {"id": "4", "price": 40000, "fuel": "Híbrido"},
        ]
        self.policy = {"id_field": "id", "value_field": "price", "group_field": "fuel",
                       "required_fields": ["id", "price"], "min_coverage": 0.9,
                       "max_null_fraction": 0.05, "max_median_change": 0.3}

    def test_metrics_and_clean_data(self):
        self.assertEqual(metrics(self.source, self.policy)["median"], 25000)
        self.assertEqual(evaluate(self.source, self.source, self.policy)["status"], "approved")

    def test_missing_rows_are_retained(self):
        result = evaluate(self.source, inject(self.source, "missing", 50), self.policy)
        self.assertEqual(result["status"], "retained")
        self.assertIn("coverage", [item["rule"] for item in result["findings"]])
        self.assertEqual(len(self.source), 4)
        self.assertEqual(result["comparison"]["missing_reference_ids"], 2)
        self.assertEqual(result["comparison"]["median_delta"], 10000)
        self.assertEqual(result["comparison"]["median_percent"], 40)

    def test_comparison_does_not_invent_undefined_or_invalid_values(self):
        source = [{"id": "1", "price": 0, "fuel": "Gasolina"}]
        result = evaluate(source, [{"id": "1", "price": 10, "fuel": "Gasolina"}], self.policy)
        self.assertIsNone(result["comparison"]["median_percent"])
        invalid_reference = [{"price": 10, "fuel": "Gasolina"}]
        result = evaluate(source, source, self.policy, reference=invalid_reference)
        self.assertIsNone(result["comparison"]["missing_reference_ids"])

    def test_changed_price_has_independent_evidence(self):
        result = evaluate(self.source, inject(self.source, "price_scale", 50), self.policy)
        self.assertEqual(result["status"], "retained")
        self.assertIn("source_mismatch", [item["rule"] for item in result["findings"]])
        self.assertEqual(self.source[0]["price"], 10000)

    def test_legitimate_price_change_in_both_source_and_output(self):
        source, output, reference = simulate(self.source, "legitimate_change", 100)
        result = evaluate(source, output, self.policy, reference=reference)
        self.assertEqual(result["status"], "approved")
        self.assertEqual(result["comparison"]["median_percent"], 50)
        self.assertIn("median_change", [item["rule"] for item in result["findings"]])
        self.assertNotIn("source_mismatch", [item["rule"] for item in result["findings"]])
        self.assertEqual(self.source[0]["price"], 10000)

    def test_non_numeric_and_non_finite_values_are_blocked(self):
        output = [dict(row) for row in self.source]
        output[0]["price"] = "NaN"
        result = evaluate(self.source, output, self.policy)
        self.assertEqual(result["status"], "retained")
        self.assertIn("invalid_number", [item["rule"] for item in result["findings"]])

    def test_invalid_source_identifiers_do_not_silently_approve(self):
        source = [{"price": 100, "fuel": "Gasolina"}]
        output = [{"id": "1", "price": 100, "fuel": "Gasolina"}]
        result = evaluate(source, output, self.policy)
        self.assertEqual(result["status"], "retained")
        self.assertIn("source_identifiers", [item["rule"] for item in result["findings"]])

    def test_output_record_absent_from_source_is_not_trusted(self):
        output = self.source + [{"id": "5", "price": 1, "fuel": "Gasolina"}]
        result = evaluate(self.source, output, self.policy)
        self.assertEqual(result["status"], "retained")
        self.assertIn("unknown_identifiers", [item["rule"] for item in result["findings"]])

    def test_freshness_is_checked_only_when_configured(self):
        policy = {**self.policy, "timestamp_field": "captured_at", "max_age_hours": 24}
        source = [{**row, "captured_at": "2026-01-01T00:00:00Z"} for row in self.source]
        now = datetime(2026, 1, 3, tzinfo=timezone.utc)
        result = evaluate(source, source, policy, now=now)
        self.assertEqual(result["status"], "retained")
        self.assertIn("freshness", [item["rule"] for item in result["findings"]])

    def test_book_scenarios_show_detected_errors_and_blind_spots(self):
        policy = {**self.policy, "required_fields": ["id"]}
        scenarios = {
            "duplicate_ids": ("retained", "identifiers"),
            "missing_fuel": ("approved", None),
            "unexpected_category": ("approved", None),
            "renamed_price": ("retained", "source_mismatch"),
            "source_price_error": ("approved", None),
        }
        original = [dict(row) for row in self.source]
        for scenario, (status, rule) in scenarios.items():
            with self.subTest(scenario=scenario):
                source, output, reference = simulate(self.source, scenario, 50)
                result = evaluate(source, output, policy, reference=reference)
                self.assertEqual(result["status"], status)
                if rule:
                    self.assertIn(rule, [finding["rule"] for finding in result["findings"]])
                if scenario == "source_price_error":
                    self.assertEqual(source, output)
                    self.assertNotEqual(source, reference)
                self.assertEqual(self.source, original)

    def test_book_scenarios_with_zero_intensity_are_clean(self):
        for scenario in ("duplicate_ids", "missing_fuel", "unexpected_category", "renamed_price", "source_price_error"):
            with self.subTest(scenario=scenario):
                source, output, reference = simulate(self.source, scenario, 0)
                self.assertEqual((source, output, reference), (self.source, self.source, self.source))


if __name__ == "__main__":
    unittest.main()
