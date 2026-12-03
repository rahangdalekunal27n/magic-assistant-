@echo off
cd /d "%~dp0"
where py >nul 2>nul && (start "Magic Assistant" /min py server.py & exit)
where python >nul 2>nul && (start "Magic Assistant" /min python server.py & exit)
echo Python is not installed. Get it from https://www.python.org/downloads/
echo During install, tick "Add python.exe to PATH". Then double-click start.bat again.
pause
