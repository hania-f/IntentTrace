@echo off
start "IntentTrace backend" "%~dp0start-backend.bat"
start "IntentTrace frontend" "%~dp0start-frontend.bat"
timeout /t 8 >nul
start http://localhost:5173
