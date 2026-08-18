# 写作仪表盘 — 启动脚本 (PowerShell)
# 右键 → 使用 PowerShell 运行，或双击 .bat 版本

$env:AGNES_API_KEY = "wk-BjrnwQkkj7F1tId7KMTQUnk93gNNuQf7ICrhUZrjvk6339az"

Write-Host "`n  正在启动写作仪表盘..." -ForegroundColor Green
Write-Host "  http://127.0.0.1:8765`n" -ForegroundColor Cyan

Start-Process "http://127.0.0.1:8765"
python "$PSScriptRoot\server.py" --project-id legacy-current
