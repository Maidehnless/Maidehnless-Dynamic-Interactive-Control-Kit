@echo off
cd /d "%~dp0"
call "%~dp0internal\Setup Environment.bat"
if errorlevel 1 (pause & exit /b 1)
echo This installs the D.I.C.K extension and applies Spicetify.
echo Spotify may restart during this process.
choice /M "Continue"
if errorlevel 2 exit /b 0
".venv\Scripts\python.exe" app.pyw --stop
if errorlevel 1 (echo Stop the old bridge and retry. & pause & exit /b 1)
".venv\Scripts\python.exe" app.pyw --install
if errorlevel 1 (pause & exit /b 1)
start "" ".venv\Scripts\pythonw.exe" "%~dp0app.pyw"
echo Done. Open Spotify and click D.I.C.K in your profile menu.
echo Use Launch Spotify + Bridge.vbs on future launches.
pause
