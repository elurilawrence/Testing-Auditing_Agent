@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=.venv\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=runtime\python.exe"
if not exist "%PYTHON%" (
  echo Run this inside the existing AuditPilot project folder.
  pause
  exit /b 1
)
"%PYTHON%" app\report_task.py --recover-latest
if errorlevel 1 (echo Recovery failed. Saved results have not been deleted.) else (echo PDF report is ready at the path above. No tests were rerun.)
pause
