@echo off
echo ==========================================
echo   Shutting down server on port 8000...
echo ==========================================
echo.

for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000"') do (
    echo   Killing process PID: %%a
    taskkill /PID %%a /F >nul 2>&1
)

timeout /t 2 /nobreak >nul

echo.
echo   Checking remaining processes on port 8000...
netstat -ano | findstr ":8000" >nul 2>&1
if errorlevel 1 (
    echo   Port 8000 is clear.
) else (
    echo   Some connections still on port 8000 (may clean up automatically).
    netstat -ano | findstr ":8000"
)

echo.
echo   All done.
pause
