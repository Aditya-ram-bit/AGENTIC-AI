@echo off
setlocal
title Lab 9 - RAG with LangChain and Chroma
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1

set "PY="
py -3.12 -c "import sys" >nul 2>&1 && set "PY=py -3.12"
if not defined PY py -3.11 -c "import sys" >nul 2>&1 && set "PY=py -3.11"
if not defined PY py -3.10 -c "import sys" >nul 2>&1 && set "PY=py -3.10"
if not defined PY python -c "import sys" >nul 2>&1 && set "PY=python"
if not defined PY ( echo Install Python 3.12 from python.org, then run this again. & pause & exit /b 1 )

if not exist ".venv\Scripts\python.exe" (
  echo First run: creating .venv and installing LangChain, Chroma and sentence-transformers. This takes 5-10 minutes...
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
if not exist "docs\nep_2020_booklet.pdf" "%VPY%" get_docs.py

:menu
echo.
echo  ============== LAB 9 - CampusBot RAG ==============
echo   1. Build: load, split, embed, store, reload, search   (Tasks 1-2, no key)
echo   2. Ask one question
echo   3. Chat with the documents
echo   4. Evaluate 10 questions + 2 without RAG            (Task 4)
echo   5. Experiments: chunk size, k, MMR                   (Task 5, about 10 min)
echo   6. Offline tests (no key)
echo   7. Exit
set "choice="
set /p "choice=  Choose 1-7: "
if "%choice%"=="1" "%VPY%" lab9_rag.py build
if "%choice%"=="2" ( set /p "q=  Question: " & call "%VPY%" lab9_rag.py ask "%%q%%" )
if "%choice%"=="3" "%VPY%" lab9_rag.py chat
if "%choice%"=="4" "%VPY%" lab9_rag.py evaluate
if "%choice%"=="5" "%VPY%" lab9_rag.py experiments
if "%choice%"=="6" "%VPY%" -m pytest -v
if "%choice%"=="7" exit /b 0
goto menu
