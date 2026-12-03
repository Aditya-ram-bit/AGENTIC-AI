@echo off
rem ======================================================================
rem  StudyBuddy - Lab 1 automated GPT test runner (Windows)
rem  Double-click this file, or run it from Command Prompt.
rem  Extra options are passed to the script, for example:
rem      run_lab1_tests.bat --no-judge
rem      run_lab1_tests.bat --versions v2
rem      run_lab1_tests.bat --dry-run
rem ======================================================================
setlocal
title StudyBuddy - Lab 1 automated GPT tests
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1

echo ==================================================
echo   StudyBuddy - Lab 1 automated GPT test runner
echo ==================================================
echo.

rem ---- 1. Find Python ---------------------------------------------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (
    echo [ERROR] Python was not found.
    echo Install Python 3.10 or newer from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during installation.
    goto :end
)

rem ---- 2. Create a private virtual environment, first run only ----------
if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Could not create the virtual environment.
        goto :end
    )
)

rem ---- 3. Install required packages -------------------------------------
echo Installing required packages...
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Package installation failed. Check your internet connection.
    goto :end
)

rem ---- 4. Run the test prompts ------------------------------------------
echo.
".venv\Scripts\python.exe" run_gpt_tests.py %*
set "RC=%errorlevel%"

rem ---- 5. Open the new report in the browser ----------------------------
rem Exit code 1 means the run did not start, e.g. a missing or invalid key.
if "%RC%"=="1" goto :end
if exist "results\latest_report.html" (
    echo Opening the report in your browser...
    start "" "results\latest_report.html"
)

:end
echo.
pause
endlocal
