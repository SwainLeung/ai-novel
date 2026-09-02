@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_new_novel_studio.ps1" -ProjectId "%~1"
