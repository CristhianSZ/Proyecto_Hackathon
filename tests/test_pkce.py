"""Pruebas de web/pkce.js con Node (se omiten si Node no está instalado)."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCRIPT = r"""
const P = require('./web/pkce.js');
(async () => {
  const cfg = {domain: 'auth.example.com', clientId: 'cid'};
  const jwt = (exp) => 'x.' + Buffer.from(JSON.stringify({exp})).toString('base64url') + '.y';
  const v = P.random(48), w = P.random(48);
  console.log(JSON.stringify({
    // vector de la RFC 7636, apéndice B
    rfc: await P.challenge('dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'),
    verifierLen: v.length, differs: v !== w, urlSafe: /^[A-Za-z0-9_-]+$/.test(v),
    url: P.authorizeUrl(cfg, 'https://app.example.com/', 'st', 'ch'),
    logout: P.logoutUrl(cfg, 'https://app.example.com/'),
    expOk: P.expiry(jwt(1893456000)), expBad: [P.expiry('basura'), P.expiry('a.b.c'), P.expiry(jwt('x'))],
  }));
})();
"""


@unittest.skipUnless(shutil.which("node"), "Node no está instalado")
class PkceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = subprocess.run(["node", "-e", SCRIPT], cwd=ROOT, capture_output=True, text=True, timeout=30)
        assert out.returncode == 0, out.stderr
        cls.r = json.loads(out.stdout)

    def test_challenge_matches_rfc7636_vector(self):
        self.assertEqual(self.r["rfc"], "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM")

    def test_verifier_is_random_and_url_safe_with_valid_length(self):
        self.assertTrue(43 <= self.r["verifierLen"] <= 128)
        self.assertTrue(self.r["differs"] and self.r["urlSafe"])

    def test_authorize_url_uses_code_flow_and_s256_without_secrets(self):
        url = self.r["url"]
        for part in ("https://auth.example.com/oauth2/authorize?", "response_type=code", "client_id=cid", "code_challenge_method=S256",
                     "code_challenge=ch", "state=st", "scope=openid+email", "lang=es", "redirect_uri=https%3A%2F%2Fapp.example.com%2F"):
            self.assertIn(part, url)
        self.assertNotIn("client_secret", url)
        self.assertIn("https://auth.example.com/logout?", self.r["logout"])

    def test_expiry_is_read_and_bad_tokens_count_as_expired(self):
        self.assertEqual(self.r["expOk"], 1893456000 * 1000)
        self.assertEqual(self.r["expBad"], [0, 0, 0])


if __name__ == "__main__":
    unittest.main()
