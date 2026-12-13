<#
.SYNOPSIS
  Comprueba la preview sin crear ejecuciones ni invocar Bedrock: carga del panel, configuracion,
  rechazo sin token y CORS. La lectura autenticada es opcional.
.DESCRIPTION
  Para la lectura autenticada define la variable de entorno SC_ID_TOKEN con un IdToken de Cognito
  (no se pasa por parametro para que no quede en el historial). Nunca se imprime el token.
.EXAMPLE
  .\scripts\check-preview.ps1 -PanelUrl https://main.d2czy28tdv2sn5.amplifyapp.com -ExpectedRegion us-east-2
#>
param(
    [Parameter(Mandatory = $true)][string]$PanelUrl,
    [string]$ApiUrl,
    [string]$Origin,
    [string]$ExpectedRegion
)

$script:failures = 0
function Ok($m)   { Write-Host "[OK]    $m" }
function Warn($m) { Write-Host "[AVISO] $m" }
function Fail($m) { Write-Host "[FALLO] $m"; $script:failures++ }

# Peticion que no lanza en 4xx/5xx: devuelve estado, cabeceras y cuerpo.
function Invoke-Http([string]$Method, [string]$Url, [hashtable]$Headers = @{}) {
    try {
        $r = Invoke-WebRequest -Uri $Url -Method $Method -Headers $Headers -UseBasicParsing -TimeoutSec 20
        $content = $r.Content
        if ($content -is [byte[]]) { $content = [Text.Encoding]::UTF8.GetString($content) }
        return [pscustomobject]@{ Status = [int]$r.StatusCode; Headers = $r.Headers; Body = $content; Error = $null }
    } catch {
        $resp = $_.Exception.Response
        if ($resp) {
            $body = ''
            try { $body = (New-Object IO.StreamReader($resp.GetResponseStream())).ReadToEnd() } catch {}
            $h = @{}
            foreach ($k in $resp.Headers.AllKeys) { $h[$k] = $resp.Headers[$k] }
            return [pscustomobject]@{ Status = [int]$resp.StatusCode; Headers = $h; Body = $body; Error = $null }
        }
        return [pscustomobject]@{ Status = 0; Headers = @{}; Body = ''; Error = $_.Exception.Message }
    }
}

$PanelUrl = $PanelUrl.TrimEnd('/')
if (-not $Origin) { $Origin = ([uri]$PanelUrl).GetLeftPart('Authority') }

# 1. El panel carga
$page = Invoke-Http 'GET' "$PanelUrl/"
if ($page.Error) { Fail "El panel no responde: $($page.Error)" }
elseif ($page.Status -ne 200) { Fail "El panel respondio HTTP $($page.Status)." }
elseif ($page.Body -notmatch 'Silencio Cero') { Fail 'El panel respondio 200 pero no parece SILENCIO CERO.' }
else { Ok 'El panel carga.' }

# 2. Configuracion publicada
$cfg = Invoke-Http 'GET' "$PanelUrl/config.js"
$api = $ApiUrl
if ($cfg.Status -eq 200 -and $cfg.Body -match 'apiBase\s*:\s*"([^"]+)"') {
    if (-not $api) { $api = $Matches[1] }
    $region = if ($cfg.Body -match 'region\s*:\s*"([^"]+)"') { $Matches[1] } else { $null }
    $client = if ($cfg.Body -match 'clientId\s*:\s*"([^"]+)"') { $Matches[1] } else { $null }
    if (-not $client) { Fail 'config.js no define clientId.' }
    elseif ($ExpectedRegion -and $region -ne $ExpectedRegion) { Fail "config.js apunta a la region '$region' (esperada '$ExpectedRegion')." }
    else { Ok "config.js correcto (region $region, API $api)." }
} elseif (-not $api) { Fail 'No se pudo leer config.js ni se indico -ApiUrl.' }
else { Warn 'config.js no disponible; se usa -ApiUrl.' }

if ($api) {
    $api = $api.TrimEnd('/')
    # 3. Sin token se rechaza
    $anon = Invoke-Http 'GET' "$api/api/overview"
    if ($anon.Error) { Fail "La API no responde: $($anon.Error)" }
    elseif ($anon.Status -in 401, 403) { Ok "Sin token se rechaza (HTTP $($anon.Status))." }
    else { Fail "Sin token la API respondio HTTP $($anon.Status); deberia ser 401 o 403." }

    # 4. CORS para el origen previsto
    $pre = Invoke-Http 'OPTIONS' "$api/api/overview" @{ 'Origin' = $Origin; 'Access-Control-Request-Method' = 'GET'; 'Access-Control-Request-Headers' = 'authorization' }
    $allow = $pre.Headers['access-control-allow-origin']
    if ($pre.Status -notin 200, 204) { Fail "La peticion CORS previa respondio HTTP $($pre.Status)." }
    elseif ($allow -ne '*' -and $allow -ne $Origin) { Fail "CORS no permite el origen $Origin (permite '$allow')." }
    else { Ok "CORS permite el origen $Origin." }

    # 5. Lectura autenticada opcional (solo lectura: no crea ejecuciones ni invoca Bedrock)
    if ($env:SC_ID_TOKEN) {
        $auth = Invoke-Http 'GET' "$api/api/overview" @{ 'Authorization' = $env:SC_ID_TOKEN }
        if ($auth.Status -eq 200 -and $auth.Body -match '"baseline"') { Ok 'Lectura autenticada correcta.' }
        elseif ($auth.Status -in 401, 403) { Fail 'El token de SC_ID_TOKEN fue rechazado (vencido o de otro pool).' }
        else { Fail "La lectura autenticada respondio HTTP $($auth.Status)." }
    } else { Warn 'Sin SC_ID_TOKEN: se omite la lectura autenticada.' }
}

if ($script:failures -gt 0) { Write-Host "`n$($script:failures) fallo(s)."; exit 1 }
Write-Host "`nPreview en orden."
exit 0
