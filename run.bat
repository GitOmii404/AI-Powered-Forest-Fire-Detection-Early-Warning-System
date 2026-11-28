@echo off
title IGNIS CONTROL - Forest Fire Detection System
echo ============================================
echo   IGNIS CONTROL - Starting Services...
echo ============================================
echo.

:: Start the Backend (FastAPI + Uvicorn)
echo [1/2] Starting Backend on http://localhost:8000 ...
start "IGNIS Backend" cmd /k "cd /d "%~dp0backend" & python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

:: Small delay to let backend initialize
timeout /t 3 /nobreak >nul

:: Start the Frontend (Vite + React)
echo [2/2] Starting Frontend on http://localhost:3000 ...
start "IGNIS Frontend" cmd /k "cd /d "%~dp0frontend" & node node_modules\vite\bin\vite.js --port 3000 --host"

echo.
echo ============================================
echo   Both services are starting!
echo.
echo   Frontend:  http://localhost:3000
echo   Backend:   http://localhost:8000
echo   API Docs:  http://localhost:8000/docs
echo ============================================
echo.
echo Press any key to exit this launcher...
pause >nul
