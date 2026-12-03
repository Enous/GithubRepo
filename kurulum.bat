@echo off
setlocal
pushd "%~dp0" || exit /b 1

where git.exe >nul 2>&1
if errorlevel 1 (
    echo [HATA] Git bulunamadi. https://git-scm.com adresinden kurun.
    goto hata
)

set "VENV_PY=.venv\Scripts\python.exe"
if exist "%VENV_PY%" (
    "%VENV_PY%" -c "import sys" >nul 2>&1
    if not errorlevel 1 goto paketler
)

py -3 -c "import sys" >nul 2>&1
if not errorlevel 1 (
    py -3 -m venv .venv
) else (
    python -c "import sys" >nul 2>&1
    if errorlevel 1 (
        echo [HATA] Python 3 bulunamadi. https://www.python.org/downloads/ adresinden kurun.
        goto hata
    )
    python -m venv .venv
)
if errorlevel 1 goto hata

:paketler
"%VENV_PY%" -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo [HATA] Python Tkinter bileseni bulunamadi. Python kurulumunda Tcl/Tk secenegini etkinlestirin.
    goto hata
)
if /i "%~1"=="--otomatik" (
    "%VENV_PY%" -c "import customtkinter" >nul 2>&1
    if not errorlevel 1 goto tamam
)
echo GithubRepo paketleri kuruluyor...
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 goto hata

:tamam
popd
if /i "%~1"=="--otomatik" exit /b 0
echo Kurulum tamamlandi. Uygulamayi baslat.bat ile acabilirsiniz.
pause
exit /b 0

:hata
popd
if /i not "%~1"=="--otomatik" pause
exit /b 1
