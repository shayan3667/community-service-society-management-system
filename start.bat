@echo off
rem Double-click to set up (first time) and run the app.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo First run: preparing Python packages...
    py -3 -m venv .venv 2>nul || python -m venv .venv || goto failed
)
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt || goto failed
.venv\Scripts\python setup_db.py || goto failed
echo.
echo Opening http://127.0.0.1:5000  (close this window to stop the app)
.venv\Scripts\python app.py --open
:failed
echo.
echo The app stopped. If there is an error above, see README.md.
pause
