@echo off
rem Builds the Windows program into dist\. Needs Stashy.bat to have run once.
setlocal
cd /d "%~dp0\.."
if not exist installer\.venv\Scripts\python.exe .venv\Scripts\python.exe -m venv installer\.venv
if errorlevel 1 goto :failed
installer\.venv\Scripts\python.exe -m pip install -q --disable-pip-version-check -r requirements.txt -r installer\requirements.txt
if errorlevel 1 goto :failed
installer\.venv\Scripts\python.exe installer\build.py
if errorlevel 1 goto :failed
pause
exit /b 0

:failed
echo  The build failed - see the messages above.
pause
exit /b 1
