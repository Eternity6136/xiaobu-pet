@echo off
rem Toggle XiaoBu Pet: hide/show if running, otherwise start it.
setlocal
cd /d "%~dp0"

set "PYW=D://soft//python//pythonw.exe"
if not exist "%PYW%" set "PYW=pythonw.exe"

"%PYW%" -c "import xiaobu_pet" 2>nul
if errorlevel 1 (
    echo.
    echo   [XiaoBu Pet] cannot import xiaobu_pet.
    echo   Install once:  python -m pip install -e "%~dp0."
    echo.
    pause
    exit /b 1
)

start "" "%PYW%" -m xiaobu_pet --toggle
