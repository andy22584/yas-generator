@echo off
setlocal

cd /d "%~dp0"

set PUERTO=5151
rem El puerto real vive en config.json (ver app.py) -- si ya existe (se
rem creo solo en una corrida anterior, o se cambio desde el engranaje de
rem Opciones en la app), se lee de ahi. Si no existe todavia, se usa el
rem default de arriba y app.py lo crea en su primer arranque.
for /f "usebackq delims=" %%P in (`venv\Scripts\python.exe -c "import json;print(json.load(open('config.json'))['puerto'])" 2^>nul`) do set PUERTO=%%P
set URL=http://127.0.0.1:%PUERTO%/

echo ============================================
echo   YAS Generator
echo   Puerto: %PUERTO%
echo   URL:    %URL%
echo ============================================
echo.

start "YAS Generator - servidor (cerrar esta ventana para apagarlo)" venv\Scripts\python.exe app.py

echo Esperando que el servidor arranque...
:esperar
curl -s -o NUL %URL%
if errorlevel 1 (
    timeout /t 1 /nobreak >nul
    goto esperar
)

echo Listo. Abriendo Chrome...
start chrome %URL%

echo.
echo El servidor sigue corriendo en la otra ventana de consola.
echo Cerra esa ventana cuando termines para apagarlo.
pause >nul
