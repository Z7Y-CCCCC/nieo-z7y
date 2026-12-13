@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0" || exit /b 1
if not exist "z7y\z7y.cmd" (
 echo 请把完整备份全部解压，并让本文件与 z7y 文件夹放在一起。
 pause
 exit /b 1
)
set "CHECK="
if "%~1"=="--check-start" set "CHECK=--check-start"
cd /d "z7y" || exit /b 1
if not exist "..\版本资料\启动辅助.py" goto original
if not exist "app\packaging\python.cmd" goto original
title z7y 1.1.0
if not defined CHECK echo 尼尔号 · z7y 版本　正在打开启动器，请保留此窗口。
call "app\packaging\python.cmd" "..\版本资料\启动辅助.py" %CHECK%
if errorlevel 70 goto original
if defined CHECK exit /b %errorlevel%
if errorlevel 1 goto original
exit /b 0
:original
call "z7y.cmd" %CHECK%
exit /b %errorlevel%
