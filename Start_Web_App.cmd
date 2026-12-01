@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title MovieKG Web App (Frontend 8080 + Backend 8000)

python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 (
    py -3 -X utf8 -u scripts\start_web_app.py %*
) else (
    python -X utf8 -u scripts\start_web_app.py %*
)
set "rc=%errorlevel%"
if not "%rc%"=="0" (
    echo.
    echo Web app exited with error code %rc%.
    pause
)
exit /b %rc%
