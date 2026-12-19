@echo off
cd /d "%~dp0"

echo ========================================
echo  Traffic Sign Recognition - Start All
echo  Backend:  http://127.0.0.1:8000
echo  Frontend: http://127.0.0.1:5173
echo ========================================

start "traffic-backend" cmd /k "%~dp0start_backend.bat"
start "traffic-frontend" cmd /k "%~dp0start_frontend.bat"

echo Waiting for services...
timeout /t 6 /nobreak >nul

start "" "http://127.0.0.1:5173"

echo.
echo Started. Close the console windows to stop the services.
pause
