@echo off
setlocal
pushd "%~dp0" || exit /b 1

call kurulum.bat --otomatik
if errorlevel 1 goto hata
".venv\Scripts\python.exe" enpai_manage.py
if errorlevel 1 goto hata

popd
exit /b 0

:hata
echo [HATA] GithubRepo baslatilamadi. Yukaridaki mesaji kontrol edin.
popd
pause
exit /b 1
