@echo off
setlocal
cd /d "%~dp0"
echo Starting MovieKG...
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 (
    python -X utf8 -u scripts\start_moviekg.py %*
) else (
    py -3 -X utf8 -u scripts\start_moviekg.py %*
)
set "rc=%errorlevel%"
if not "%rc%"=="0" (
    echo.
    echo MovieKG could not start. See the message above.
)
if "%~1"=="" (
    echo.
    echo Press any key to close this window.
    pause >nul
)
exit /b %rc%
