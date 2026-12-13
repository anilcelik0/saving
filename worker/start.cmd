@echo off
rem Saving statement worker: no console. Log: worker\worker.log
cd /d "%~dp0.."
start "" /b worker\.venv\Scripts\pythonw.exe -m worker
