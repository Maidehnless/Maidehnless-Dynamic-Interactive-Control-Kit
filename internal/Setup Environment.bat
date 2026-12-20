@echo off
cd /d "%~dp0.."
if not exist ".venv\Scripts\pythonw.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 (
        echo Install Python 3.12 x64 from python.org, then retry.
        exit /b 1
    )
)
if not exist ".venv\installed-v03" (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 exit /b 1
    type nul > ".venv\installed-v03"
)
exit /b 0
