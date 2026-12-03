@echo off
rem ======================================================================
rem  StudyBuddy - Lab 2 launcher (Windows). Double-click this file.
rem  1 = unit tests (no API key needed)
rem  2 = automated live tests + report (needs an API key - free Gemini key is fine)
rem  3 = interactive StudyBuddy chat
rem ======================================================================
setlocal
title StudyBuddy - Lab 2
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1

echo ==================================================
echo   StudyBuddy - Lab 2: OpenAI Chat Completions API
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

rem ---- 2. Private virtual environment, first run only --------------------
if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Could not create the virtual environment.
        goto :end
    )
)

echo Installing required packages...
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Package installation failed. Check your internet connection.
    goto :end
)

rem ---- 3. Menu -------------------------------------------------------------
:menu
echo.
echo   1. Run unit tests            - no API key needed
echo   2. Run live tests + report   - needs an API key - free Gemini key is fine
echo   3. Chat with StudyBuddy
echo   4. Exit
echo.
choice /c 1234 /n /m "Choose 1, 2, 3 or 4: "
if errorlevel 4 goto :end
if errorlevel 3 goto :chat
if errorlevel 2 goto :live
if errorlevel 1 goto :unit

:unit
echo.
".venv\Scripts\python.exe" -m pytest -v
goto :menu

:live
echo.
".venv\Scripts\python.exe" run_live_tests.py
if errorlevel 1 goto :menu
if exist "results\lab2_test_report.html" (
    echo Opening the report in your browser...
    start "" "results\lab2_test_report.html"
)
goto :menu

:chat
echo.
".venv\Scripts\python.exe" studybuddy_chat.py
goto :menu

:end
echo.
pause
endlocal
