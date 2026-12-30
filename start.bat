@echo off
rem Starts Petrom Dashboard. The first start also downloads the parts the app needs.
rem Messages have no diacritics: this window can show them wrongly.
title Petrom Dashboard
cd /d "%~dp0"

rem Run Python for real: on a new laptop the name "python" only opens the Microsoft Store.
python -c "import sys; sys.exit(sys.version_info[:2] < (3, 10))" >nul 2>nul
if %errorlevel% neq 0 goto fara_python

call :e_instalat
if %errorlevel% equ 0 goto porneste

rem One install at a time: two at once delete each other's files. Windows keeps the lock file
rem open for this window only, and lets go of it when the window closes. A second window can't
rem open it, so the install does not run there and STARE stays "ocupat".
set "STARE=ocupat"
9>"instalare.lock" call :instaleaza
if "%STARE%"=="gata" goto porneste
if "%STARE%"=="ocupat" goto ocupat
goto fara_instalare

:porneste
echo.
echo Dashboard-ul se deschide in browser.
echo Poti micsora aceasta fereastra. Cand ai terminat, apasa "Inchide aplicatia" in pagina.
echo.
.venv\Scripts\python.exe run.py
if %errorlevel% neq 0 goto oprit
exit /b 0

:fara_python
echo.
echo Nu gasesc Python pe acest laptop, sau versiunea este prea veche.
echo 1. Descarca Python de pe https://www.python.org/downloads/
echo 2. La instalare, bifeaza "Add python.exe to PATH".
echo 3. Deschide din nou start.bat.
echo.
pause
exit /b 1

:fara_instalare
echo.
echo Instalarea nu s-a terminat.
echo Verifica internetul si ca ai extras tot folderul din fisierul zip.
echo Apoi deschide din nou start.bat: instalarea o ia de la capat.
echo.
pause
exit /b 1

:ocupat
cls
echo.
echo Instalarea ruleaza deja in alta fereastra.
echo Asteapta sa se termine: dashboard-ul se deschide singur in browser.
echo Pe aceasta o poti inchide.
echo.
pause
exit /b 1

:oprit
echo.
echo Aplicatia s-a oprit sau nu a putut porni. Citeste mesajul de mai sus.
echo.
pause
exit /b 1

rem ---- helpers, used with "call" ----

:e_instalat
fc /b requirements.txt .venv\instalat.txt >nul 2>nul
rem 0 = installed. The mark is a copy of requirements.txt, written only after a full install.
exit /b %errorlevel%

:instaleaza
call :e_instalat
if %errorlevel% equ 0 set "STARE=gata" & exit /b 0
echo Prima pornire: descarc componentele aplicatiei. Poate dura cateva minute.
echo Nu inchide aceasta fereastra.
echo.
set "STARE=eroare"
python -m venv --clear .venv
if %errorlevel% neq 0 exit /b 1
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt
if %errorlevel% neq 0 exit /b 1
copy /y requirements.txt .venv\instalat.txt >nul
if %errorlevel% neq 0 exit /b 1
set "STARE=gata"
exit /b 0
