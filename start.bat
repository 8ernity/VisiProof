@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

title Visual Task Factory Launcher

echo =====================================================================
echo       VISUAL TASK FACTORY -- SYNTHETIC BENCHMARK ^& EVAL ENGINE
echo                     Innodata Hackathon -- Track 2
echo =====================================================================
echo.

:: 1. Locate Python Environment (.venv or system python)
if exist "%~dp0.venv\Scripts\python.exe" (
    set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
    echo [*] Found local Python virtual environment: .venv
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] 'python' is not found in PATH and .venv does not exist.
        echo Please install Python 3.11+ or create a .venv virtual environment.
        goto :failed
    )
    set "PYTHON_EXE=python"
    echo [*] Using system Python from PATH.
)

:: 2. Verify Node.js / npm installation
where npm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] 'npm' is not found in PATH. Please install Node.js v18 or newer.
    goto :failed
)

:: 3. Verify Python dependencies
echo [*] Checking Python core dependencies...
"%PYTHON_EXE%" -c "import fastapi, uvicorn, pydantic, matplotlib, PIL, pyarrow, trace_tasks" >nul 2>&1
if errorlevel 1 (
    echo [*] Installing required Python dependencies from requirements.txt...
    "%PYTHON_EXE%" -m pip install -r requirements.txt
    if errorlevel 1 goto :failed
)

:: 4. Check frontend dependencies
if not exist "apps\web\node_modules" (
    echo [*] Installing frontend dependencies in apps\web...
    pushd apps\web
    call npm install
    if errorlevel 1 (
        popd
        goto :failed
    )
    popd
)

:: 5. Ensure data storage directory exists and load or generate reviewer key
if "%REVIEWER_API_KEY%"=="" if exist ".env" (
    for /f "delims=" %%i in ('"%PYTHON_EXE%" -c "from dotenv import dotenv_values; print((dotenv_values('.env').get('REVIEWER_API_KEY') or '').strip())"') do set "REVIEWER_API_KEY=%%i"
)
if "%REVIEWER_API_KEY%"=="" (
    for /f "delims=" %%i in ('"%PYTHON_EXE%" -c "import secrets; print(secrets.token_urlsafe(24))"') do set "REVIEWER_API_KEY=%%i"
)
if not exist "data\images" (
    echo [*] Ensuring data\images directory exists...
    mkdir "data\images" 2>nul
)
if not exist "data\runs" (
    mkdir "data\runs" 2>nul
)

:: 6. Check API Server on http://127.0.0.1:8000
echo.
echo [*] Checking API Server on http://127.0.0.1:8000 ...
"%PYTHON_EXE%" -c "import urllib.request; exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=1).status == 200 else 1)" >nul 2>&1
if errorlevel 1 (
    "%PYTHON_EXE%" -c "import socket; s = socket.socket(); s.settimeout(1); res = s.connect_ex(('127.0.0.1', 8000)); s.close(); exit(0 if res == 0 else 1)"
    if not errorlevel 1 (
        echo   [!] Port 8000 is in use by another application.
    )
    echo   -^> Launching Visual Task Factory API Server...
    start "Visual Task Factory API Server" cmd /k "title Visual Task Factory API Server && cd /d "%~dp0" && "%PYTHON_EXE%" -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000 --reload"
) else (
    echo   [+] API Server is already active on http://127.0.0.1:8000.
)

:: 7. Check Web Dashboard on http://localhost:3000
echo.
echo [*] Checking Web Dashboard on http://localhost:3000 ...
"%PYTHON_EXE%" -c "import socket; s = socket.socket(); s.settimeout(1); res = s.connect_ex(('127.0.0.1', 3000)); s.close(); exit(0 if res == 0 else 1)"
if errorlevel 1 (
    set "NODE_OPTIONS=--max-old-space-size=4096"
    if not exist "apps\web\.next\BUILD_ID" (
        echo   -^> Building Web Dashboard production bundle...
        pushd apps\web
        call npm run build
        if errorlevel 1 (
            popd
            goto :failed
        )
        popd
    )
    echo   -^> Launching Visual Task Factory Web Dashboard...
    start "Visual Task Factory Web Dashboard" cmd /k "title Visual Task Factory Web Dashboard && cd /d "%~dp0apps\web" && set NODE_OPTIONS=--max-old-space-size=4096 && npm run start"
) else (
    echo   [+] Web Dashboard is already active on http://localhost:3000.
)

echo.
echo =====================================================================
echo   Visual Task Factory is now running!
echo =====================================================================
echo   - Web Dashboard:     http://localhost:3000
echo   - API Health:        http://127.0.0.1:8000/api/v1/health
echo   - API Swagger Docs:  http://127.0.0.1:8000/docs
echo   - Reviewer Auth Key: %REVIEWER_API_KEY%
echo.
echo   Useful Commands in another terminal:
echo   - "%PYTHON_EXE%" -m pytest tests/ -v
echo   - cd apps\web ^&^& npm run build
echo.
echo   To stop, simply close the opened terminal windows.
echo =====================================================================
echo.

:: 8. Wait for Web Dashboard to be ready before opening browser
echo [*] Waiting for Web Dashboard to be ready on http://localhost:3000 ...
powershell -NoProfile -Command "$ready = $false; for ($i=0; $i -lt 60; $i++) { try { $res = Invoke-WebRequest -Uri 'http://localhost:3000' -UseBasicParsing -TimeoutSec 2; if ($res.StatusCode -eq 200) { $ready = $true; break } } catch { Start-Sleep -Seconds 1 } }; if ($ready) { Write-Host '  [+] Web Dashboard is ready!' } else { Write-Host '  [!] Server taking longer to respond; opening browser...' }"
start http://localhost:3000
exit /b 0

:failed
echo [ERROR] Startup failed. Please check the error message above.
pause
exit /b 1
