@echo off
setlocal
cd /d "%~dp0.."
title EduAgent - Probar
set "VENV=%USERPROFILE%\.venvs\eduagent"
set "PY=%VENV%\Scripts\python.exe"
if exist "%PY%" goto ready
echo Preparando Python por primera vez, tarda unos minutos...
set "BASEPY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%BASEPY%" set "BASEPY=python"
"%BASEPY%" -m venv "%VENV%" || goto fail
"%PY%" -m pip install -q --disable-pip-version-check -r requirements.txt || goto fail
:ready
if not exist .env copy .env.example .env >nul
if not "%~1"=="" (set "OP=%~1" & set "ONCE=1" & goto run)
:menu
echo.
echo  ============ EDUAGENT ============
echo   1. Correr TODAS las pruebas
echo   2. Correr solo MIS pruebas (Generador)
echo   3. Abrir la app SIMULADA (sin clave)
echo   4. Abrir EduAgent en el navegador con IA REAL
echo   5. Poner mi API key (abre .env)
echo   0. Salir
echo  ==================================
set "OP="
set /p "OP=Elige un numero: "
:run
if "%OP%"=="1" "%PY%" -m pytest -q
if "%OP%"=="2" "%PY%" -m pytest tests/test_generador.py -v
if "%OP%"=="3" goto demo
if "%OP%"=="4" goto real
if "%OP%"=="5" notepad .env
if "%OP%"=="0" exit /b 0
if defined ONCE exit /b %errorlevel%
goto menu

:demo
echo Abriendo el chat simulado. Para apagar: Ctrl+C
start "" /min cmd /c "ping -n 6 127.0.0.1 >nul & start http://127.0.0.1:8001/"
"%PY%" probar\servidor_demo.py
goto after

:real
"%PY%" -c "import sys; from src.api.deps import get_llm_provider as g; sys.exit(type(g()).__name__=='UnconfiguredProvider')"
if errorlevel 1 (
  echo No hay API key. Pegala en GROQ_API_KEY=, guarda, cierra el Bloc de notas y elige 4 otra vez.
  if not defined ONCE notepad .env
  goto after
)
echo Abriendo http://127.0.0.1:8000/  Para apagar: Ctrl+C
start "" /min cmd /c "ping -n 6 127.0.0.1 >nul & start http://127.0.0.1:8000/"
"%PY%" -m uvicorn src.main:app --port 8000

:after
if defined ONCE exit /b
goto menu

:fail
echo No se pudo preparar Python. Instala Python 3.11 o superior y vuelve a intentar.
pause
exit /b 1
