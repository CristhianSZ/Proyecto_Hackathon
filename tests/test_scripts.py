"""Pruebas de los scripts de PowerShell con respuestas simuladas (solo Windows)."""
import json
import os
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAKE_AWS = r"""@echo off
if "%1"=="--version" goto version
if "%1"=="configure" goto configure
if "%FAKE_MODE%"=="expired" goto expired
if "%FAKE_MODE%"=="noconnect" goto noconnect
if "%1"=="sts" goto sts
if "%1"=="cloudformation" goto cfn
if "%1"=="lambda" goto lam
exit /b 1
:version
echo aws-cli/2.0.0 Python/3 Windows/11
exit /b 0
:configure
echo us-east-2
exit /b 0
:expired
echo Unable to locate credentials. You can configure credentials by running "aws configure". 1>&2
exit /b 253
:noconnect
echo Could not connect to the endpoint URL: "http://localhost:4566/" 1>&2
exit /b 255
:sts
if "%FAKE_MODE%"=="wrongaccount" goto wrong
echo {"UserId":"AIDASECRETUSER","Account":"492715478720","Arn":"arn:aws:iam::492715478720:user/x"}
exit /b 0
:wrong
echo {"UserId":"AIDASECRETUSER","Account":"111111118888","Arn":"arn:aws:iam::111111118888:user/x"}
exit /b 0
:cfn
if "%FAKE_MODE%"=="denied" goto denied
if "%FAKE_MODE%"=="missing" goto missing
echo UPDATE_COMPLETE
exit /b 0
:denied
echo An error occurred (AccessDenied) when calling the DescribeStacks operation: User is not authorized 1>&2
exit /b 254
:missing
echo An error occurred (ValidationError) when calling the DescribeStacks operation: Stack with id x does not exist 1>&2
exit /b 254
:lam
echo Active
exit /b 0
"""


def powershell(script, *args, env=None):
    full_env = {**os.environ, **(env or {})}
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts" / script), *args],
                          capture_output=True, text=True, env=full_env, timeout=120)


@unittest.skipUnless(os.name == "nt", "Los scripts son para Windows")
class DoctorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.aws = Path(cls.dir.name) / "aws.cmd"
        cls.aws.write_text(FAKE_AWS, encoding="ascii")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def run_doctor(self, mode, *extra, env=None):
        return powershell("doctor.ps1", "-Aws", str(self.aws), "-ExpectedAccount", "492715478720", "-ExpectedRegion", "us-east-2",
                          *extra, env={"FAKE_MODE": mode, "AWS_REGION": "", "AWS_DEFAULT_REGION": "", **(env or {})})

    def test_ok_without_secrets(self):
        r = self.run_doctor("ok", "-Resources")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("cuenta terminada en 8720", r.stdout)
        self.assertNotIn("AIDASECRETUSER", r.stdout + r.stderr)
        self.assertNotIn("492715478720", r.stdout)

    def test_expired_session_is_reported_as_session(self):
        r = self.run_doctor("expired", "-Resources")
        self.assertEqual(r.returncode, 1)
        self.assertIn("sesion ausente o vencida", r.stdout)
        self.assertIn("Se omite la inspeccion de recursos", r.stdout)

    def test_connection_error_is_not_a_session_error(self):
        r = self.run_doctor("noconnect")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no hay conexion", r.stdout)
        self.assertNotIn("sesion ausente", r.stdout)

    def test_wrong_account_and_region(self):
        r = self.run_doctor("wrongaccount")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Cuenta inesperada", r.stdout)
        r = powershell("doctor.ps1", "-Aws", str(self.aws), "-ExpectedRegion", "eu-west-1", env={"FAKE_MODE": "ok", "AWS_REGION": "us-east-2"})
        self.assertIn("Region inesperada", r.stdout)

    def test_permissions_and_missing_resource_are_distinguished(self):
        denied = self.run_doctor("denied", "-Resources")
        self.assertEqual(denied.returncode, 1)
        self.assertIn("permisos insuficientes", denied.stdout)
        missing = self.run_doctor("missing", "-Resources")
        self.assertIn("el recurso no existe", missing.stdout)
        self.assertNotIn("permisos insuficientes", missing.stdout)

    def test_custom_endpoint_is_flagged(self):
        r = self.run_doctor("ok", env={"AWS_ENDPOINT_URL": "http://localhost:4566"})
        self.assertIn("Endpoint personalizado", r.stdout)

    def test_missing_cli(self):
        r = powershell("doctor.ps1", "-Aws", "aws-que-no-existe-xyz")
        self.assertEqual(r.returncode, 1)
        self.assertIn("No se encontro la CLI", r.stdout)


class FakePreview(BaseHTTPRequestHandler):
    good = True

    def log_message(self, *a):
        pass

    def reply(self, status, body="", headers=None):
        data = body.encode()
        self.send_response(status)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        base = f"http://127.0.0.1:{self.server.server_port}"
        if self.path == "/":
            return self.reply(200, "<title>Silencio Cero</title>")
        if self.path == "/config.js":
            return self.reply(200, f'window.CONFIG={{apiBase:"{base}",region:"us-east-2",clientId:"abc"}};')
        if self.path.startswith("/oauth2/authorize"):
            if "redirect_uri=https://sitio-no-registrado" in self.path or not self.good:
                return self.reply(302, "", {"Location": "/error?error=redirect_mismatch"})
            return self.reply(302, "", {"Location": "/login?client_id=abc"})
        if self.path == "/api/overview":
            if not self.good:
                return self.reply(200, "{}")
            if self.headers.get("Authorization") == "token-valido":
                return self.reply(200, '{"baseline": {}}')
            return self.reply(401, '{"message":"Unauthorized"}')
        self.reply(404)

    def do_OPTIONS(self):
        self.reply(204, "", {"Access-Control-Allow-Origin": "*"} if self.good else {})


@unittest.skipUnless(os.name == "nt", "Los scripts son para Windows")
class CheckPreviewTests(unittest.TestCase):
    def serve(self, good):
        FakePreview.good = good
        server = HTTPServer(("127.0.0.1", 0), FakePreview)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_port}"

    def test_good_preview_and_optional_authenticated_read(self):
        url = self.serve(True)
        r = powershell("check-preview.ps1", "-PanelUrl", url, "-ExpectedRegion", "us-east-2", env={"SC_ID_TOKEN": ""})
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("Sin token se rechaza (HTTP 401)", r.stdout)
        self.assertIn("se omite la lectura autenticada", r.stdout)
        r = powershell("check-preview.ps1", "-PanelUrl", url, env={"SC_ID_TOKEN": "token-valido"})
        self.assertIn("Lectura autenticada correcta", r.stdout)
        self.assertNotIn("token-valido", r.stdout)
        r = powershell("check-preview.ps1", "-PanelUrl", url, env={"SC_ID_TOKEN": "otro"})
        self.assertEqual(r.returncode, 1)
        self.assertIn("rechazado", r.stdout)

    def test_open_api_and_missing_cors_fail(self):
        r = powershell("check-preview.ps1", "-PanelUrl", self.serve(False), env={"SC_ID_TOKEN": ""})
        self.assertEqual(r.returncode, 1)
        self.assertIn("deberia ser 401 o 403", r.stdout)
        self.assertIn("CORS no permite", r.stdout)

    def test_managed_login_is_checked_when_configured(self):
        url = self.serve(True)
        r = powershell("check-preview.ps1", "-PanelUrl", url, "-AuthBase", url, env={"SC_ID_TOKEN": ""})
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("acepta el origen del panel", r.stdout)
        self.assertIn("Se rechaza una redireccion no registrada", r.stdout)
        broken = powershell("check-preview.ps1", "-PanelUrl", self.serve(False), "-AuthBase", f"http://127.0.0.1:{self.free_port()}", env={"SC_ID_TOKEN": ""})
        self.assertIn("no responde", broken.stdout)

    @staticmethod
    def free_port():
        import socket
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    def test_wrong_region_and_unreachable_panel(self):
        r = powershell("check-preview.ps1", "-PanelUrl", self.serve(True), "-ExpectedRegion", "eu-west-1", env={"SC_ID_TOKEN": ""})
        self.assertIn("esperada 'eu-west-1'", r.stdout)
        r = powershell("check-preview.ps1", "-PanelUrl", "http://127.0.0.1:1", "-ApiUrl", "http://127.0.0.1:1", env={"SC_ID_TOKEN": ""})
        self.assertEqual(r.returncode, 1)
        self.assertIn("no responde", r.stdout)


if __name__ == "__main__":
    unittest.main()
