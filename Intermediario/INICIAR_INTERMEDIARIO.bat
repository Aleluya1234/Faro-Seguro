@echo off
title Intermediario Faro Seguro
cd /d "%~dp0"
echo ============================================
echo  INTERMEDIARIO FARO SEGURO
echo ============================================
echo.
echo Paso 1: abriendo el puerto 8443 en el firewall.
echo Windows va a pedir permiso de administrador: presiona SI.
powershell -NoProfile -Command "Start-Process cmd -Verb RunAs -Wait -ArgumentList '/c netsh advfirewall firewall delete rule name=Faro8443 & netsh advfirewall firewall add rule name=Faro8443 dir=in action=allow protocol=TCP localport=8443 profile=any'"
echo.
echo Paso 2: iniciando el intermediario. NO cierres esta ventana mientras pruebas.
echo.
if not exist ".venv\Scripts\python.exe" (
  echo ERROR: no existe .venv\Scripts\python.exe
  pause
  exit /b 1
)
.venv\Scripts\python.exe intermediario.py
echo.
echo El intermediario se detuvo. Si hubo un error, copia el texto de arriba.
pause
