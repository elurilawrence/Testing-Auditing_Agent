@echo off
setlocal
cd /d "%~dp0"
set "RUN_FOLDER=%~1"
if not defined RUN_FOLDER set /p "RUN_FOLDER=Paste the existing AuditPilot run folder path: "
if not defined RUN_FOLDER exit /b 1
set "RUN_FOLDER=%RUN_FOLDER:"=%"
if not exist "%RUN_FOLDER%\results.json" if not exist "%RUN_FOLDER%\checks.jsonl" (
  echo No saved results or check journal found in this folder.
  pause
  exit /b 1
)
set "PYTHON=.venv\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=runtime\python.exe"
if not exist "%PYTHON%" (
  echo Run this from the installed AuditPilot project or extracted application folder.
  pause
  exit /b 1
)
"%PYTHON%" app\report_task.py --recover "%RUN_FOLDER%"
if errorlevel 1 (echo Recovery failed. Check the error above.) else (echo PDF report saved. & explorer "%RUN_FOLDER%")
pause
