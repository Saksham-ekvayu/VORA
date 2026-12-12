@echo off
REM =====================================================
REM VORA Backend - Mypy Type Checking Script
REM =====================================================

:start_check
echo.
echo =====================================================
echo Running Mypy Type Checker
echo =====================================================
echo.

echo [1/2] Ensuring Mypy is installed...
python -m pip install --quiet mypy 2>nul
if errorlevel 1 (
    echo WARNING: Could not install mypy. Make sure Python is in your PATH.
) else (
    echo OK.
)

REM Navigate to the backend root directory
set BACKEND_DIR=%~dp0..\..\backend
cd /d "%BACKEND_DIR%"
set LOCAL_GATEWAY_DIR=%~dp0..\..\gateway
set "MYPY_CACHE_DIR=%BACKEND_DIR%\.mypy_cache"

echo.
echo [2/2] Running Mypy on backend services, shared code, and gateway...

set MYPY_FAILED=0

REM Check Shared Code
echo.
echo Checking shared...
python -m mypy shared --ignore-missing-imports --exclude "alembic" --cache-dir "%MYPY_CACHE_DIR%"
if errorlevel 1 set MYPY_FAILED=1

REM Check Local Gateway
echo.
echo Checking gateway...
python -m mypy "%LOCAL_GATEWAY_DIR%" --ignore-missing-imports --cache-dir "%MYPY_CACHE_DIR%"
if errorlevel 1 set MYPY_FAILED=1

REM Check each Service
echo.
echo Checking services...
for /d %%s in (services\*) do (
    echo.
    echo Checking %%s...
    pushd %%s
    python -m mypy . --ignore-missing-imports --cache-dir "%MYPY_CACHE_DIR%"
    if errorlevel 1 set MYPY_FAILED=1
    popd
)

if %MYPY_FAILED%==1 (
    echo.
    echo ERROR: Mypy found type issues in the code.
    goto end
)

echo.
echo OK. No type issues found by Mypy!

:end
echo.
echo =====================================================
echo Mypy Check Complete!
echo =====================================================
echo.

choice /c YN /n /m "Do you want to re-run the check? (Y/N): "
if errorlevel 2 goto exit_script
if errorlevel 1 goto start_check

:exit_script
cmd /k
