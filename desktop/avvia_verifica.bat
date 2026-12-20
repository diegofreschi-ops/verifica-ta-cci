@echo off
rem ---------------------------------------------------------------------------
rem  Avvio di "Verifica TA CCI" su Windows
rem  Doppio clic su questo file. Deve stare nella stessa cartella di
rem  verifica_collegamento_analizzatore.py
rem  Serve Python 3.8 o successivo: https://www.python.org/downloads/
rem  L'interfaccia si apre in una finestra di Microsoft Edge (o Chrome).
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0"
set "SCRIPT=verifica_collegamento_analizzatore.py"
set "TEST=import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)"

if not exist "%SCRIPT%" goto :manca_script

rem 1) Python launcher senza finestra di console
pyw -3 -c "%TEST%" >nul 2>&1
if not errorlevel 1 (
    start "" pyw -3 "%SCRIPT%" %*
    exit /b 0
)
rem 2) pythonw nel PATH, senza console
pythonw -c "%TEST%" >nul 2>&1
if not errorlevel 1 (
    start "" pythonw "%SCRIPT%" %*
    exit /b 0
)
rem 3) py o python con console ridotta a icona
py -3 -c "%TEST%" >nul 2>&1
if not errorlevel 1 (
    start "Verifica TA CCI" /min py -3 "%SCRIPT%" %*
    exit /b 0
)
python -c "%TEST%" >nul 2>&1
if not errorlevel 1 (
    start "Verifica TA CCI" /min python "%SCRIPT%" %*
    exit /b 0
)

echo.
echo  Python 3.8 o successivo non trovato.
echo  Scaricalo da https://www.python.org/downloads/
echo  Durante l'installazione spunta "Add python.exe to PATH".
echo.
pause
exit /b 1

:manca_script
echo.
echo  Non trovo %SCRIPT% nella cartella:
echo  %~dp0
echo  Metti avvia_verifica.bat e %SCRIPT% nella stessa cartella.
echo.
pause
exit /b 1
