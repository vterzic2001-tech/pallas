@echo off
cd /d "%~dp0"
taskkill /F /IM python.exe 2>nul
call .venv\Scripts\activate
python api.py
pause