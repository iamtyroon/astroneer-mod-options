@echo off
setlocal
py -3 -c "import sys;assert sys.version_info >= (3,10)" >nul 2>&1
if not errorlevel 1 (
  py -3 "%~dp0guided_install.py"
  goto :done
)
python -c "import sys;assert sys.version_info >= (3,10)" >nul 2>&1
if not errorlevel 1 (
  python "%~dp0guided_install.py"
  goto :done
)
echo Python 3.10 or newer was not found. Install Python from https://www.python.org/downloads/windows/
echo Choose the normal per-user installation and Python launcher, then run Setup.cmd again.
:done
pause
