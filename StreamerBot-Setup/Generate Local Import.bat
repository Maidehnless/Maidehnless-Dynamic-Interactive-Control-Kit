@echo off
cd /d "%~dp0"
py -3.12 generate_import.py
if errorlevel 1 pause
