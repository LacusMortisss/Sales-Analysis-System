@echo off
echo ==========================================
echo   Client Psychology Analysis System
echo ==========================================
echo.

:: Kill any existing process on port 8000
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000.*LISTENING"') do (
    echo   Stopping old server (PID: %%a)...
    taskkill /PID %%a /F >nul 2>&1
    timeout /t 3 /nobreak >nul
)

echo   Starting server...
echo   (this clears old cache each time to ensure latest code)
echo ==========================================
echo.
echo   [Server Bind Address]  0.0.0.0:8000  (listen on all interfaces)
echo   [Browser Access URL]   http://localhost:8000
echo.
echo   ^> IMPORTANT: Do NOT use http://0.0.0.0:8000 in your browser!
echo   ^> 0.0.0.0 is a server bind address, not a valid browser destination.
echo   ^> Always use http://localhost:8000 to access the application.
echo.
echo   Press Ctrl+C to stop
echo   Or double-click stop.bat to force stop
echo ==========================================
echo.

E:\anaconda\envs\lianxi\python.exe run.py
pause
