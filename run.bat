@echo off
setlocal
echo ====================================================
echo Starting PDF2MD Web Application Server...
echo ====================================================

set "SCRIPT_DIR=%~dp0"
set "PROJECT_ROOT=%SCRIPT_DIR%.."
set "PYTHONPATH=%PROJECT_ROOT%;%SCRIPT_DIR%;%PYTHONPATH%"
set "VENV_PYTHON=%SCRIPT_DIR%.venv\Scripts\python.exe"

if not exist "%VENV_PYTHON%" (
    echo Error: Virtual environment python not found at %VENV_PYTHON%
    pause
    exit /b 1
)

start "" http://localhost:8000
"%VENV_PYTHON%" -m uvicorn pdf2md.backend.main:app --host 127.0.0.1 --port 8000 --reload
pause
