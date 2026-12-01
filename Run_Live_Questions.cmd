@echo off
setlocal
cd /d "%~dp0"
echo MovieKG: running live Neo4j queries...
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 (
    py -3 -X utf8 -u scripts\run_live_questions.py --use-local-config %*
) else (
    python -X utf8 -u scripts\run_live_questions.py --use-local-config %*
)
set "rc=%errorlevel%"
if not "%rc%"=="0" echo Query run failed. See the error above.
if "%~1"=="" (
    echo.
    echo Press any key to close this window.
    pause >nul
)
exit /b %rc%
