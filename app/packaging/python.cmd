@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PYTHON_CMD="
if exist "C:\Espressif\tools\python\python.exe" if exist "C:\Espressif\tools\python\DLLs\_tkinter.pyd" set "PYTHON_CMD=C:\Espressif\tools\python\python.exe"
if not defined PYTHON_CMD if exist "%LOCALAPPDATA%\Programs\Python\Python313\DLLs\_tkinter.pyd" set "PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined PYTHON_CMD if exist "%LOCALAPPDATA%\Programs\Python\Python312\DLLs\_tkinter.pyd" set "PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PYTHON_CMD if exist "%LOCALAPPDATA%\Programs\Python\Python311\DLLs\_tkinter.pyd" set "PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not defined PYTHON_CMD if exist "%ProgramFiles%\Python313\DLLs\_tkinter.pyd" set "PYTHON_CMD=%ProgramFiles%\Python313\python.exe"
if not defined PYTHON_CMD if exist "%ProgramFiles%\Python312\DLLs\_tkinter.pyd" set "PYTHON_CMD=%ProgramFiles%\Python312\python.exe"
if not defined PYTHON_CMD if exist "%ProgramFiles%\Python311\DLLs\_tkinter.pyd" set "PYTHON_CMD=%ProgramFiles%\Python311\python.exe"
if defined PYTHON_CMD if not exist "%PYTHON_CMD%" set "PYTHON_CMD="
if not defined PYTHON_CMD set "PYTHON_CMD=%~dp0..\..\runtime\python.exe"
"%PYTHON_CMD%" -I -S -B -X utf8 -u %*
exit /b %errorlevel%
