@echo off
cd /d "%~dp0"
echo ======================================
echo JARVIS AI TRADING - SAFE STARTUP
echo ======================================
py -3.12 --version
if errorlevel 1 (
  echo Python 3.12 not found.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
echo Installing all packages in this exact environment...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install --upgrade -r requirements.txt
if errorlevel 1 (
  echo Package installation failed. Live orders remain disabled.
  pause
  exit /b 1
)
echo Checking Groww SDK import...
".venv\Scripts\python.exe" -c "from growwapi import GrowwAPI; print('Groww SDK import OK')"
if errorlevel 1 (
  echo Groww SDK is not importable. See error above.
  pause
  exit /b 1
)
echo Starting dashboard in SAFE MODE...
".venv\Scripts\python.exe" -m streamlit run app.py
pause
