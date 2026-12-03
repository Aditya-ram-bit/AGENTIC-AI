@echo off
rem ======================================================================
rem  Student Performance Agent - LCA Activity 2 launcher (Windows). Double-click it.
rem  1 = offline tests (no key)          2 = Activity 5 tests + report
rem  3 = chat with the agent             4 = Semantic Kernel report
rem  5 = list Groq models                6 = exit
rem ======================================================================
setlocal
title Student Performance Agent - LCA Activity 2
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1

echo ==================================================
echo   LCA Activity 2: Student Performance Agent (Groq + SK)
echo ==================================================
echo.

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (
    echo [ERROR] Python was not found.
    echo Install Python 3.11 or newer from https://www.python.org/downloads/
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
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check openai python-dotenv markdown pytest pandas
if errorlevel 1 (
    echo [ERROR] Package installation failed. Check your internet connection.
    goto :end
)
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check semantic-kernel
if errorlevel 1 echo [WARNING] semantic-kernel could not be installed - options 1-3 still work.

:menu
echo.
echo   1. Run offline tests             - no API key needed
echo   2. Run Activity 5 tests + report - needs a free Groq key
echo   3. Chat with the agent
echo   4. Semantic Kernel report        - native part works without a key
echo   5. List the models your key can use
echo   6. Exit
echo.
choice /c 123456 /n /m "Choose 1-6: "
if errorlevel 6 goto :end
if errorlevel 5 goto :models
if errorlevel 4 goto :sk
if errorlevel 3 goto :chat
if errorlevel 2 goto :tests
if errorlevel 1 goto :unit

:unit
echo.
".venv\Scripts\python.exe" -m pytest -v
goto :menu

:tests
echo.
".venv\Scripts\python.exe" run_tests.py
if errorlevel 1 goto :menu
if exist "results\agent_test_report.html" (
    echo Opening the report in your browser...
    start "" "results\agent_test_report.html"
)
goto :menu

:chat
echo.
".venv\Scripts\python.exe" student_agent.py
goto :menu

:sk
echo.
set "MARKS="
set /p "MARKS=Marks like  Python: 85, Statistics: 65, Machine Learning: 90  (Enter = this sample): "
if not defined MARKS set "MARKS=Python: 85, Statistics: 65, Machine Learning: 90"
".venv\Scripts\python.exe" sk_integration.py "%MARKS%"
goto :menu

:models
echo.
".venv\Scripts\python.exe" student_agent.py --list-models
goto :menu

:end
echo.
pause
endlocal
