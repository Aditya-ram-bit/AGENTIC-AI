@echo off
setlocal
title Lab 6 - CrewAI Placement Preparation Crew
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8

rem ---- find a Python that CrewAI supports (3.10 to 3.13) ----
set "PY="
py -3.12 -c "import sys" >nul 2>&1 && set "PY=py -3.12"
if not defined PY py -3.11 -c "import sys" >nul 2>&1 && set "PY=py -3.11"
if not defined PY py -3.13 -c "import sys" >nul 2>&1 && set "PY=py -3.13"
if not defined PY py -3.10 -c "import sys" >nul 2>&1 && set "PY=py -3.10"
if not defined PY python -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>&1 && set "PY=python"
if not defined PY (
  echo CrewAI needs Python 3.10 to 3.13. Install Python 3.12 from python.org, then run this again.
  pause
  exit /b 1
)

rem ---- first run: virtual environment + packages ----
if not exist ".venv\Scripts\python.exe" (
  echo First run: creating .venv and installing CrewAI. This takes 3-5 minutes...
  %PY% -m venv .venv
  if errorlevel 1 ( echo Could not create .venv & pause & exit /b 1 )
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 ( echo Installing the packages failed. Check the internet and run again. & pause & exit /b 1 )
)
set "VPY=.venv\Scripts\python.exe"

rem ---- first run: the API key ----
if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo.
  echo  A file called .env was created and opens in Notepad now.
  echo  Replace paste_your_groq_key_here with your Groq key, save, close Notepad.
  echo  Same key as LCA 2 and Lab 5. Free key: https://console.groq.com/keys
  start /wait notepad ".env"
)

:menu
echo.
echo  ============== LAB 6 - CrewAI Placement Preparation Crew ==============
echo   1. Run BOTH processes (sequential, then hierarchical)  ^<-- do this first
echo   2. Run sequential only
echo   3. Run hierarchical only
echo   4. Build report PDF + comparison + submission ZIP     ^<-- after screenshots
echo   5. Offline tests (no key needed)
echo   6. Show the agent and task design table (no key needed)
echo   7. Show the Groq models your key can use
echo   8. Exit
set "choice="
set /p "choice=  Choose 1-8: "
if "%choice%"=="1" "%VPY%" lab6_crew.py
if "%choice%"=="2" "%VPY%" lab6_crew.py sequential
if "%choice%"=="3" "%VPY%" lab6_crew.py hierarchical
if "%choice%"=="4" "%VPY%" make_report.py
if "%choice%"=="5" "%VPY%" -m pytest -v
if "%choice%"=="6" "%VPY%" lab6_crew.py --design
if "%choice%"=="7" "%VPY%" lab6_crew.py --list-models
if "%choice%"=="8" exit /b 0
goto menu
