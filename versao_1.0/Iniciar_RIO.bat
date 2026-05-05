@echo off

if not DEFINED IS_MINIMIZED set IS_MINIMIZED=1 && start "" /min "%~dpnx0" %* && exit

title Sistema RIO - Boot Sequence
color 0D

chcp 65001 > nul

cd /d "C:\Documentos\R.I.O\versao_1.0"

echo ===============================================
echo         INICIANDO SISTEMAS DA RIO... :3          
echo ===============================================
echo.

start /b lms server start

timeout /t 5 /nobreak > nul

lms load google/gemma-3-1b

:: Chama a R.I.O (A tela do CMD vai sumir instantaneamente por causa do ctypes no Python!)
"%USERPROFILE%\AppData\Local\Programs\Python\Python313\python.exe" main.py

:: Quando você fechar a janela da R.I.O, o código continua escondido, desliga o servidor e finaliza.
lms unload --all
lms server stop
exit