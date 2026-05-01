param(
    [string]$ProbeBilibili = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

$env:NO_PROXY = "localhost,127.0.0.1,::1"
$env:no_proxy = $env:NO_PROXY

Add-Type -AssemblyName System.Net.Http

function New-DirectHttpClient {
    $Handler = [System.Net.Http.HttpClientHandler]::new()
    $Handler.UseProxy = $false
    $Client = [System.Net.Http.HttpClient]::new($Handler)
    $Client.Timeout = [TimeSpan]::FromSeconds(60)
    return $Client
}

function Test-Get {
    param(
        [System.Net.Http.HttpClient]$Client,
        [string]$Name,
        [string]$Url
    )

    try {
        $Response = $Client.GetAsync($Url).GetAwaiter().GetResult()
        Write-Host ("{0,-18} {1} {2}" -f $Name, [int]$Response.StatusCode, $Url)
    } catch {
        Write-Host ("{0,-18} ERROR {1}" -f $Name, $_.Exception.Message)
    }
}

$Client = New-DirectHttpClient

Write-Host "LingYiNotebook local health check"
Write-Host "Root: $Root"
Write-Host "NO_PROXY: $env:NO_PROXY"
Write-Host ""

Test-Get $Client "Frontend" "http://localhost:3000"
Test-Get $Client "API health" "http://127.0.0.1:5055/health"
Test-Get $Client "Models" "http://127.0.0.1:5055/api/models"
Test-Get $Client "Credentials" "http://127.0.0.1:5055/api/credentials"
Test-Get $Client "Podcasts" "http://127.0.0.1:5055/api/podcasts/episodes"

if ($ProbeBilibili.Trim()) {
    Write-Host ""
    Write-Host "Bilibili probe"
    $Payload = @{
        url = $ProbeBilibili
        expand_playlist = $true
    } | ConvertTo-Json -Compress
    try {
        $Temp = New-TemporaryFile
        $Utf8NoBom = [System.Text.UTF8Encoding]::new($false)
        [System.IO.File]::WriteAllText($Temp.FullName, $Payload, $Utf8NoBom)
        $Output = & curl.exe --noproxy "*" --silent --show-error `
            --write-out "`nProbe status: %{http_code}`n" `
            --header "Content-Type: application/json" `
            --data-binary "@$($Temp.FullName)" `
            "http://127.0.0.1:5055/api/video-notes/probe"
        Write-Host $Output
    } catch {
        Write-Host ("Probe ERROR: {0}" -f $_.Exception.Message)
    } finally {
        if ($Temp -and (Test-Path $Temp.FullName)) {
            Remove-Item -LiteralPath $Temp.FullName -Force
        }
    }
}

$Client.Dispose()
