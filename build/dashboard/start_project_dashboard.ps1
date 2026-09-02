param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[A-Za-z0-9._-]+$')]
    [string]$ProjectId
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = (Get-Command python -ErrorAction Stop).Source
$runtimeJson = & $python (Join-Path $root 'build\scripts\project_dashboard_runtime.py') prepare $ProjectId
if ($LASTEXITCODE -ne 0) { throw "Unable to prepare Dashboard runtime for $ProjectId" }
$runtime = ($runtimeJson | ConvertFrom-Json).runtime
$port = [int]$runtime.port
$url = "http://127.0.0.1:$port"

$reuse = $false
try {
    $current = Invoke-RestMethod -Uri "$url/api/project/current" -TimeoutSec 2
    $reuse = $current.project_id -eq $ProjectId
} catch { }

if (-not $reuse) {
    $server = Join-Path $root 'build\dashboard\server.py'
    $arguments = '"{0}" --project-id {1} {2}' -f $server, $ProjectId, $port
    Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden
    for ($attempt = 0; $attempt -lt 24; $attempt++) {
        Start-Sleep -Milliseconds 250
        try {
            $current = Invoke-RestMethod -Uri "$url/api/project/current" -TimeoutSec 2
            if ($current.project_id -eq $ProjectId) { $reuse = $true; break }
        } catch { }
    }
}

if (-not $reuse) { throw "Dashboard failed to start for $ProjectId on port $port" }
Start-Process $url
