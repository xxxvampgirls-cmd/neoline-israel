@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel%==0 (
  py -3 "%~dp0freevideo_bridge.py"
  pause
  exit /b
)
where python >nul 2>&1
if %errorlevel%==0 (
  python "%~dp0freevideo_bridge.py"
  pause
  exit /b
)
echo Python 3 was not found. Run freevideo_bridge.py using the Python executable from your FreeVideo environment.
pause
