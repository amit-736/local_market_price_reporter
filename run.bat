@echo off
REM Start the local server on http://127.0.0.1:8000/
cd /d "%~dp0"
call venv\Scripts\activate
python manage.py runserver 127.0.0.1:8000
pause
