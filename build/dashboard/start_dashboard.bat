@echo off
chcp 65001 >nul
title AI Novel — nd260830 写作仪表盘
echo.
echo   旧书已归档，正在启动 nd260830 写作仪表盘...
echo.
powershell -ExecutionPolicy Bypass -File "%~dp0start_project_dashboard.ps1" -ProjectId nd260830
echo.
pause
