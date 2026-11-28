@echo off
rem Borrar todo (spec 097 punto 17): deja este ordenador como estaba antes de preparar Cerebro Vivo. Simula, pregunta y luego borra.
rem Cierra antes la web local (su carpeta se va a borrar) y corre desde la carpeta temporal, nunca desde esta.
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*guardianes*web.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
cd /d "%TEMP%" & python -I -B "%~dp0.brain\guardianes\borrar_todo.py" & exit /b
