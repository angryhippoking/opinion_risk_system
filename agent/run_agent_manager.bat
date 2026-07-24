@echo off
set PY=C:\Users\17320\anaconda3\envs\det\python.exe
cd /d "%~dp0\.."

echo ============================================
echo   Agent Manager
echo ============================================
echo.
echo Starting...
"%PY%" agent\run_agent_gui.py
pause
