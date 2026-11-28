@echo off
rem Instalador de Cerebro Vivo (spec 097 punto 17, fase 4b). Lanza instalar_cerebro.ps1 sin cambiar la politica de PowerShell del equipo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar_cerebro.ps1" %*
pause
