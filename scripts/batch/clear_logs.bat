@echo off
REM =====================================================
REM VORA - Clear All Service Logs Script
REM Truncates .log files across all backend services and gateway
REM =====================================================

setlocal enabledelayedexpansion

pushd "%~dp0..\..\backend"
set "BACKEND_DIR=%cd%"
popd

pushd "%~dp0..\..\gateway"
set "GATEWAY_DIR=%cd%"
popd

echo.
echo =====================================================
echo Clearing VORA Service Logs
echo =====================================================
echo.

set /a CLEARED_COUNT=0
set /a FAILED_COUNT=0

for /d %%S in ("%BACKEND_DIR%\services\*") do (
    if exist "%%S\logs" (
        for %%F in ("%%S\logs\*.log") do (
            if exist "%%F" (
                set "VORA_LOG_FILE=%%~fF"
                call :ClearLogFile
                if errorlevel 1 (
                    echo [FAILED] %%F
                    set /a FAILED_COUNT+=1
                ) else (
                    echo [CLEARED] %%F
                    set /a CLEARED_COUNT+=1
                )
            )
        )
    )
)

if exist "%BACKEND_DIR%\logs" (
    for %%F in ("%BACKEND_DIR%\logs\*.log") do (
        if exist "%%F" (
            set "VORA_LOG_FILE=%%~fF"
            call :ClearLogFile
            if errorlevel 1 (
                echo [FAILED] %%F
                set /a FAILED_COUNT+=1
            ) else (
                echo [CLEARED] %%F
                set /a CLEARED_COUNT+=1
            )
        )
    )
)

if exist "%GATEWAY_DIR%\logs" (
    for %%F in ("%GATEWAY_DIR%\logs\*.log") do (
        if exist "%%F" (
            set "VORA_LOG_FILE=%%~fF"
            call :ClearLogFile
            if errorlevel 1 (
                echo [FAILED] %%F
                set /a FAILED_COUNT+=1
            ) else (
                echo [CLEARED] %%F
                set /a CLEARED_COUNT+=1
            )
        )
    )
)

echo.
echo =====================================================
echo Done! Cleared: !CLEARED_COUNT! file(s), Failed: !FAILED_COUNT! file(s)
echo =====================================================
echo.
pause
exit /b

:ClearLogFile
powershell.exe -NoProfile -Command "$path = $env:VORA_LOG_FILE; try { $stream = [System.IO.File]::Open($path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Write, [System.IO.FileShare]::ReadWrite); $stream.SetLength(0); $stream.Dispose(); exit 0 } catch { [Console]::Error.WriteLine($_.Exception.Message); exit 1 }"
exit /b %errorlevel%
