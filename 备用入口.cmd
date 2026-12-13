@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
call "app\packaging\python.cmd" "app\packaging\fallback.py"
pause
