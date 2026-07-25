@echo off
REM 启动Dashboard（带稳定性保护）
cd /d "%~dp0"
set PORT=8765

:CHECK
echo [%date% %time%] Starting Dashboard...
python dashboard_server.py
if %ERRORLEVEL% NEQ 0 (
    echo [%date% %time%] Server exited with code %ERRORLEVEL%. Restarting in 3s...
    timeout /t 3 /nobreak >nul
    goto CHECK
)
