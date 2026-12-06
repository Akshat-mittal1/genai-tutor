@echo off
cd /d "%~dp0"
set "PY="
py -3.13 -c "pass" >nul 2>&1 && set "PY=py -3.13"
if not defined PY py -3.12 -c "pass" >nul 2>&1 && set "PY=py -3.12"
if not defined PY python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PY=python"
if not defined PY goto nopython

echo Using %PY%
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto failed
echo Installing libraries. This needs internet and can take a few minutes...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo.
echo SETUP COMPLETE. Now double-click run.bat
pause
exit /b 0

:nopython
echo Python was not found. Install Python 3.13 first. See step 1 in README.md
pause
exit /b 1

:failed
echo.
echo Setup failed. Read the error above and check Troubleshooting in README.md
pause
exit /b 1
