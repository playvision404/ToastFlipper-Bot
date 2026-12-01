@echo off
setlocal
cd /d "%~dp0"
set "TICKET_CONFIG_FILE=%LOCALAPPDATA%\SupportTicketBot\.env"
if not exist "%TICKET_CONFIG_FILE%" (
    "%LOCALAPPDATA%\SupportTicketBot\venv\Scripts\python.exe" "%~dp0einrichten.py"
    exit /b
)
"%LOCALAPPDATA%\SupportTicketBot\venv\Scripts\python.exe" "%~dp0bot.py"
pause
