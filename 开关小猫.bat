@echo off
rem Toggle XiaoBu Pet: hide/show if running, otherwise start it.
cd /d "%~dp0"
if exist "D:/soft/python/pythonw.exe" (
    start "" "D:/soft/python/pythonw.exe" -m xiaobu_pet --toggle
    goto :eof
)
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw -m xiaobu_pet --toggle
    goto :eof
)
echo pythonw.exe not found. Install Python 3.9+ and run: pip install pillow
pause
