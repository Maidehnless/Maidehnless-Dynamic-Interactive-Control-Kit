@echo off
cd /d "%~dp0"
call "%~dp0internal\Setup Environment.bat"
if errorlevel 1 (pause & exit /b 1)
echo Removing the D.I.C.K extension will reapply Spicetify.
choice /M "Continue"
if errorlevel 2 exit /b 0
".venv\Scripts\python.exe" app.pyw --stop
if errorlevel 1 (pause & exit /b 1)
".venv\Scripts\python.exe" app.pyw --remove
pause
