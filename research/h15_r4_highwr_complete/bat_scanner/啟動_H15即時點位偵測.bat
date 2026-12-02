@echo off
chcp 65001 >nul
title H15 BTC / ETH / XAU 即時點位播報器 (不中斷｜不重複播報)
cd /d "%~dp0"

REM === 背景偵測秒數 (預設 20 秒) ===
set INTERVAL=20

REM === 可選：填入 Telegram Bot Token 與 Chat ID，新訊號同步推播到手機 ===
set H15_TG_TOKEN=
set H15_TG_CHAT_ID=

:LOOP
python H15_Spot_Signal_Scanner.py --interval %INTERVAL%
echo [系統提示] 程式異常退出，5 秒後自動重啟繼續偵測...
timeout /t 5 >nul
goto LOOP
