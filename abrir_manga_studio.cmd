@echo off
chcp 65001 >nul
title Generador de Narracion de Mangas
cd /d "%~dp0"

if not exist "generar_manga.py" (
    echo [ERROR] No se encontro generar_manga.py en esta carpeta:
    echo %cd%
    pause
    exit /b 1
)

where python >nul 2>&1
if not errorlevel 1 (
    python "generar_manga.py"
    goto :verificar_salida
)

where py >nul 2>&1
if not errorlevel 1 (
    py "generar_manga.py"
    goto :verificar_salida
)

echo [ERROR] No se encontro Python en el PATH.
pause
exit /b 1

:verificar_salida
if %errorlevel% neq 0 (
    echo.
    echo El programa se cerro con un error. Revisa el mensaje de arriba.
    pause
)