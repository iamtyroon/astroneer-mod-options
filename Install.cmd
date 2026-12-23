@echo off
py -3 "%~dp0guided_install.py"
if errorlevel 1 echo See README.md for install requirements and troubleshooting.
pause
