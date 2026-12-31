@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (python src\main.py) else (py src\main.py)
pause
