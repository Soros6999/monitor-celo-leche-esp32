@echo off
rem iniciar.bat - Abre la aplicacion con doble clic (Windows).
rem La primera vez crea el entorno virtual .venv e instala las librerias de
rem interfaz\requirements.txt; las siguientes veces solo abre la aplicacion.
rem Los textos van sin tildes: la consola de Windows no siempre las muestra bien.

cd /d "%~dp0"
set "VENV_PY=.venv\Scripts\python.exe"

rem Si el entorno ya existe y tiene las librerias, se abre de una vez
if exist "%VENV_PY%" (
    "%VENV_PY%" -c "import flet, flet_charts, paho.mqtt" >nul 2>nul && goto abrir
)

echo.
echo Preparando la aplicacion por primera vez (puede tardar unos minutos)...
echo.

if exist "%VENV_PY%" goto instalar

set "PYTHON="
where py >nul 2>nul && set "PYTHON=py -3"
if not defined PYTHON where python >nul 2>nul && set "PYTHON=python"
if not defined PYTHON goto sin_python

%PYTHON% -m venv .venv
if errorlevel 1 goto sin_python

:instalar
"%VENV_PY%" -m pip install -r interfaz\requirements.txt
if errorlevel 1 goto sin_internet

:abrir
"%VENV_PY%" interfaz\main.py %*
if errorlevel 1 pause
exit /b 0

:sin_python
echo No se encontro Python 3.
echo Instalelo desde https://www.python.org/downloads/ y, en el instalador,
echo marque la casilla "Add python.exe to PATH". Luego abra de nuevo este archivo.
pause
exit /b 1

:sin_internet
echo No se pudieron instalar las librerias.
echo Revise la conexion a internet y abra de nuevo este archivo.
pause
exit /b 1
