@echo off
setlocal enabledelayedexpansion

echo Please enter database connection details (press Enter to use defaults):
set /p DB_HOST="Host (default: localhost): "
if "!DB_HOST!"=="" set DB_HOST=localhost

set /p DB_PORT="Port (default: 5432): "
if "!DB_PORT!"=="" set DB_PORT=5432

set /p DB_USER="User (default: postgres): "
if "!DB_USER!"=="" set DB_USER=postgres

set /p DB_PASS="Password (default: admin): "
if "!DB_PASS!"=="" set DB_PASS=admin

set /p DB_NAME="Database (default: vora): "
if "!DB_NAME!"=="" set DB_NAME=vora

set DB_URL=postgresql://!DB_USER!:!DB_PASS!@!DB_HOST!:!DB_PORT!/!DB_NAME!

echo.

echo Exporting schema...
"C:\Program Files\PostgreSQL\18\bin\pg_dump.exe" "!DB_URL!" --schema-only --no-owner --no-privileges -f schema.sql

if %ERRORLEVEL% NEQ 0 (
    echo Failed to export schema.
    pause
    exit /b %ERRORLEVEL%
)

echo Exporting db data...
powershell -ExecutionPolicy Bypass -File .\export-db-data.ps1 "!DB_URL!"

echo Formatting json file...
call npx --yes prettier --write db_data.json

echo Done!
pause
