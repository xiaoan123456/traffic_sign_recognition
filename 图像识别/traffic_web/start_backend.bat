@echo off
cd /d "%~dp0backend"

set "PY=py"
where py >nul 2>&1
if errorlevel 1 set "PY=python"

echo ========================================
echo  Traffic Sign Recognition - Backend
echo  API:  http://127.0.0.1:8000
echo  Docs: http://127.0.0.1:8000/docs
echo ========================================

%PY% -c "import fastapi, uvicorn, sqlalchemy, jose, passlib" >nul 2>&1
if errorlevel 1 (
    echo Missing backend dependencies, installing...
    %PY% -m pip install -r requirements.txt
)

%PY% -u -m uvicorn main:app --host 127.0.0.1 --port 8000

echo.
echo Backend stopped.
pause
