@echo off
cd /d "%~dp0"
python -B -X utf8 launch.py --open
if errorlevel 1 pause
