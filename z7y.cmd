@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
chcp 65001 >nul
title z7y 1.0.0
if "%~1"=="--check-start" goto check
echo 尼尔号 · z7y 版本　正在打开启动器，请保留此窗口。
call "app\packaging\python.cmd" "app\packaging\desktop.py"
if errorlevel 1 goto fallback
exit /b 0
:check
call "app\packaging\python.cmd" "app\packaging\desktop.py" --check-start
exit /b %errorlevel%
:fallback
echo Cannot open desktop panel. Starting console menu.
call "app\packaging\python.cmd" "app\packaging\fallback.py"
if errorlevel 1 pause
exit /b %errorlevel%
