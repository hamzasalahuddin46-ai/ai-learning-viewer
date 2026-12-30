@echo off
rem Windows: double-click to start the demo. Add --chatbot to start the chatbot one.
setlocal
cd /d "%~dp0"
set "DEMO=handwritten_numbers"
set "EXTRA=demo"
set "NEEDS=torch, certifi, learning_viewer"
for %%A in (%*) do if "%%~A"=="--chatbot" (
  set "DEMO=pirate_chatbot"
  set "EXTRA=chatbot"
  set "NEEDS=torch, transformers, learning_viewer"
)
set "PY=.venv\Scripts\python.exe"
set "CHECK=import sys; sys.exit(sys.version_info[:2] < (3, 9))"

"%PY%" -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto install

set "FOUND="
py -3 -c "%CHECK%" >nul 2>&1
if not errorlevel 1 set "FOUND=py -3"
if defined FOUND goto create
python -c "%CHECK%" >nul 2>&1
if not errorlevel 1 set "FOUND=python"
if defined FOUND goto create
echo You need Python. Get it from https://www.python.org/downloads/ then run this again.
goto failed

:create
echo Setting up a private folder for the demo (.venv)...
%FOUND% -m venv --clear .venv
if errorlevel 1 goto failed

:install
"%PY%" -c "import %NEEDS%" >nul 2>&1
if not errorlevel 1 goto start
echo Installing what the demo needs. This happens once and can take a few minutes...
"%PY%" -m pip install --quiet --upgrade pip
if errorlevel 1 goto install_failed
"%PY%" -m pip install -e ".[%EXTRA%]"
if errorlevel 1 goto install_failed

:start
"%PY%" examples\%DEMO%.py %*
if errorlevel 1 goto failed
exit /b 0

:install_failed
echo Installing failed. Check your internet connection and free disk space, then run this again.

:failed
if not defined CI pause
exit /b 1
