<#
.SYNOPSIS
  Diagnostico de AWS para Windows: CLI, sesion (STS), perfil, region y endpoints.
.DESCRIPTION
  No imprime secretos ni inicia sesion salvo que se pida con -Login. La inspeccion de recursos
  (-Resources) es solo lectura. Devuelve 0 si todo esta bien y 1 si hay algun fallo.
.EXAMPLE
  .\scripts\doctor.ps1 -ExpectedAccount 492715478720 -ExpectedRegion us-east-2 -Resources
#>
param(
    [string]$ExpectedAccount,
    [string]$ExpectedRegion,
    [string]$Profile,
    [switch]$Login,
    [switch]$Resources,
    [string]$Aws = 'aws',
    [string]$StackName = 'silencio-skeleton',
    [string]$FunctionName = 'silencio-cero-api'
)

$script:failures = 0
function Ok($m)    { Write-Host "[OK]    $m" }
function Warn($m)  { Write-Host "[AVISO] $m" }
function Fail($m)  { Write-Host "[FALLO] $m"; $script:failures++ }

# Ejecuta aws y devuelve salida, texto de error y codigo, sin lanzar excepciones.
function Invoke-Aws([string[]]$ArgList) {
    $all = @()
    if ($Profile) { $all += @('--profile', $Profile) }
    $all += $ArgList
    $text = & $Aws @all 2>&1 | ForEach-Object { "$_" }
    [pscustomobject]@{ Code = $LASTEXITCODE; Text = ($text -join "`n") }
}

# Distingue sesion, conexion, permisos y recursos inexistentes.
function Get-ErrorKind([string]$Text) {
    if ($Text -match 'Unable to locate credentials|ExpiredToken|expired|InvalidClientTokenId|SignatureDoesNotMatch|not logged in|login') { return 'sesion' }
    if ($Text -match 'Could not connect|EndpointConnectionError|Connection refused|timed out|Name or service not known|ConnectTimeout') { return 'conexion' }
    if ($Text -match 'AccessDenied|not authorized|UnauthorizedOperation|AccessDeniedException') { return 'permisos' }
    if ($Text -match 'does not exist|ResourceNotFound|NotFoundException|ValidationError.*not exist') { return 'inexistente' }
    return 'desconocido'
}

function Report-Error([string]$What, [string]$Text) {
    switch (Get-ErrorKind $Text) {
        'sesion'      { Fail "$What`: sesion ausente o vencida. Inicia sesion con 'aws login' (o usa -Login)." }
        'conexion'    { Fail "$What`: no hay conexion con el endpoint. Revisa red, proxy o AWS_ENDPOINT_URL." }
        'permisos'    { Fail "$What`: permisos insuficientes (la sesion es valida, el recurso puede existir)." }
        'inexistente' { Warn "$What`: el recurso no existe en esta cuenta y region." }
        default       { Fail "$What`: error no clasificado. Primera linea: $(($Text -split "`n")[0])" }
    }
}

# 1. CLI
if (-not (Get-Command $Aws -ErrorAction SilentlyContinue)) {
    Fail "No se encontro la CLI de AWS ('$Aws'). Instalala y vuelve a ejecutar."
    exit 1
}
$v = Invoke-Aws @('--version')
if ($v.Code -eq 0) { Ok "CLI: $(($v.Text -split "`n")[0])" } else { Fail "La CLI no responde a --version." }

# 2. Endpoint personalizado (por ejemplo un emulador). Se muestra la URL, nunca credenciales.
if ($env:AWS_ENDPOINT_URL) { Warn "Endpoint personalizado activo: $($env:AWS_ENDPOINT_URL). Los resultados no corresponden a la cuenta real." }

# 3. Perfil
$profileName = if ($Profile) { $Profile } elseif ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { 'default' }
Ok "Perfil: $profileName"

# 4. Region
$region = $env:AWS_REGION
if (-not $region) { $region = $env:AWS_DEFAULT_REGION }
if (-not $region) {
    $r = Invoke-Aws @('configure', 'get', 'region')
    if ($r.Code -eq 0) { $region = $r.Text.Trim() }
}
if (-not $region) { Fail 'No hay region configurada (AWS_REGION o aws configure).' }
elseif ($ExpectedRegion -and $region -ne $ExpectedRegion) { Fail "Region inesperada: '$region' (esperada '$ExpectedRegion')." }
else { Ok "Region: $region" }

# 5. Sesion
$session = $false
$sts = Invoke-Aws @('sts', 'get-caller-identity', '--output', 'json')
if ($sts.Code -ne 0 -and $Login -and (Get-ErrorKind $sts.Text) -eq 'sesion') {
    Warn 'Iniciando sesion interactiva (-Login)...'
    & $Aws login
    $sts = Invoke-Aws @('sts', 'get-caller-identity', '--output', 'json')
}
if ($sts.Code -eq 0) {
    try {
        $id = $sts.Text | ConvertFrom-Json
        $session = $true
        $tail = $id.Account.Substring([Math]::Max(0, $id.Account.Length - 4))
        if ($ExpectedAccount -and $id.Account -ne $ExpectedAccount) { Fail "Cuenta inesperada: termina en $tail (se esperaba una terminada en $($ExpectedAccount.Substring([Math]::Max(0, $ExpectedAccount.Length - 4))))." }
        else { Ok "Sesion valida; cuenta terminada en $tail." }
    } catch { Fail 'STS respondio con un formato inesperado.' }
} else { Report-Error 'Sesion (STS)' $sts.Text }

# 6. Recursos del proyecto (solo lectura)
if ($Resources) {
    if (-not $session) { Warn 'Se omite la inspeccion de recursos: no hay sesion valida.' }
    else {
        $stack = Invoke-Aws @('cloudformation', 'describe-stacks', '--stack-name', $StackName, '--query', 'Stacks[0].StackStatus', '--output', 'text')
        if ($stack.Code -eq 0) {
            $status = $stack.Text.Trim()
            if ($status -match 'COMPLETE$' -and $status -notmatch 'ROLLBACK|DELETE') { Ok "Stack ${StackName}: $status" } else { Fail "Stack ${StackName} en estado $status" }
        } else { Report-Error "Stack $StackName" $stack.Text }
        $fn = Invoke-Aws @('lambda', 'get-function-configuration', '--function-name', $FunctionName, '--query', 'State', '--output', 'text')
        if ($fn.Code -eq 0) { if ($fn.Text.Trim() -eq 'Active') { Ok "Lambda ${FunctionName}: Active" } else { Fail "Lambda ${FunctionName}: estado $($fn.Text.Trim())" } }
        else { Report-Error "Lambda $FunctionName" $fn.Text }
    }
}

if ($script:failures -gt 0) { Write-Host "`n$($script:failures) fallo(s)."; exit 1 }
Write-Host "`nTodo en orden."
exit 0
