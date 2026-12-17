@echo off
setlocal
cd /d "%~dp0"
if not exist app.py goto fail
if not exist .venv\Scripts\python.exe (
  where py >nul 2>&1
  if errorlevel 1 (python -m venv .venv) else (py -m venv .venv)
  if errorlevel 1 goto fail
)
.venv\Scripts\python.exe -c "import fastapi,uvicorn,httpx" >nul 2>&1
if errorlevel 1 (
  .venv\Scripts\python.exe -m pip install -r requirements.txt
  if errorlevel 1 goto fail
)
echo Open http://127.0.0.1:8000/ in your browser.
echo Press Ctrl+C to stop.
.venv\Scripts\python.exe app.py
pause
exit /b
:fail
echo Installation failed. Check Python and README.txt.
pause
exit /b 1
