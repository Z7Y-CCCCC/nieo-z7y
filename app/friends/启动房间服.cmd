@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
chcp 65001 >nul
title z7y 1.1.0 - Room service
echo 尼尔号 z7y 1.1.0 ^| 可选双人房间服
echo 普通好友联机直接用 F6 的「房间码」即可，无需启动本服务。
echo 此服务只监听本机；异地转发还需自己的 HTTPS 站点，详见「房间服说明.txt」。
echo.
if not exist "room-server.py" goto missing
if not exist "room.py" goto missing
if exist "..\..\runtime\python.exe" (
  "..\..\runtime\python.exe" -I -B -S -u -X utf8 "room-server.py"
  goto finished
)
where.exe py >nul 2>nul
if not errorlevel 1 (
  py -3 -I -B -S -u -X utf8 "room-server.py"
  goto finished
)
where.exe python >nul 2>nul
if errorlevel 1 goto missing
python -I -B -S -u -X utf8 "room-server.py"
:finished
if errorlevel 1 (
  echo 未能正常启动。请检查 Python 版本、口令长度和端口占用。
  pause
  exit /b 1
)
exit /b 0
:missing
echo 请先完整解压房间服小包，确认本机有 Python 3.10 或更高版本。
pause
exit /b 1
