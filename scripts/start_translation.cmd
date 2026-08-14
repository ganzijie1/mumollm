@echo off
setlocal
python "%~dp0start_translation.py"
if errorlevel 1 pause
