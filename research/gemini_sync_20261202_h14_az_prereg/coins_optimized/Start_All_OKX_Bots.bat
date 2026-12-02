@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ============================================================
echo   OKX Grok-Bot 自動掃描啟動器 (10x 直接實盤版)
echo   掃描目錄: %CD%
echo ============================================================

REM 偵測 Python 指令
set PY_CMD=
where python >nul 2>&1 && set PY_CMD=python
if not defined PY_CMD (where py >nul 2>&1 && set PY_CMD=py -3)
if not defined PY_CMD (
    echo [錯誤] 找不到 Python，請先安裝 Python 3 並勾選 Add to PATH。
    pause
    exit /b 1
)

REM 檢查 API 設定檔是否存在
if not exist ".env" if not exist "config.json" (
    echo [提醒] 本資料夾未偵測到 .env 或 config.json。
    echo        請確認已將 OKX API 金鑰放入本資料夾（或設為系統環境變數）。
    echo.
)

set /a COUNT=0
for %%F in ("*.py") do (
    set "FNAME=%%~nxF"
    if not "!FNAME:~0,1!"=="_" (
        set /a COUNT+=1
        echo [!COUNT!] 正在啟動: %%~nxF
        start "OKX Bot - %%~nF" cmd /k "chcp 65001 >nul && %PY_CMD% "%%~fF""
        timeout /t 1 /nobreak >nul
    )
)

if !COUNT!==0 (
    echo [提醒] 目前資料夾內沒有找到任何 .py 腳本。
) else (
    echo ------------------------------------------------------------
    echo 已自動掃描並啟動 !COUNT! 支 OKX 交易腳本！
    echo 之後只要把新幣種的 .py 丟進此資料夾，重開本 bat 就會自動一起跑。
    echo ------------------------------------------------------------
)
pause
