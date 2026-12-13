@echo off
REM Lanzador opcional: pasa todos los argumentos a doctor.ps1 (por ejemplo -Resources -Login).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0doctor.ps1" %*
exit /b %ERRORLEVEL%
