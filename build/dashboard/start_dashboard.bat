@echo off
chcp 65001 >nul
title 长生纪 — 写作仪表盘
echo.
echo   正在启动写作仪表盘...
echo.
start "" http://127.0.0.1:8765
python "%~dp0server.py" --project-id legacy-current
echo.
pause
