@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Create the virtual environment using the commands in README.md first. & pause & exit /b 1)
echo Open http://127.0.0.1:8899 in your browser after the server starts.
".venv\Scripts\python.exe" run.py serve --port 8899
pause
