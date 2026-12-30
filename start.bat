@echo off
rem Starts Petrom Dashboard. The first start also downloads the parts the app needs.
rem Messages have no diacritics: this window can show them wrongly.
title Petrom Dashboard
cd /d "%~dp0"

rem Run Python for real: on a new laptop the name "python" only opens the Microsoft Store.
python -c "import sys; sys.exit(sys.version_info[:2] < (3, 10))" >nul 2>nul
if %errorlevel% neq 0 goto fara_python

rem Installed already? The mark is a copy of requirements.txt, written only after a full install.
fc /b requirements.txt .venv\instalat.txt >nul 2>nul
if %errorlevel% equ 0 goto porneste

echo Prima pornire: descarc componentele aplicatiei. Poate dura cateva minute.
echo Nu inchide aceasta fereastra.
echo.
python -m venv --clear .venv
if %errorlevel% neq 0 goto fara_instalare
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt
if %errorlevel% neq 0 goto fara_instalare
copy /y requirements.txt .venv\instalat.txt >nul

:porneste
echo.
echo Dashboard-ul se deschide in browser.
echo Lasa aceasta fereastra deschisa cat lucrezi. Cand ai terminat, inchide-o din X.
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

:oprit
echo.
echo Aplicatia s-a oprit sau nu a putut porni. Citeste mesajul de mai sus.
echo.
pause
exit /b 1
