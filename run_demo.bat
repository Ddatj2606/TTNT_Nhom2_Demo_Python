@echo off
chcp 65001 >nul
cd /d "%~dp0"
title TTNT Nhom 2 - Demo Python Localhost (MOA & SLC)

echo ============================================================
echo   TTNT - NHOM 2 - 75DCTT26
echo   Dang khoi dong Demo Python Localhost (MOA & SLC)...
echo ============================================================

REM 1. Neu da co .venv cuc bo thi dung ngay
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import flask" >nul 2>&1
    if not errorlevel 1 (
        echo [OK] Dung moi truong ao .venv san co.
        ".venv\Scripts\python.exe" "webapp\app.py"
        goto :end
    )
)

REM 2. Tim Python he thong (uu tien python, sau do py -3)
set "SYS_PY="
where python >nul 2>&1
if not errorlevel 1 (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,8) else 1)" >nul 2>&1
    if not errorlevel 1 set "SYS_PY=python"
)
if not defined SYS_PY (
    where py >nul 2>&1
    if not errorlevel 1 (
        py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,8) else 1)" >nul 2>&1
        if not errorlevel 1 set "SYS_PY=py -3"
    )
)

if not defined SYS_PY (
    echo.
    echo [LOI] Khong tim thay Python 3.8+ tren may nay!
    echo Vui long tai va cai dat Python tai https://www.python.org/downloads/
    echo (Nho tich chon "Add Python to PATH" khi cai dat)
    echo.
    goto :end
)

REM 3. Neu Python he thong da co san Flask thi chay luon
%SYS_PY% -c "import flask" >nul 2>&1
if not errorlevel 1 (
    echo [OK] Dung Python he thong (%SYS_PY%) da co san Flask.
    %SYS_PY% "webapp\app.py"
    goto :end
)

REM 4. Tu dong tao .venv cuc bo va cai Flask lan dau
echo [INFO] Lan dau chay: dang tao moi truong ao .venv va cai Flask...
%SYS_PY% -m venv .venv
if errorlevel 1 (
    echo [LOI] Khong the tao moi truong ao .venv.
    goto :end
)

".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [LOI] Khong the cai dat Flask. Vui long kiem tra ket noi mang.
    goto :end
)

echo [OK] Cai dat thanh cong! Dang mo server va trinh duyet...
".venv\Scripts\python.exe" "webapp\app.py"

:end
echo.
pause
