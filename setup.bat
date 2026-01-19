@echo off
REM ProdHelp Setup Script for Windows CMD
REM Run: setup.bat

echo Setting up ProdHelp MCP Server...

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python is not installed or not in PATH
    echo Please install Python 3.10+ from https://python.org
    exit /b 1
)

for /f "tokens=*" %%i in ('python --version') do set PYTHON_VER=%%i
echo Found %PYTHON_VER%

REM Create virtual environment
set VENV_PATH=.venv
if exist %VENV_PATH% (
    echo Virtual environment already exists at %VENV_PATH%
    set /p RESPONSE="Do you want to recreate it? (y/N): "
    if /i "%RESPONSE%"=="y" (
        echo Removing existing virtual environment...
        rmdir /s /q %VENV_PATH%
    ) else (
        echo Using existing virtual environment
        goto :activate
    )
)

echo Creating virtual environment...
python -m venv %VENV_PATH%
if errorlevel 1 (
    echo Error: Failed to create virtual environment
    exit /b 1
)
echo Virtual environment created at %VENV_PATH%

:activate
echo Activating virtual environment...
call %VENV_PATH%\Scripts\activate.bat

REM Upgrade pip
echo Upgrading pip...
python -m pip install --upgrade pip

REM Install the package in editable mode
echo Installing prodhelp and dependencies...
pip install -e ".[dev]"

if errorlevel 1 (
    echo Error: Failed to install dependencies
    exit /b 1
)

echo.
echo ========================================
echo Setup complete!
echo ========================================
echo.
echo To activate the virtual environment, run:
echo   .venv\Scripts\activate.bat
echo.
echo To run the MCP server:
echo   python -m src.server
echo.
echo To run tests:
echo   pytest
echo.
echo Don't forget to set environment variables:
echo   NEW_RELIC_API_KEY, NEW_RELIC_ACCOUNT_ID
echo   SPLUNK_HOST, SPLUNK_TOKEN
echo   KUBECONFIG (optional)
