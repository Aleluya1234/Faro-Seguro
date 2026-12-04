@echo off
setlocal
cd /d "%~dp0"
echo ==============================================
echo   SUBIR SISTEMA FARO SEGURO A GITHUB
echo ==============================================
echo.
git --version >nul 2>&1
if errorlevel 1 (
  echo No tienes Git instalado. Descargalo en https://git-scm.com/download/win
  echo Instalalo con todo por defecto y vuelve a abrir este archivo.
  pause
  exit /b 1
)
set /p URL=Pega aqui la URL de tu repositorio (ej: https://github.com/usuario/faro-seguro.git) y presiona Enter: 
if "%URL%"=="" (
  echo No escribiste la URL.
  pause
  exit /b 1
)
if not exist .git git init -b main
git config user.name "Benjamin Nahuelhuaique"
git config user.email "benja@users.noreply.github.com"
git add .
echo.
echo --- Revision de seguridad: archivos secretos que NO deben subirse ---
git ls-files | findstr /I /R "arduino_secrets\.h$ secretos\.json usuarios\.json key\.pem registro\.log \.venv" | findstr /V /I "example"
if not errorlevel 1 (
  echo.
  echo PELIGRO: hay archivos secretos en la lista. Se cancela la subida.
  pause
  exit /b 1
)
echo Todo bien: no hay secretos en la lista.
echo.
git commit -m "Sistema Faro Seguro: app Android, intermediario Flask y Arduino"
git branch -M main
git remote remove origin >nul 2>&1
git remote add origin %URL%
git pull origin main --allow-unrelated-histories --no-edit >nul 2>&1
echo.
echo Ahora se abrira una ventana para iniciar sesion en GitHub. Hazlo tu.
git push -u origin main
echo.
if errorlevel 1 (echo FALLO la subida. Copia el mensaje de arriba y mandamelo.) else (echo LISTO: proyecto subido a GitHub.)
pause
