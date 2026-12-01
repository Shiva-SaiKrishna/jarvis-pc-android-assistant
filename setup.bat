@echo off
echo ===================================================
echo              JARVIS SETUP UTILITY
echo ===================================================
echo.

:: Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in your PATH.
    echo Please install Python and try again.
    pause
    exit /b 1
)

:: Create virtual environment if it doesn't exist
if exist .venv goto :venv_exists
echo [INFO] Creating virtual environment (.venv)...
python -m venv .venv
if errorlevel 1 (
    echo [ERROR] Failed to create virtual environment.
    pause
    exit /b 1
)
echo [SUCCESS] Virtual environment created.
goto :venv_done

:venv_exists
echo [INFO] Virtual environment (.venv) already exists.

:venv_done

:: Activate virtual environment and install dependencies
echo.
echo [INFO] Activating virtual environment and installing dependencies...
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

echo.
echo ===================================================
echo [SUCCESS] JARVIS is successfully configured!
echo Run 'run.bat' to start your personal assistant.
echo ===================================================
echo.
pause
