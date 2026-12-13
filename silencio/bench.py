"""Banco de pruebas de calidad: casos versionados, transformaciones aisladas y matriz de detección.

Cada caso declara su intención (`expect`). Las etiquetas son la verdad controlada de la
simulación, no prueba de lo que pasa en producción. No publica nada ni llama a IA.
"""

import csv
import json
import random
import sys
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from silencio.engine import evaluate
from silencio.service import DATA, POLICY

VERSION = 1
CATALOG = Path(__file__).resolve().parent.parent / "data" / "bench_cases.json"
NOW = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
KINDS = {"error", "valid_change", "blind_spot"}


def load_source():
    with DATA.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for index, row in enumerate(rows, start=1):
        row["id"] = str(index)
    return rows


def _pick(rows, pct, seed):
    count = round(len(rows) * pct / 100)
    return set(random.Random(seed).sample(range(len(rows)), count))


# Cada transformación recibe (fuente, parámetros, semilla) y devuelve (fuente, salida, referencia).
def t_clean(src, p, seed):
    return src, deepcopy(src), deepcopy(src)


def t_drop(src, p, seed):
    chosen = _pick(src, p["pct"], seed)
    return src, [r for i, r in enumerate(src) if i not in chosen], deepcopy(src)


def t_scale(src, p, seed):
    out, chosen = deepcopy(src), _pick(src, p["pct"], seed)
    for i in chosen:
        out[i]["price"] = float(out[i]["price"]) / p.get("factor", 100)
    return src, out, deepcopy(src)


def t_duplicate_ids(src, p, seed):
    out = deepcopy(src)
    for i in range(p["n"]):
        out[i]["id"] = out[-1 - i]["id"]
    return src, out, deepcopy(src)


def t_blank_field(src, p, seed):
    out = deepcopy(src)
    for i in _pick(src, p["pct"], seed):
        out[i][p["field"]] = ""
    return src, out, deepcopy(src)


def t_unknown_ids(src, p, seed):
    out = deepcopy(src)
    for i in range(p["n"]):
        out[i]["id"] = f"nuevo-{i}"
    return src, out, deepcopy(src)


def t_invalid_numbers(src, p, seed):
    out = deepcopy(src)
    for i in _pick(src, p["pct"], seed):
        out[i]["price"] = "n/d"
    return src, out, deepcopy(src)


def t_legit_price_change(src, p, seed):
    new = deepcopy(src)
    for i in _pick(src, p["pct"], seed):
        new[i]["price"] = float(new[i]["price"]) * p["factor"]
    return new, deepcopy(new), deepcopy(src)


def t_legit_add_remove(src, p, seed):
    chosen = _pick(src, p["remove_pct"], seed)
    new = [r for i, r in enumerate(src) if i not in chosen]
    for i in range(p["add"]):
        extra = deepcopy(src[i])
        extra["id"] = f"alta-{i}"
        new.append(extra)
    return new, deepcopy(new), deepcopy(src)


def t_source_error(src, p, seed):
    """Error que ya viene en la fuente: fuente y salida coinciden, no hay contradicción visible."""
    bad = deepcopy(src)
    for i in _pick(src, p["pct"], seed):
        bad[i]["price"] = float(bad[i]["price"]) / 100
    return bad, deepcopy(bad), deepcopy(src)


def t_plausible_shift(src, p, seed):
    out = deepcopy(src)
    for i in _pick(src, p["pct"], seed):
        out[i]["price"] = round(float(out[i]["price"]) * p["factor"], 2)
    return src, out, deepcopy(src)


def t_empty_output(src, p, seed):
    return src, [], deepcopy(src)


def t_timestamps(src, p, seed):
    out = deepcopy(src)
    for row in out:
        row["ts"] = p["value"]
    return src, out, deepcopy(src)


def t_reference_unstable(src, p, seed):
    """Referencia histórica sin claves estables: IDs repetidos. La comparación entre corridas no es posible."""
    ref = deepcopy(src)
    for row in ref[:p["n"]]:
        row["id"] = ref[-1]["id"]
    return src, deepcopy(src), ref


def t_with_key(src, p, seed):
    new = deepcopy(src)
    for row in new:
        row["sku"] = f"{row['brand']}-{row['year']}-{row['id']}"
    return new, deepcopy(new), deepcopy(new)


def t_convert_all(src, p, seed):
    out = deepcopy(src)
    for row in out:
        row["price"] = round(float(row["price"]) / p["rate"], 2)
    return src, out, deepcopy(src)


def t_new_category(src, p, seed):
    out = deepcopy(src)
    for i in _pick(src, p["pct"], seed):
        out[i]["fuel"] = p["value"]
    return src, out, deepcopy(src)


def t_rename_column(src, p, seed):
    out = deepcopy(src)
    for row in out:
        row[p["to"]] = row.pop(p["from"])
    return src, out, deepcopy(src)


def t_id_whitespace(src, p, seed):
    out = deepcopy(src)
    for i in _pick(src, p["pct"], seed):
        out[i]["id"] = out[i]["id"] + " "
    return src, out, deepcopy(src)


def t_combined(src, p, seed):
    _, out, ref = t_drop(src, {"pct": p["drop_pct"]}, seed)
    out = deepcopy(out)
    for i in _pick(out, p["scale_pct"], seed + 1):
        out[i]["price"] = float(out[i]["price"]) / 100
    return src, out, ref


def _edit(row, field, op, value):
    v = row[field]
    if op == "set":
        row[field] = value
    elif op == "comma_decimal":
        row[field] = str(v).replace(".", ",")
    elif op == "currency_prefix":
        row[field] = "$" + str(v)
    elif op == "upper":
        row[field] = str(v).upper()
    elif op == "mojibake":
        row[field] = str(v).encode("utf-8").decode("latin-1")
    elif op == "round_thousands":
        row[field] = round(float(v), -3)
    elif op == "negate":
        row[field] = -float(v)
    elif op == "multiply":
        row[field] = float(v) * value
    elif op == "id_float":
        row[field] = str(v) + ".0"
    else:
        raise ValueError(f"Operación desconocida: {op}")


EDIT_OPS = {"set", "comma_decimal", "currency_prefix", "upper", "mojibake", "round_thousands", "negate",
            "multiply", "id_float"}


def t_edit(src, p, seed):
    """Edita un campo en un porcentaje de filas, solo en la salida o también en la fuente."""
    chosen = _pick(src, p["pct"], seed)
    out, source = deepcopy(src), (deepcopy(src) if p.get("target") == "both" else src)
    for i in chosen:
        _edit(out[i], p["field"], p["op"], p.get("value"))
        if source is not src:
            _edit(source[i], p["field"], p["op"], p.get("value"))
    return source, out, deepcopy(src)


def t_reorder(src, p, seed):
    out = deepcopy(src)
    random.Random(seed).shuffle(out)
    return src, out, deepcopy(src)


def t_extra_column(src, p, seed):
    out = deepcopy(src)
    for row in out:
        row[p["name"]] = "x"
    return src, out, deepcopy(src)


def t_double_load(src, p, seed):
    out = deepcopy(src)
    return src, out + deepcopy(out[:round(len(out) * p["pct"] / 100)]), deepcopy(src)


TRANSFORMS = {"edit": t_edit, "reorder": t_reorder, "extra_column": t_extra_column,
              "double_load": t_double_load, "reference_unstable": t_reference_unstable, "with_key": t_with_key, "convert_all": t_convert_all,
              "new_category": t_new_category, "rename_column": t_rename_column,
              "id_whitespace": t_id_whitespace, "combined": t_combined, "clean": t_clean, "drop": t_drop, "scale": t_scale, "duplicate_ids": t_duplicate_ids,
              "blank_field": t_blank_field, "unknown_ids": t_unknown_ids, "invalid_numbers": t_invalid_numbers,
              "legit_price_change": t_legit_price_change, "legit_add_remove": t_legit_add_remove,
              "source_error": t_source_error, "plausible_shift": t_plausible_shift,
              "empty_output": t_empty_output, "timestamps": t_timestamps}


def validate_catalog(data):
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise ValueError(f"Versión de catálogo no compatible (se espera {VERSION})")
    seen = set()
    for case in data.get("cases", []):
        for key in ("id", "transform", "expect"):
            if key not in case:
                raise ValueError(f"Al caso le falta '{key}'")
        if case["id"] in seen:
            raise ValueError(f"Caso repetido: {case['id']}")
        seen.add(case["id"])
        if case["transform"] not in TRANSFORMS:
            raise ValueError(f"Transformación desconocida: {case['transform']}")
        if case["transform"] == "edit" and case.get("params", {}).get("op") not in EDIT_OPS:
            raise ValueError(f"Operación de edición desconocida en {case['id']}")
        if not isinstance(case.get("gap", ""), str) or len(case.get("gap", "")) > 400:
            raise ValueError(f"Explicación inválida en {case['id']}")
        expect = case["expect"]
        if expect.get("decision") not in {"approve", "retain"} or expect.get("kind") not in KINDS:
            raise ValueError(f"Expectativa inválida en {case['id']}")
    return data["cases"]


def run_case(case, source, policy=POLICY):
    """Ejecuta un caso sobre copias; devuelve etiqueta, observación y veredicto."""
    merged = {**policy, **case.get("policy", {})}
    src, out, ref = TRANSFORMS[case["transform"]](deepcopy(source), case.get("params", {}), case.get("seed", 1))
    result = evaluate(src, out, merged, reference=ref, now=NOW)
    observed = {"decision": "retain" if result["status"] == "retained" else "approve",
                "blocking": sorted({f["rule"] for f in result["findings"] if f["blocking"]}),
                "signals": sorted({f["rule"] for f in result["findings"]}),
                "comparable": result["comparison"]["missing_reference_ids"] is not None}
    expect = case["expect"]
    wanted = set(expect.get("rules", []))
    if expect["decision"] == "retain":
        if observed["decision"] == "approve":
            verdict = "false_negative"
        else:
            verdict = "detected" if wanted <= set(observed["signals"]) else "detected_other_rule"
    else:
        verdict = "false_positive" if observed["decision"] == "retain" else (
            "approved" if wanted <= set(observed["signals"]) else "approved_missing_signal")
    if "comparable" in expect and expect["comparable"] != observed["comparable"]:
        verdict = "comparability_mismatch"
    return {"id": case["id"], "description": case.get("description", ""), "gap": case.get("gap"), "kind": expect["kind"],
            "expected": {"decision": expect["decision"], "rules": sorted(wanted)},
            "observed": observed, "verdict": verdict, "label_comparable": expect.get("comparable")}


def _rate(num, den):
    return None if den == 0 else round(num / den, 4)


def summarize(results):
    """Matriz de confusión. Los puntos ciegos conocidos se cuentan aparte, no como fallo del control."""
    tracked = [r for r in results if r["kind"] != "blind_spot"]
    blind = [r for r in results if r["kind"] == "blind_spot"]
    positives = [r for r in tracked if r["expected"]["decision"] == "retain"]
    negatives = [r for r in tracked if r["expected"]["decision"] == "approve"]
    tp = sum(r["verdict"].startswith("detected") for r in positives)
    fp = sum(r["verdict"] == "false_positive" for r in negatives)
    return {"cases": len(results), "errors_to_catch": len(positives), "caught": tp,
            "missed": len(positives) - tp, "recall": _rate(tp, len(positives)),
            "valid_changes": len(negatives), "wrongly_blocked": fp,
            "false_positive_rate": _rate(fp, len(negatives)),
            "comparability_mismatch": sum(r["verdict"] == "comparability_mismatch" for r in results),
            "wrong_rule": sum(r["verdict"] == "detected_other_rule" for r in positives),
            "missing_signal": sum(r["verdict"] == "approved_missing_signal" for r in negatives),
            "blind_spots": [{"id": r["id"], "caught": r["observed"]["decision"] == "retain"} for r in blind]}


MAX_CATALOG_BYTES = 200_000
MAX_CASES = 200
POLICY_KEYS = {"min_coverage", "max_null_fraction", "max_median_change"}


def sample_hash():
    import hashlib
    return hashlib.sha256(DATA.read_bytes()).hexdigest()


def export_catalog(path=CATALOG, results=None):
    """Catálogo + muestra de referencia (hash) y, si se pasa, resultados. No incluye filas de datos."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {**data, "sample_sha256": sample_hash()}
    if results is not None:
        out["results"] = [{k: r[k] for k in ("id", "verdict", "observed")} for r in results]
    return out


def import_catalog(raw):
    """Valida un catálogo recibido como texto. Solo JSON: nunca se ejecuta código del archivo."""
    if isinstance(raw, str):
        if len(raw.encode("utf-8")) > MAX_CATALOG_BYTES:
            raise ValueError("El catálogo supera el tamaño permitido")
        raw = json.loads(raw)
    cases = validate_catalog(raw)
    if len(cases) > MAX_CASES:
        raise ValueError("Demasiados casos")
    for case in cases:
        if set(case) - {"id", "description", "gap", "transform", "params", "seed", "policy", "expect"}:
            raise ValueError(f"Campos no permitidos en {case['id']}")
        for key, value in (case.get("params") or {}).items():
            if not isinstance(key, str) or not isinstance(value, (int, float, str)) or len(str(value)) > 100:
                raise ValueError(f"Parámetro inválido en {case['id']}")
    return cases, raw.get("sample_sha256")


def run_cases(cases, policy_override=None, previous=None):
    """Ejecuta casos con la política vigente (más ajustes numéricos permitidos) y compara con una corrida previa."""
    if policy_override:
        if set(policy_override) - POLICY_KEYS or not all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in policy_override.values()):
            raise ValueError("Ajuste de política no permitido")
    policy = {**POLICY, **(policy_override or {})}
    source = load_source()
    results = [run_case(case, source, policy) for case in cases]
    changes = []
    if previous:
        before = {r["id"]: r["verdict"] for r in previous}
        changes = [{"id": r["id"], "before": before[r["id"]], "after": r["verdict"]}
                   for r in results if r["id"] in before and before[r["id"]] != r["verdict"]]
    return {"results": results, "summary": summarize(results), "changes": changes, "policy": policy}


def run(path=CATALOG):
    cases = validate_catalog(json.loads(Path(path).read_text(encoding="utf-8")))
    source = load_source()
    results = [run_case(case, source) for case in cases]
    return results, summarize(results)


def main(argv=None):
    path = (argv or sys.argv[1:] or [CATALOG])[0]
    results, summary = run(path)
    for r in results:
        print(f"{r['verdict']:<24} {r['kind']:<12} {r['id']:<28} esperado={r['expected']['decision']:<7} "
              f"observado={r['observed']['decision']:<7} señales={','.join(r['observed']['signals']) or '-'}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    failed = summary["comparability_mismatch"] or summary["missed"] or summary["wrongly_blocked"] or summary["wrong_rule"] or summary["missing_signal"]
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
