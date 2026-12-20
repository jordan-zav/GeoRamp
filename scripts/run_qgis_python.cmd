@echo off
setlocal
if not defined GEORAMP_QGIS_ROOT set "GEORAMP_QGIS_ROOT=C:\Program Files\QGIS 3.44.12"
set "GEORAMP_QGIS_PYTHON=%GEORAMP_QGIS_ROOT%\bin\python-qgis-ltr.bat"
if not exist "%GEORAMP_QGIS_PYTHON%" set "GEORAMP_QGIS_PYTHON=%GEORAMP_QGIS_ROOT%\bin\python-qgis.bat"
if not exist "%GEORAMP_QGIS_PYTHON%" (
    >&2 echo No QGIS Python launcher under "%GEORAMP_QGIS_ROOT%\bin".
    exit /b 1
)
call "%GEORAMP_QGIS_PYTHON%" %*
exit /b %errorlevel%
