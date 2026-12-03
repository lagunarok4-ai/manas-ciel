@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    echo Instale o Python para Windows com o Python Launcher e o Tcl/Tk.
    pause
    exit /b 1
)
py -3 ciel.py
if errorlevel 1 pause
