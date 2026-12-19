@echo off
cd /d "%~dp0frontend"

echo ========================================
echo  Traffic Sign Recognition - Frontend
echo  URL: http://127.0.0.1:5173
echo ========================================

if not exist "node_modules" (
    echo Installing frontend dependencies...
    call npm install --no-audit --no-fund
)

call npm run dev -- --host 127.0.0.1

echo.
echo Frontend stopped.
pause
