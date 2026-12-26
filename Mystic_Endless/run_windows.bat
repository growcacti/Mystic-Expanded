@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" play.py %*
) else (
    py play.py %*
)
if errorlevel 1 pause
