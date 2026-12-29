# Windows development launcher for an existing local CYOM installation.
[CmdletBinding()]
param([switch]$Restart, [switch]$EnableAI, [switch]$Build, [switch]$LocalMail)
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:LOCALAPPDATA 'CYOM'
$backend = Join-Path $PSScriptRoot 'backend'
$web = Join-Path $PSScriptRoot 'apps\web'
$python = Join-Path $backend '.venv\Scripts\python.exe'
$data = Join-Path $dir 'data'
$control = Join-Path (Split-Path ((Get-Content "$data\postmaster.opts" -First 1).Split('"')[0].Trim())) 'pg_ctl.exe'
function Read-CyomSecret($name) {
    $secret = Get-Content "$dir\$name.dpapi" | ConvertTo-SecureString
    [Net.NetworkCredential]::new('cyom', $secret).Password
}
function Wait-CyomUrl($url) {
    foreach ($attempt in 1..30) {
        try {
            if ((Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200) { return }
        } catch { Start-Sleep 1 }
    }
    throw "Health check failed for $url. Check logs in $dir."
}
function Start-CyomService($name,$exe,$arguments,$cwd) {
    $process = Start-Process -FilePath $exe -ArgumentList $arguments -WorkingDirectory $cwd -WindowStyle Hidden -PassThru -RedirectStandardError "$dir\$name.err.log" -RedirectStandardOutput "$dir\$name.out.log"
    $process.Id | Set-Content "$dir\$name.pid"
}
function Get-CyomService($name) {
    if (!(Test-Path "$dir\$name.pid")) { return }
    $number = [int](Get-Content "$dir\$name.pid")
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$number"
    if (!$proc) { return }
    $match = @{api='uvicorn cyom.api:app';worker='cyom.processor';web='next/dist/bin/next start'}
    if (!$proc.CommandLine.Contains($match[$name])) { throw "Unexpected process for $name. Check $dir\$name.pid" }
    return $proc
}
if ($Build -or $EnableAI -or $LocalMail) { $Restart = $true }
$saved = @{}
foreach ($name in 'DATABASE_URL','WEB_ORIGIN','CYOM_LOCAL_MAIL','SMTP_HOST','SMTP_USER','SMTP_PASSWORD','SMTP_PORT','MAIL_FROM','CYOM_GOOGLE_CLIENT_ID','CYOM_GOOGLE_CLIENT_SECRET','CYOM_OIDC_SESSION_KEY','CYOM_VISION_KEY','CYOM_EMBEDDING_KEY','CYOM_AI_EXTRACTION','CYOM_VISION_MODEL','CYOM_VISION_URL','CYOM_EMBEDDING_MODEL','CYOM_EMBEDDING_URL') {
    $saved[$name] = [Environment]::GetEnvironmentVariable($name)
    [Environment]::SetEnvironmentVariable($name,$null)
}
Push-Location $backend
try {
    & $control -D $data status *> $null
    if ($LASTEXITCODE -ne 0) {
        & $control -D $data -l "$dir\postgres.log" -o "-p 15432 -h 127.0.0.1" -w start
        if ($LASTEXITCODE) { throw 'Could not start CYOM PostgreSQL' }
    }
    if ($Restart) {
        foreach ($name in 'web','worker','api') {
            $proc = Get-CyomService $name
            if ($proc) {
                Get-CimInstance Win32_Process -Filter "ParentProcessId=$($proc.ProcessId)" |
                    Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine.Contains($python) } |
                    ForEach-Object { Stop-Process -Id $_.ProcessId }
                if (Get-Process -Id $proc.ProcessId -ErrorAction SilentlyContinue) { Stop-Process -Id $proc.ProcessId }
            }
        }
        Start-Sleep 1
    }
    if (!(Get-CyomService web)) {
        if ($Build -or !(Test-Path "$web\.next\BUILD_ID")) {
            & npm.cmd --prefix $web run build
            if ($LASTEXITCODE) { throw 'Frontend build failed' }
        }
        Start-CyomService web (Get-Command node.exe).Source 'node_modules/next/dist/bin/next start --hostname 127.0.0.1' $web
    }
    $env:DATABASE_URL = "postgresql://cyom:$(Read-CyomSecret pass)@127.0.0.1:15432/cyom"
    & $python -m cyom.migrate
    if ($LASTEXITCODE) { throw 'Database migration failed' }
    if ($EnableAI) { . "$dir\Use-CyomOpenAI.ps1" }
    if (!(Get-CyomService worker)) { Start-CyomService worker $python '-m cyom.processor' $backend }
    if (!(Get-CyomService api)) {
        $env:WEB_ORIGIN='http://localhost:3000'
        if (Test-Path "$dir\google-local.dpapi") {
            $google = Read-CyomSecret google-local | ConvertFrom-Json
            $env:CYOM_GOOGLE_CLIENT_ID=$google.client_id
            $env:CYOM_GOOGLE_CLIENT_SECRET=$google.client_secret
            $env:CYOM_OIDC_SESSION_KEY=$google.session
        }
        if ($LocalMail) { $env:CYOM_LOCAL_MAIL='1' }
        elseif (Test-Path "$dir\gmail.dpapi") {
            $env:SMTP_HOST='smtp.gmail.com'
            $env:SMTP_PORT='465'
            $env:SMTP_USER=(Get-Content "$dir\smtp-user.txt" -First 1).Trim()
            $env:MAIL_FROM="CYOM <$env:SMTP_USER>"
            $env:SMTP_PASSWORD=Read-CyomSecret gmail
        }
        Start-CyomService api $python '-m uvicorn cyom.api:app --host 127.0.0.1 --port 8000 --no-access-log' $backend
    }
    Wait-CyomUrl 'http://127.0.0.1:8000/health'
    Wait-CyomUrl 'http://localhost:3000/api/auth/provider/available'
    Wait-CyomUrl 'http://localhost:3000/'
    foreach ($name in 'api','worker','web') {
        if (!(Get-CyomService $name)) { throw "$name stopped. See $dir\$name.err.log" }
    }
    Write-Output 'CYOM running at http://localhost:3000'
} finally {
    Pop-Location
    foreach ($name in $saved.Keys) { [Environment]::SetEnvironmentVariable($name,$saved[$name]) }
}
