@echo off
setlocal
title Lab 10 - Prompt engineering with evaluation rubrics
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
  echo  .env opens in Notepad now. Paste your Gemini key after GEMINI_API_KEY=, save, close.
  start /wait notepad ".env"
)

:menu
echo.
echo  ============== LAB 10 - Prompt engineering ==============
echo   1. Show the 5 prompt versions
echo   2. Run 75 outputs into results.csv   (Task 3, about 20 min; can be stopped and restarted)
echo   3. Automatic checks + pass rates      (Task 3, no key)
echo   4. Score 25 outputs yourself          (Task 4a, no key)
echo   5. LLM-as-judge on the same 25        (Task 4b)
echo   6. Compare your scores with the judge (Task 4c, no key)
echo   7. Results table + bar chart          (Task 5, no key)
echo   8. Offline tests (no key)
echo   9. Exit
set "choice="
set /p "choice=  Choose 1-9: "
if "%choice%"=="1" "%VPY%" lab10_prompts.py show
if "%choice%"=="2" "%VPY%" lab10_prompts.py run
if "%choice%"=="3" "%VPY%" lab10_prompts.py check
if "%choice%"=="4" "%VPY%" lab10_prompts.py human
if "%choice%"=="5" "%VPY%" lab10_prompts.py judge
if "%choice%"=="6" "%VPY%" lab10_prompts.py compare
if "%choice%"=="7" "%VPY%" lab10_prompts.py report
if "%choice%"=="8" "%VPY%" -m pytest -v
if "%choice%"=="9" exit /b 0
goto menu
