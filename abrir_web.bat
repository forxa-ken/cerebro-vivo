@echo off
rem Abre la web local de Cerebro Vivo. Antes cierra cualquier servidor web.py viejo que siga abierto.
cd /d "%~dp0"
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*guardianes*web.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
python .brain\guardianes\web.py
pause
