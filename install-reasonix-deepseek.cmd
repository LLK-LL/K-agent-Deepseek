@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-reasonix-deepseek.ps1" %*
exit /b %ERRORLEVEL%
