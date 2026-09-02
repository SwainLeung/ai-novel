param(
    [string]$ProjectId = ''
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$port = 8766
$python = 'D:\AI sites\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }

$listener = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
if (-not $listener) {
    $server = Join-Path $PSScriptRoot 'server.py'
    $argumentLine = '"{0}" --host 127.0.0.1 --port {1}' -f $server, $port
    Start-Process -FilePath $python -ArgumentList $argumentLine -WorkingDirectory $root -WindowStyle Hidden
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        Start-Sleep -Milliseconds 250
        if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) { break }
    }
}
$url = "http://127.0.0.1:$port"
if ($ProjectId) { $url = "$url/?project=$([uri]::EscapeDataString($ProjectId))" }
Start-Process $url
