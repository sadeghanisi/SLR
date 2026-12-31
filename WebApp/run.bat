@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m WebApp.app
) else (
    python -m WebApp.app
)
exit /b %errorlevel%
