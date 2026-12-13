"""Controles reproducibles para lotes de registros tabulares."""

from copy import deepcopy
from datetime import datetime, timezone
from math import isfinite
from statistics import median


def _number(value):
    try:
        number = float(value) if value not in (None, "") else None
        return number if number is not None and isfinite(number) else None
    except (ValueError, TypeError):
        return None


def metrics(rows, policy):
    values = [_number(row.get(policy["value_field"])) for row in rows]
    values = [value for value in values if value is not None]
    groups = {}
    for row in rows:
        value = _number(row.get(policy["value_field"]))
        if value is not None:
            groups.setdefault(str(row.get(policy["group_field"]) or "Sin dato"), []).append(value)
    return {"count": len(rows), "median": median(values) if values else None,
            "groups": {name: median(group) for name, group in sorted(groups.items())}}


def inject(rows, scenario, percent):
    if scenario not in {"clean", "missing", "price_scale", "duplicate_ids", "missing_fuel", "unexpected_category", "renamed_price"}:
        raise ValueError("Escenario desconocido")
    if not 0 <= percent <= 100:
        raise ValueError("El porcentaje debe estar entre 0 y 100")
    result = deepcopy(rows)
    amount = round(len(result) * percent / 100)
    if scenario == "missing":
        return result[amount:]
    if scenario == "price_scale":
        for row in result[:amount]:
            if _number(row.get("price")) is not None:
                row["price"] = _number(row["price"]) / 100
    if scenario == "duplicate_ids" and len(result) > 1:
        for i in range(min(amount, len(result) - 1)):
            result[i]["id"] = result[-1]["id"]
    if scenario == "missing_fuel":
        for row in result[:amount]:
            row["fuel"] = ""
    if scenario == "unexpected_category":
        for row in result[:amount]:
            row["fuel"] = "Combustible desconocido"
    if scenario == "renamed_price":
        for row in result[:amount]:
            row["precio"] = row.pop("price", None)
    return result


def simulate(rows, scenario, percent):
    """Devuelve fuente de la corrida, salida y referencia histórica aisladas."""
    if scenario == "source_price_error":
        if not 0 <= percent <= 100:
            raise ValueError("El porcentaje debe estar entre 0 y 100")
        source = inject(rows, "price_scale", percent)
        return source, deepcopy(source), deepcopy(rows)
    if scenario != "legitimate_change":
        return deepcopy(rows), inject(rows, scenario, percent), deepcopy(rows)
    if not 0 <= percent <= 100:
        raise ValueError("El porcentaje debe estar entre 0 y 100")
    source = deepcopy(rows)
    for row in source[:round(len(source) * percent / 100)]:
        if _number(row.get("price")) is not None:
            row["price"] = _number(row["price"]) * 1.5
    return source, deepcopy(source), deepcopy(rows)


def evaluate(source, output, policy, reference=None, now=None):
    id_field = policy["id_field"]
    value_field = policy["value_field"]
    source_by_id = {str(row.get(id_field)): row for row in source if row.get(id_field) not in (None, "")}
    source_ids = [str(row.get(id_field)) for row in source if row.get(id_field) not in (None, "")]
    output_ids = [str(row.get(id_field)) for row in output if row.get(id_field) not in (None, "")]
    findings = []

    def add(rule, observed, expected, blocking, examples=None):
        findings.append({"rule": rule, "observed": observed, "expected": expected,
                         "blocking": blocking, "examples": examples or []})

    if not source:
        add("source_empty", 0, "La fuente debe contener registros", True)
    if len(source_ids) != len(source) or len(set(source_ids)) != len(source_ids):
        add("source_identifiers", {"missing": len(source) - len(source_ids),
                                   "duplicates": len(source_ids) - len(set(source_ids))}, "IDs únicos en la fuente", True)
    coverage = len(set(output_ids) & set(source_by_id)) / len(source_by_id) if source_by_id else 0
    if source_by_id and coverage < policy["min_coverage"]:
        add("coverage", round(coverage, 4), policy["min_coverage"], True)
    if len(output_ids) != len(output) or len(set(output_ids)) != len(output_ids):
        add("identifiers", {"missing": len(output) - len(output_ids),
                            "duplicates": len(output_ids) - len(set(output_ids))}, "IDs únicos", True)
    unexpected = sorted(set(output_ids) - set(source_by_id))
    if unexpected:
        add("unknown_identifiers", len(unexpected), 0, True, unexpected[:10])
    if "timestamp_field" in policy and "max_age_hours" in policy:
        timestamps = []
        for row in output:
            try:
                value = str(row.get(policy["timestamp_field"]) or "").replace("Z", "+00:00")
                timestamp = datetime.fromisoformat(value)
                if timestamp.tzinfo is not None:
                    timestamps.append(timestamp)
            except ValueError:
                pass
        if not timestamps:
            add("freshness", "sin fecha válida con zona horaria", policy["max_age_hours"], True)
        else:
            age_hours = ((now or datetime.now(timezone.utc)) - max(timestamps)).total_seconds() / 3600
            if age_hours < 0 or age_hours > policy["max_age_hours"]:
                add("freshness", round(age_hours, 2), policy["max_age_hours"], True)
    for field in policy["required_fields"]:
        fraction = sum(row.get(field) in (None, "") for row in output) / len(output) if output else 1
        if fraction > policy["max_null_fraction"]:
            add("required_field", round(fraction, 4), policy["max_null_fraction"], True, [field])
    invalid = [str(row.get(id_field)) for row in output
               if row.get(value_field) not in (None, "") and _number(row.get(value_field)) is None]
    if invalid:
        add("invalid_number", len(invalid), 0, True, invalid[:10])
    mismatches = []
    for row in output:
        item_id = str(row.get(id_field))
        original = source_by_id.get(item_id)
        if original and _number(original.get(value_field)) != _number(row.get(value_field)):
            mismatches.append({"id": item_id, "source": original.get(value_field),
                               "output": row.get(value_field)})
    if mismatches:
        add("source_mismatch", len(mismatches), 0, True, mismatches[:10])
    current = metrics(output, policy)
    baseline = metrics(reference if reference is not None else source, policy)
    reference_rows = reference if reference is not None else source
    reference_ids = [str(row.get(id_field)) for row in reference_rows if row.get(id_field) not in (None, "")]
    comparable_ids = len(reference_ids) == len(reference_rows) and len(set(reference_ids)) == len(reference_ids)
    missing_reference = len(set(reference_ids) - set(output_ids)) if comparable_ids else None
    median_delta = (current["median"] - baseline["median"]
                    if current["median"] is not None and baseline["median"] is not None else None)
    median_percent = (median_delta / baseline["median"] * 100
                      if median_delta is not None and baseline["median"] != 0 else None)
    if baseline["median"] not in (None, 0) and current["median"] is not None:
        change = (current["median"] - baseline["median"]) / baseline["median"]
        if abs(change) > policy["max_median_change"]:
            add("median_change", round(change, 4), policy["max_median_change"], False)
    return {"status": "retained" if any(item["blocking"] for item in findings) else "approved",
            "metrics": current, "baseline": baseline, "findings": findings,
            "comparison": {"missing_reference_ids": missing_reference,
                           "median_delta": median_delta, "median_percent": median_percent}}
