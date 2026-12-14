@echo off
rem Run a Hicsum management command, for example:
rem   C:\Hicsum\deploy\windows\manage.cmd createsuperuser
cd /d "%~dp0..\.."
"venv\Scripts\python.exe" manage.py %*
