param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[A-Za-z0-9._-]+$')]
    [string]$ProjectId
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$profile = Join-Path $root "projects\$ProjectId\config\project.$ProjectId.json"
if (-not (Test-Path -LiteralPath $profile)) { throw "Unknown project-v2 project_id: $ProjectId" }
$launcher = Join-Path $PSScriptRoot 'start_project_dashboard.ps1'
$desktop = [Environment]::GetFolderPath('Desktop')
$shortcutPath = Join-Path $desktop "AI Novel - $ProjectId Dashboard.lnk"
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = (Join-Path $PSHOME 'powershell.exe')
$shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$launcher`" -ProjectId `"$ProjectId`""
$shortcut.WorkingDirectory = $root
$shortcut.Description = "Open the current runtime Dashboard for $ProjectId (port resolved dynamically)"
$shortcut.IconLocation = "$env:SystemRoot\System32\shell32.dll,13"
$shortcut.Save()
Write-Output $shortcutPath
