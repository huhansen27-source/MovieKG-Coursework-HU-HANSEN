@echo off
setlocal
cd /d "%~dp0"
echo MovieKG: running formal Q1-Q5 + 50-film corpus Q4/Q5...
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 (
    py -3 -X utf8 -u scripts\run_live_questions.py --use-local-config --corpus
) else (
    python -X utf8 -u scripts\run_live_questions.py --use-local-config --corpus
)
set "rc=%errorlevel%"
if not "%rc%"=="0" echo Query run failed. See the error above.
echo.
echo Press any key to close this window.
pause >nul
exit /b %rc%
