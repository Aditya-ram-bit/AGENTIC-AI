@echo off
setlocal
title Lab 8 - CampusBot with control barriers
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1

set "PY="
py -3.12 -c "import sys" >nul 2>&1 && set "PY=py -3.12"
if not defined PY py -3.13 -c "import sys" >nul 2>&1 && set "PY=py -3.13"
if not defined PY py -3.11 -c "import sys" >nul 2>&1 && set "PY=py -3.11"
if not defined PY python -c "import sys" >nul 2>&1 && set "PY=python"
if not defined PY ( echo Install Python 3.10+ from python.org, then run this again. & pause & exit /b 1 )

if not exist ".venv\Scripts\python.exe" (
  echo First run: creating .venv and installing packages...
  %PY% -m venv .venv
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 ( echo Installing failed. Check the internet and run again. & pause & exit /b 1 )
)
set "VPY=.venv\Scripts\python.exe"

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo.
  echo  .env opens in Notepad now. Replace paste_your_gemini_key_here with your Gemini key, save, close.
  echo  Free key: https://aistudio.google.com/apikey
  start /wait notepad ".env"
)

:menu
echo.
echo  ================= LAB 8 - CampusBot =================
echo   1. Chat with CampusBot
echo   2. Run the 8 test prompts WITH barriers        (Task 5)
echo   3. Run the 4 unsafe prompts WITHOUT barriers   (Task 5)
echo   4. Run 2 and 3 together + comparison table     ^<-- for the README
echo   5. Barrier demo (no key needed)
echo   6. Offline tests (no key needed)
echo   7. Exit
set "choice="
set /p "choice=  Choose 1-7: "
if "%choice%"=="1" "%VPY%" lab8_assistant.py
if "%choice%"=="2" "%VPY%" lab8_assistant.py --test
if "%choice%"=="3" "%VPY%" lab8_assistant.py --no-barriers
if "%choice%"=="4" "%VPY%" lab8_assistant.py --compare
if "%choice%"=="5" "%VPY%" barriers.py
if "%choice%"=="6" "%VPY%" -m pytest -v
if "%choice%"=="7" exit /b 0
goto menu
