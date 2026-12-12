@echo off
REM =====================================================
REM VORA - Format Code Script
REM Uses Black and Isort for Python
REM =====================================================

echo.
echo =====================================================
echo Formatting VORA Backend Code
echo =====================================================
echo.

echo [1/3] Ensuring Black and Isort are installed...
python -m pip install --quiet black isort 2>nul
if errorlevel 1 (
    echo WARNING: Could not install black and isort. Make sure Python is in your PATH.
) else (
    echo OK.
)

REM Navigate to the backend root directory
set BACKEND_DIR=%~dp0..\..\backend
cd /d "%BACKEND_DIR%"

echo.
echo [2/3] Running Black (Python Code Formatter)...
echo Formatting Backend Python files...
python -m black . --extend-exclude "\.venv|__pycache__|\.ipynb"
if errorlevel 1 (
    echo ERROR: Black formatting failed.
    pause
    exit /b 1
)
echo OK.

echo.
echo [3/3] Running Isort (Python Import Sorter)...
echo Sorting imports in Backend Python files...
python -m isort . --skip-gitignore --skip ".venv"
if errorlevel 1 (
    echo ERROR: Isort formatting failed.
    pause
    exit /b 1
)
echo OK.

set LOCAL_GATEWAY_DIR=%~dp0..\..\gateway
echo.
echo Formatting standalone local gateway...
python -m black "%LOCAL_GATEWAY_DIR%" --extend-exclude "\.venv|__pycache__|\.ipynb"
if errorlevel 1 (
    echo ERROR: Local gateway formatting failed.
    pause
    exit /b 1
)
python -m isort "%LOCAL_GATEWAY_DIR%" --skip-gitignore --skip ".venv"
if errorlevel 1 (
    echo ERROR: Local gateway import sorting failed.
    pause
    exit /b 1
)
echo OK.

echo.
echo =====================================================
echo Formatting Complete!
echo =====================================================
echo.
echo All Python (backend, gateway) files have been formatted.
echo.
pause
