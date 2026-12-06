@echo off
REM One-time setup on Windows: creates the virtual environment, installs packages,
REM creates the database and loads the demo data.
cd /d "%~dp0"
if not exist venv (
  python -m venv venv || goto :error
)
call venv\Scripts\activate || goto :error
python -m pip install --upgrade pip
pip install -r requirements.txt || goto :error
if not exist .env copy .env.example .env
python manage.py migrate || goto :error
python manage.py seed_data
echo.
echo Setup finished. Run run.bat, then open http://127.0.0.1:8000/
pause
exit /b 0
:error
echo.
echo Setup stopped because of the error above.
pause
exit /b 1
