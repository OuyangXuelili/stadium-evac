@echo off
chcp 65001 >nul
title Chay mo phong
cd /d "%~dp0"
if not exist "chay.py" (
  echo Hay giai nen ca file zip ra mot thu muc, roi bam CHAY.cmd trong thu muc do.
  pause
  exit /b 1
)
set "PYTHONUTF8=1"
set "UV=uv"
where uv >nul 2>nul
if errorlevel 1 set "UV=%~dp0.uv\uv.exe"
if "%UV%"=="uv" goto thuvien
if exist "%UV%" goto thuvien
echo Dang tai uv, cong cu cai Python, tu astral.sh...
set "UV_INSTALL_DIR=%~dp0.uv"
set "UV_NO_MODIFY_PATH=1"
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; irm https://astral.sh/uv/install.ps1 | iex"
if not exist "%UV%" goto loimang
:thuvien
echo Kiem tra Python va thu vien. Lan dau co the mat vai phut...
"%UV%" sync --frozen --no-dev --quiet
if errorlevel 1 goto loimang
".venv\Scripts\python.exe" -B chay.py %*
echo.
pause
exit /b
:loimang
echo.
echo Cai dat chua xong. Kiem tra mang Internet roi bam lai CHAY.cmd.
pause
exit /b 1
