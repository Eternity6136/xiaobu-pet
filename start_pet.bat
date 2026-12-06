@echo off
rem Launch XiaoBu Pet (no console window)
setlocal
cd /d "%~dp0"
if exist "%~dp0xiaobu-pet.exe" (
    start "" "%~dp0xiaobu-pet.exe"
    goto :eof
)
if exist "D:/soft/python/pythonw.exe" (
    start "" "D:/soft/python/pythonw.exe" -m xiaobu_pet
    goto :eof
)
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw -m xiaobu_pet
    goto :eof
)
echo pythonw.exe not found. Install Python 3.9+ and run: pip install pillow
pause
