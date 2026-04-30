$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Stopping LingYiNotebook local services..."

$patterns = @(
    "run_api.py",
    "surreal-commands-worker",
    "next\\dist\\bin\\next",
    "npm-cli.js run dev",
    "next\\dist\\server\\lib\\start-server.js"
)

$processes = Get-CimInstance Win32_Process | Where-Object {
    $cmd = $_.CommandLine
    if (-not $cmd) { return $false }
    if ($cmd -notlike "*$Root*") { return $false }
    foreach ($pattern in $patterns) {
        if ($cmd -like "*$pattern*") { return $true }
    }
    return $false
}

foreach ($process in $processes) {
    try {
        Stop-Process -Id $process.ProcessId -Force
        Write-Host "Stopped process $($process.ProcessId): $($process.Name)"
    } catch {
        Write-Host "Could not stop process $($process.ProcessId): $($_.Exception.Message)"
    }
}

try {
    Set-Location $Root
    docker compose -f docker-compose.yml stop surrealdb | Out-Host
} catch {
    Write-Host "Docker/SurrealDB stop skipped: $($_.Exception.Message)"
}

Write-Host "Done."
