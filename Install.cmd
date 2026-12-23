@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0" || exit /b 1
echo LinguaLocal Desktop 5.3 - setup for Windows 11 x64
echo This installs Python 3.12, Qt, Ollama and four translation models (about 25 GB) as needed.
echo Sets OLLAMA_MAX_LOADED_MODELS=1 for all Ollama apps in this user account.
echo Close LinguaLocal first. Internet access required. Run as your normal user.
pause
set "PY=%LocalAppData%\Programs\Python\Python312\python.exe"
if exist "%PY%" goto ready
set "PY=%ProgramFiles%\Python312\python.exe"
if exist "%PY%" goto ready
where winget.exe >nul 2>nul
if errorlevel 1 goto missing
winget install --id Python.Python.3.12 --exact --source winget --scope user
set "PY=%LocalAppData%\Programs\Python\Python312\python.exe"
if not exist "%PY%" goto missing
:ready
"%PY%" -I -X utf8 "%~dp0install.py"
if errorlevel 1 goto failed
echo Setup complete. See Diagnostics for enabled model and language combinations.
pause
exit /b 0
:missing
echo Requires Microsoft App Installer with WinGet and Python 3.12 x64 in its default folder.
:failed
echo Setup incomplete. Check the message above and retry Install.cmd.
pause
exit /b 1
