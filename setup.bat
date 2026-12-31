@echo off
setlocal
cd /d "%~dp0" || exit /b 1
python --version || goto failed
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto failed
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt || goto failed
"%PY%" -m pip check || goto failed
"%PY%" -c "import tkinter, flask, pymupdf, pymupdf4llm, pdfplumber, openpyxl, WebApp.app, slr_gui; assert callable(pymupdf4llm.to_markdown)" || goto failed
echo Setup complete. Run launch_gui.bat or WebApp\run.bat.
exit /b 0

:failed
echo Setup failed. Check the Python or installation error above.
exit /b 1
