param(
    [switch]$SkipDocker
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Logs = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $Logs | Out-Null
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

$LocalNoProxyEntries = @("localhost", "127.0.0.1", "::1")
$ExistingNoProxy = @()
if (-not [string]::IsNullOrWhiteSpace($env:NO_PROXY)) {
    $ExistingNoProxy = $env:NO_PROXY.Split(",") | ForEach-Object { $_.Trim() } | Where-Object { $_ }
}
foreach ($Entry in $LocalNoProxyEntries) {
    if ($ExistingNoProxy -notcontains $Entry) {
        $ExistingNoProxy += $Entry
    }
}
$env:NO_PROXY = $ExistingNoProxy -join ","
$env:no_proxy = $env:NO_PROXY
if ($env:HTTP_PROXY -or $env:HTTPS_PROXY -or $env:http_proxy -or $env:https_proxy) {
    Write-Host "Proxy detected. Local services will bypass proxy via NO_PROXY=$env:NO_PROXY"
}

function Require-Command {
    param([string]$Name, [string]$Hint)
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "$Name was not found. $Hint"
    }
}

function Start-LoggedProcess {
    param(
        [string]$Name,
        [string]$WorkingDirectory,
        [string]$Command
    )
    $LogFile = Join-Path $Logs "$Name.log"
    $Wrapped = "Set-Location `"$WorkingDirectory`"; $Command *> `"$LogFile`""
    Start-Process -FilePath "powershell" `
        -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", $Wrapped) `
        -WindowStyle Hidden | Out-Null
    Write-Host "$Name started. Log: $LogFile"
}

Set-Location $Root

Require-Command "uv" "Install uv from https://docs.astral.sh/uv/."
Require-Command "npm" "Install Node.js LTS from https://nodejs.org/."
Require-Command "ffmpeg" "Install ffmpeg and add it to PATH."
if (-not $SkipDocker) {
    Require-Command "docker" "Install Docker Desktop and make sure it is running."
}

if (-not (Test-Path (Join-Path $Root ".env")) -and (Test-Path (Join-Path $Root ".env.example"))) {
    Copy-Item -Path (Join-Path $Root ".env.example") -Destination (Join-Path $Root ".env")
    (Get-Content (Join-Path $Root ".env")) -replace "ws://surrealdb:8000/rpc", "ws://localhost:8000/rpc" | Set-Content -Encoding UTF8 (Join-Path $Root ".env")
    Write-Host ".env created from .env.example. Review model keys before production use."
}

Write-Host "Installing backend dependencies..."
uv sync
if ($LASTEXITCODE -ne 0) { throw "uv sync failed." }

Write-Host "Installing frontend dependencies..."
Push-Location (Join-Path $Root "frontend")
npm install --cache .npm-cache
if ($LASTEXITCODE -ne 0) { throw "npm install failed." }
Pop-Location

if (-not $SkipDocker) {
    Write-Host "Starting SurrealDB..."
    docker compose -f docker-compose.yml up -d surrealdb
    if ($LASTEXITCODE -ne 0) { throw "Failed to start SurrealDB. Start Docker Desktop and rerun this script." }
    Start-Sleep -Seconds 3
}

Start-LoggedProcess -Name "api" -WorkingDirectory $Root -Command "uv run --env-file .env run_api.py"
Start-Sleep -Seconds 3
Start-LoggedProcess -Name "worker" -WorkingDirectory $Root -Command "uv run --env-file .env surreal-commands-worker --import-modules commands"
Start-Sleep -Seconds 2
Start-LoggedProcess -Name "frontend" -WorkingDirectory (Join-Path $Root "frontend") -Command "npm run dev"

Write-Host ""
Write-Host "LingYiNotebook is starting."
Write-Host "Frontend: http://localhost:3000"
Write-Host "API:      http://localhost:5055"
Write-Host "Docs:     http://localhost:5055/docs"
Write-Host "Logs:     $Logs"
