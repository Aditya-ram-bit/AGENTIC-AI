@echo off
rem ======================================================================
rem  Lab 4 - Automated EDA with a Semantic Kernel service wrapper.
rem  Double-click this file. No API key or paid service is needed.
rem ======================================================================
setlocal
title Lab 4 - Semantic Kernel function chains (Automated EDA)
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1

echo ==================================================================
echo   Lab 4: Automated EDA - Semantic Kernel service wrapper + chains
echo ==================================================================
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
echo   1. Demo: full chain on the 3 sample datasets + error-handling tests
echo   2. Run the EDA chain on your own CSV file
echo   3. Run the functions one by one        (step by step)
echo   4. Compare manual execution vs the function chain
echo   5. Show the plugins, functions and chains
echo   6. Start the API (Lab 3 + Lab 4) and open Swagger UI  (stop with Ctrl+C)
echo   7. Run the tests
echo   8. Full EDA with an AI summary          (needs Ollama running, optional)
echo   9. Exit
echo.
choice /c 123456789 /n /m "Choose 1-9: "
if errorlevel 9 goto :end
if errorlevel 8 goto :ai
if errorlevel 7 goto :tests
if errorlevel 6 goto :api
if errorlevel 5 goto :list
if errorlevel 4 goto :compare
if errorlevel 3 goto :steps
if errorlevel 2 goto :own
if errorlevel 1 goto :demo

:demo
echo.
".venv\Scripts\python.exe" main.py demo
echo.
echo Reports: outputs\penguins\full_eda\report.html, outputs\students_messy\full_eda\report.html,
echo          outputs\lab3_movies\full_eda\report.html  (open them in your browser)
goto :menu

:own
echo.
set "CSV="
set /p "CSV=Path to your CSV file (you can drag the file into this window): "
if not defined CSV goto :menu
set "CSV=%CSV:"=%"
".venv\Scripts\python.exe" main.py run "%CSV%"
goto :menu

:steps
echo.
set "DS=students_messy"
set /p "DS=Dataset name or CSV path [students_messy]: "
set "DS=%DS:"=%"
".venv\Scripts\python.exe" main.py steps "%DS%"
goto :menu

:compare
echo.
".venv\Scripts\python.exe" main.py compare students_messy
goto :menu

:list
echo.
".venv\Scripts\python.exe" main.py functions
".venv\Scripts\python.exe" main.py chains
goto :menu

:api
echo.
echo Starting the API at http://127.0.0.1:8000/docs (Lab 3 movie endpoints + Lab 4 /eda endpoints)
echo The browser opens in a few seconds. Press Ctrl+C here to stop the server.
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 8; Start-Process 'http://127.0.0.1:8000/docs'"
".venv\Scripts\python.exe" main.py api
goto :menu

:tests
echo.
".venv\Scripts\python.exe" -m pytest -v
goto :menu

:ai
echo.
echo This optional step uses a LOCAL model with Ollama (free): https://ollama.com
echo   1) install Ollama   2) run once:  ollama pull llama3.2   3) keep Ollama running
echo If Ollama is not running, the AI step is skipped and the normal report is still written.
set "DS=penguins"
set /p "DS=Dataset name or CSV path [penguins]: "
set "DS=%DS:"=%"
".venv\Scripts\python.exe" main.py run "%DS%" --ai
goto :menu

:end
echo.
pause
endlocal
