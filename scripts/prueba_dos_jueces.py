"""Prueba de concurrencia con dos jueces reales contra la API desplegada (cuentas temporales)."""
import json
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

R = "us-east-2"
STACK = "silencio-skeleton"


def aws(*args):
    out = subprocess.run(["aws", *args, "--region", R, "--output", "json"], capture_output=True, text=True)
    return json.loads(out.stdout) if out.stdout.strip() else None


def output(key):
    return aws("cloudformation", "describe-stacks", "--stack-name", STACK, "--query", f"Stacks[0].Outputs[?OutputKey=='{key}'].OutputValue")[0]


API = output("ApiUrl").rsplit("/", 1)[0]
POOL, CLIENT = output("UserPoolId"), output("ClientId")


def make_user(name):
    password = "Tmp-" + secrets.token_urlsafe(12) + "-9"
    aws("cognito-idp", "admin-create-user", "--user-pool-id", POOL, "--username", name, "--message-action", "SUPPRESS")
    aws("cognito-idp", "admin-set-user-password", "--user-pool-id", POOL, "--username", name, "--password", password, "--permanent")
    auth = aws("cognito-idp", "initiate-auth", "--client-id", CLIENT, "--auth-flow", "USER_PASSWORD_AUTH",
               "--auth-parameters", f"USERNAME={name},PASSWORD={password}")
    return auth["AuthenticationResult"]["IdToken"]


def call(token, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method,
                                 headers={"Authorization": token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


checks, results = [], {}


def check(name, ok, detail=""):
    checks.append((name, ok, detail))
    print(("OK    " if ok else "FALLO ") + name + (f"  [{detail}]" if detail else ""), flush=True)


def judge(label, token):
    runs, jobs = [], []
    for scenario, pct in (("missing", 60), ("price_scale", 30), ("missing", 40)):
        code, run = call(token, "POST", "/api/runs", {"scenario": scenario, "percent": pct})
        assert code == 201, (code, run)
        runs.append(run["run_id"])
    # la misma investigación pedida 5 veces a la vez: debe ser una sola
    ids, lock = [], threading.Lock()

    def ask():
        code, job = call(token, "POST", "/api/jobs", {"run_id": runs[0]})
        with lock:
            ids.append((code, job.get("id")))

    threads = [threading.Thread(target=ask) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    results[label] = {"runs": runs, "job_ids": ids}


if __name__ == "__main__":
    suffix = secrets.token_hex(3)
    users = {"A": f"prueba-a-{suffix}", "B": f"prueba-b-{suffix}"}
    tokens = {}
    try:
        for k, name in users.items():
            tokens[k] = make_user(name)
        t0 = time.time()
        threads = [threading.Thread(target=judge, args=(k, tokens[k])) for k in users]
        [t.start() for t in threads]
        [t.join() for t in threads]
        print(f"ambos jueces terminaron en {time.time() - t0:.1f} s")
        A, B = results["A"], results["B"]

        check("cada juez creó 3 ejecuciones distintas", len(set(A["runs"])) == 3 and len(set(B["runs"])) == 3 and not set(A["runs"]) & set(B["runs"]))
        for k, r in (("A", A), ("B", B)):
            codes = {c for c, _ in r["job_ids"]}
            unique = {i for _, i in r["job_ids"]}
            check(f"juez {k}: 5 peticiones simultáneas de la misma investigación dan 1 sola", codes == {202} and len(unique) == 1, f"códigos={codes}, ids únicos={len(unique)}")
        check("los jueces obtuvieron investigaciones distintas", A["job_ids"][0][1] != B["job_ids"][0][1])

        ova, ovb = call(tokens["A"], "GET", "/api/overview")[1], call(tokens["B"], "GET", "/api/overview")[1]
        seen_a, seen_b = {r["run_id"] for r in ova["runs"]}, {r["run_id"] for r in ovb["runs"]}
        check("la lista de A contiene solo sus ejecuciones", seen_a == set(A["runs"]), f"{len(seen_a)} vistas")
        check("la lista de B contiene solo sus ejecuciones", seen_b == set(B["runs"]), f"{len(seen_b)} vistas")

        a_run, a_job = A["runs"][0], A["job_ids"][0][1]
        check("B no puede leer una ejecución de A", call(tokens["B"], "GET", f"/api/runs/{a_run}")[0] == 404)
        check("B no puede ver la investigación de A", call(tokens["B"], "GET", f"/api/jobs/{a_job}")[0] == 404)
        check("B no puede pedir una investigación sobre una ejecución de A", call(tokens["B"], "POST", "/api/jobs", {"run_id": a_run})[0] == 404)
        check("B no puede anotar la resolución de una ejecución de A", call(tokens["B"], "POST", f"/api/resolve/{a_run}", {"note": "intruso"})[0] == 400)
        check("B no puede reintentar la investigación de A", call(tokens["B"], "POST", f"/api/jobs/{a_job}/retry", {})[0] == 404)

        # las investigaciones terminan y cada una guarda un informe
        for k in "AB":
            job_id = results[k]["job_ids"][0][1]
            status = None
            for _ in range(20):
                status = call(tokens[k], "GET", f"/api/jobs/{job_id}")[1]["status"]
                if status in ("completed", "partial", "failed"):
                    break
                time.sleep(4)
            check(f"juez {k}: su investigación termina", status in ("completed", "partial"), f"estado={status}")
        ra = call(tokens["A"], "GET", f"/api/runs/{a_run}")[1]
        check("el informe de A se asocia a la ejecución de A", len(ra.get("investigations", [])) == 1)

        # banco de pruebas: la última corrida es por usuario
        first_a = call(tokens["A"], "POST", "/api/bench", {})[1]
        second_a = call(tokens["A"], "POST", "/api/bench", {"policy": {"min_coverage": 0.99}})[1]
        first_b = call(tokens["B"], "POST", "/api/bench", {})[1]
        check("banco: A ve cambios entre sus dos corridas", first_a["changes"] == [] and len(second_a["changes"]) >= 1)
        check("banco: la primera corrida de B no hereda la de A", first_b["changes"] == [])
    finally:
        for name in users.values():
            subprocess.run(["aws", "cognito-idp", "admin-delete-user", "--user-pool-id", POOL, "--username", name, "--region", R], capture_output=True)
        print("cuentas temporales borradas")
    failed = [c for c in checks if not c[1]]
    print(f"\n{len(checks) - len(failed)} de {len(checks)} comprobaciones correctas")
    sys.exit(1 if failed else 0)
