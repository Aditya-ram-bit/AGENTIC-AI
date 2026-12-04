@echo off
rem ======================================================================
rem  Movie Recommendation API - Lab 3 launcher (Windows). Double-click it.
rem  1 = start the API + Swagger UI      2 = run the 36 tests
rem  3 = sample requests and outputs     4 = evaluate the recommenders
rem  5 = export openapi.json             6 = exit
rem  No API key or paid service is needed.
rem ======================================================================
setlocal
title Movie Recommendation API - Lab 3
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1

echo ==================================================
echo   Lab 3: Movie Recommendation API (FastAPI)
echo ==================================================
echo.

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (
    echo [ERROR] Python was not found.
    echo Install Python 3.10 or newer from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during installation.
    goto :end
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Could not create the virtual environment.
        goto :end
    )
)

echo Installing required packages, the first time takes a few minutes...
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Package installation failed. Check your internet connection.
    goto :end
)

:menu
echo.
echo   1. Start the API and open Swagger UI  (stop it with Ctrl+C)
echo   2. Run the tests                      (valid and invalid inputs)
echo   3. Sample requests and outputs        (saved to results\sample_outputs.md)
echo   4. Evaluate the recommenders          (about 2 minutes)
echo   5. Export openapi.json
echo   6. Exit
echo.
choice /c 123456 /n /m "Choose 1-6: "
if errorlevel 6 goto :end
if errorlevel 5 goto :export
if errorlevel 4 goto :evaluate
if errorlevel 3 goto :samples
if errorlevel 2 goto :tests
if errorlevel 1 goto :serve

:serve
echo.
echo Starting the API at http://127.0.0.1:8000
echo   Swagger UI : http://127.0.0.1:8000/docs
echo   ReDoc      : http://127.0.0.1:8000/redoc
echo   OpenAPI    : http://127.0.0.1:8000/openapi.json
echo The browser opens in a few seconds. Press Ctrl+C here to stop the server.
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 5; Start-Process 'http://127.0.0.1:8000/docs'"
".venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000
goto :menu

:tests
echo.
".venv\Scripts\python.exe" -m pytest -v
goto :menu

:samples
echo.
".venv\Scripts\python.exe" sample_requests.py
goto :menu

:evaluate
echo.
".venv\Scripts\python.exe" evaluate.py
goto :menu

:export
echo.
".venv\Scripts\python.exe" export_openapi.py
goto :menu

:end
echo.
pause
endlocal
