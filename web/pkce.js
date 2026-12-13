// Auxiliares de OAuth 2.0 con PKCE (RFC 7636) para el login administrado de Cognito.
// Se carga en el navegador (window.PKCE) y en Node para las pruebas (module.exports).
(function (root) {
  const b64url = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const random = (n = 32) => b64url(crypto.getRandomValues(new Uint8Array(n)));
  async function challenge(verifier) {
    return b64url(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier)));
  }
  function authorizeUrl(cfg, redirectUri, state, codeChallenge) {
    const q = new URLSearchParams({response_type: 'code', client_id: cfg.clientId, redirect_uri: redirectUri,
      scope: 'openid email', lang: 'es', state, code_challenge: codeChallenge, code_challenge_method: 'S256'});
    return `https://${cfg.domain}/oauth2/authorize?${q}`;
  }
  function logoutUrl(cfg, redirectUri) {
    return `https://${cfg.domain}/logout?${new URLSearchParams({client_id: cfg.clientId, logout_uri: redirectUri})}`;
  }
  // Solo lee la caducidad para decidir cuándo pedir otro login; NO verifica la firma (eso lo hace la API).
  function expiry(jwt) {
    try {
      const payload = JSON.parse(atob(jwt.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
      return typeof payload.exp === 'number' ? payload.exp * 1000 : 0;
    } catch (e) { return 0; }
  }
  const api = {b64url, random, challenge, authorizeUrl, logoutUrl, expiry};
  if (typeof module !== 'undefined') module.exports = api; else root.PKCE = api;
})(typeof window !== 'undefined' ? window : globalThis);
