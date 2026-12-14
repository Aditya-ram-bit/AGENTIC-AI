@echo off
setlocal
title Lab 7 - Behavior tree: campus delivery robot
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8

set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Python 3.10 or newer is needed. Install it from python.org, then run this again.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo First run: creating .venv and installing py_trees. This takes about 1 minute...
  %PY% -m venv .venv
  if errorlevel 1 ( echo Could not create .venv & pause & exit /b 1 )
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 ( echo Installing the packages failed. Check the internet and run again. & pause & exit /b 1 )
)
set "VPY=.venv\Scripts\python.exe"

:menu
echo.
echo  ========== LAB 7 - Behavior tree: campus delivery robot ==========
echo   1. Run the 3 lab scenarios a, b, c  (tree printed after every tick)
echo   2. Run ALL scenarios a-f            (a, b, c + 3 extra)
echo   3. Run ONE scenario                 (you type a letter)
echo   4. Compact run a, b, c              (one line per tick, good for screenshots)
echo   5. Save the tree diagrams           (needs Graphviz, optional)
echo   6. Run the tests
echo   7. Exit
set "choice="
set /p "choice=  Choose 1-7: "
if "%choice%"=="1" "%VPY%" lab7_behavior_tree.py
if "%choice%"=="2" "%VPY%" lab7_behavior_tree.py all
if "%choice%"=="3" goto one
if "%choice%"=="4" "%VPY%" lab7_behavior_tree.py --no-tree
if "%choice%"=="5" "%VPY%" lab7_behavior_tree.py --image
if "%choice%"=="6" "%VPY%" -m pytest -v
if "%choice%"=="7" exit /b 0
goto menu

:one
echo   a = normal, b = low battery, c = obstacle, d = obstacle clears, e = battery low on the way, f = all routes blocked
set "letter="
set /p "letter=  Scenario letter: "
"%VPY%" lab7_behavior_tree.py %letter%
goto menu
