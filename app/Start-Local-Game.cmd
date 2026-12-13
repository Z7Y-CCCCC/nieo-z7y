@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
call "packaging\python.cmd" "native-check\no-reboot\start-local-game.py"
if errorlevel 1 pause
