@echo off
rem ======================================================================
rem  Lab 5 - Media Forensics & Deepfake Investigation Squad (AutoGen)
rem  Double-click this file. Needs a FREE Groq key (or Gemini, or Ollama).
rem ======================================================================
setlocal
title Lab 5 - Deepfake Investigation Squad (AutoGen group chat)
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1

echo ==================================================================
echo   Lab 5: Media Forensics and Deepfake Investigation Squad
echo   5 AutoGen agents in a group chat
echo ==================================================================
echo.

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (
    echo [ERROR] Python was not found. Install Python 3.10+ from https://www.python.org/downloads/
    goto :end
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment .venv ...
    %PY% -m venv .venv
    if errorlevel 1 goto :end
)
echo Installing required packages, the first time takes a few minutes...
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Package installation failed. Check your internet connection.
    goto :end
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo.
    echo A file called .env was created and opens now in Notepad.
    echo Replace gsk_your-groq-key-here with your free Groq key, save, and close Notepad.
    echo Free key: https://console.groq.com/keys     The .env file is never uploaded to GitHub.
    notepad ".env"
)

:menu
echo.
echo   1. Investigate a case             (live group chat of the 5 agents)
echo   2. Investigate your own image     (drag a .jpg or .png into this window)
echo   3. Run ALL test scenarios T1-T6   (live, about 10-20 minutes, writes outputs\test_report.md)
echo   4. Run ONE test scenario          (e.g. T3)
echo   5. Offline tests                  (no key needed)
echo   6. Forensic tool results          (no key needed)
echo   7. Show the models of your key
echo   8. Exit
echo.
choice /c 12345678 /n /m "Choose 1-8: "
if errorlevel 8 goto :end
if errorlevel 7 goto :models
if errorlevel 6 goto :evidence
if errorlevel 5 goto :offline
if errorlevel 4 goto :one
if errorlevel 3 goto :all
if errorlevel 2 goto :image
if errorlevel 1 goto :case

:case
echo.
".venv\Scripts\python.exe" investigate.py
goto :menu

:image
echo.
set "IMG="
set /p "IMG=Path to your image (drag it here): "
if not defined IMG goto :menu
set "IMG=%IMG:"=%"
set "CLAIM="
set /p "CLAIM=What does the post claim the image shows? "
".venv\Scripts\python.exe" investigate.py --image "%IMG%" --claim "%CLAIM%"
goto :menu

:all
echo.
".venv\Scripts\python.exe" run_tests.py
goto :menu

:one
echo.
set "TID=T1"
set /p "TID=Which test (T1, T2, T3, T4a, T4b, T4c, T5, T6)? "
".venv\Scripts\python.exe" run_tests.py %TID%
goto :menu

:offline
echo.
".venv\Scripts\python.exe" -m pytest -v
goto :menu

:evidence
echo.
".venv\Scripts\python.exe" investigate.py --evidence
goto :menu

:models
echo.
".venv\Scripts\python.exe" investigate.py --list-models
goto :menu

:end
echo.
pause
endlocal
