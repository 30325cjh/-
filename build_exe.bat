@echo off
cd /d "%~dp0"
py -m PyInstaller --clean --onefile --windowed --name PocketDisplay pocketdisplay.py
pause
