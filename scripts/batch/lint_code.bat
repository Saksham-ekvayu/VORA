
@echo off
REM =====================================================
REM VORA Backend - Lint Code Script
REM Uses Ruff or Pylint based on user selection
REM =====================================================

echo.
echo =====================================================
echo Linting VORA Backend Code
echo =====================================================
echo.

echo Select the linter you want to use:
echo [A] Ruff (Blazing fast, modern standard)
echo [B] Pylint (Deep static analysis, strict)
echo.

choice /c AB /n /m "Enter your choice (A/B): "
if errorlevel 2 goto run_pylint
if errorlevel 1 goto run_ruff


:run_ruff
set "LINTER=RUFF"

echo.
echo [1/2] Checking Ruff installation...

python -m ruff --version >nul 2>&1

if errorlevel 1 (
    echo Ruff is not installed. Installing...
    python -m pip install ruff

    if errorlevel 1 (
        echo ERROR: Could not install Ruff.
        goto end
    )
)

echo OK.

set "BACKEND_DIR=%~dp0..\..\backend"
set "LOCAL_GATEWAY_DIR=%~dp0..\..\gateway"

cd /d "%BACKEND_DIR%"
set "RUFF_CACHE_DIR=%BACKEND_DIR%\.ruff_cache"

echo.
echo [2/2] Running Ruff Linter...
echo Linting Python files...

python -m ruff check . --cache-dir "%RUFF_CACHE_DIR%"

if errorlevel 1 (
    echo ERROR: Backend linting found issues.
    goto end
)

python -m ruff check "%LOCAL_GATEWAY_DIR%" --cache-dir "%RUFF_CACHE_DIR%"

if errorlevel 1 (
    echo ERROR: Local gateway linting found issues.
    goto end
)

echo OK. No linting issues found!
goto end


:run_pylint
set "LINTER=PYLINT"

echo.
echo [1/2] Checking Pylint installation...

python -m pylint --version >nul 2>&1

if errorlevel 1 (
    echo Pylint is not installed. Installing...
    python -m pip install pylint

    if errorlevel 1 (
        echo ERROR: Could not install Pylint.
        goto end
    )
)

echo OK.

set "BACKEND_DIR=%~dp0..\..\backend"
set "LOCAL_GATEWAY_DIR=%~dp0..\..\gateway"
set "LINT_FAILED=0"

cd /d "%BACKEND_DIR%"

echo.
echo [2/2] Running Pylint per service, shared, and gateway...
echo Linting Python files...

for /d %%S in ("%BACKEND_DIR%\services\*") do (
    if exist "%%S\app" (
        echo.
        echo --- Checking %%~nxS ---

        set "PYTHONPATH=%%S;%BACKEND_DIR%\shared;%%S\.venv\Lib\site-packages"

        pushd "%%S"

        if exist "tests" (
            python -m pylint app tests --jobs=1 --rcfile="%BACKEND_DIR%\pyproject.toml"
        ) else (
            python -m pylint app --jobs=1 --rcfile="%BACKEND_DIR%\pyproject.toml"
        )

        if errorlevel 1 set "LINT_FAILED=1"

        popd
    )
)

echo.
echo --- Checking shared ---

set "PYTHONPATH=%BACKEND_DIR%\shared;%BACKEND_DIR%\services\authentication-service\.venv\Lib\site-packages;%BACKEND_DIR%\services\deployment-framework-service\.venv\Lib\site-packages"

pushd "%BACKEND_DIR%\shared"

if exist "tests" (
    python -m pylint vora_shared tests alembic\env.py alembic\reset_alembic.py --jobs=1 --rcfile="%BACKEND_DIR%\pyproject.toml"
) else (
    python -m pylint vora_shared alembic\env.py alembic\reset_alembic.py --jobs=1 --rcfile="%BACKEND_DIR%\pyproject.toml"
)

if errorlevel 1 set "LINT_FAILED=1"

python -m pylint alembic\versions --jobs=1 --rcfile="%BACKEND_DIR%\pyproject.toml" --disable=invalid-name,no-member,too-many-statements,unnecessary-pass,unused-import,pointless-string-statement

if errorlevel 1 set "LINT_FAILED=1"

popd

if exist "%LOCAL_GATEWAY_DIR%\main.py" (
    echo.
    echo --- Checking gateway ---

    set "PYTHONPATH=%LOCAL_GATEWAY_DIR%;%BACKEND_DIR%\shared;%LOCAL_GATEWAY_DIR%\.venv\Lib\site-packages"

    pushd "%LOCAL_GATEWAY_DIR%"

    python -m pylint main.py --jobs=1 --rcfile="%BACKEND_DIR%\pyproject.toml"

    if errorlevel 1 set "LINT_FAILED=1"

    popd
)

if "%LINT_FAILED%"=="1" (
    echo.
    echo ERROR: Linter found issues in the code.
    goto end
)

echo OK. No linting issues found!
goto end


:end
echo.
echo =====================================================
echo Linting Complete!
echo =====================================================
echo.

if "%LINTER%"=="RUFF" (
    echo Useful commands:
    echo.
    echo Ruff - check backend:
    echo   python -m ruff check . --cache-dir "%RUFF_CACHE_DIR%"
    echo Ruff - automatically fix backend issues:
    echo   python -m ruff check . --fix --cache-dir "%RUFF_CACHE_DIR%"
)

if "%LINTER%"=="PYLINT" (
    echo Useful commands:
    echo.
    echo Pylint - check backend:
    echo   python -m pylint services shared --jobs=1
    echo Pylint - check duplicate code:
    echo   python -m pylint services shared --jobs=1 --disable=all --enable=duplicate-code
)

echo.
cmd /k
