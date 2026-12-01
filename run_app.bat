@echo off
echo ===================================================
echo           LAUNCHING NATIVE JARVIS ASSISTANT
echo ===================================================
echo.

if exist .venv goto :venv_active
echo [WARNING] Virtual environment (.venv) not found.
echo Running setup first...
call setup.bat

:venv_active
echo [INFO] Activating virtual environment...
call .venv\Scripts\activate

echo [INFO] Starting J.A.R.V.I.S. native desktop app...
echo.

:: Run the GUI app
python gui.py

pause
