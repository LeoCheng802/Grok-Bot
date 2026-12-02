@echo off
chcp 65001 >nul
title H15 BTC / ETH / XAU 高勝率點位監控（每 60 秒自動巡檢）
cd /d "%~dp0"

REM === 單筆固定風險 R (USDT) 與輪詢秒數 ===
set RISK_U=150
set INTERVAL=60

REM === 可選：填入你的 Telegram Bot Token 與 Chat ID，新訊號會同步推播到手機（留空則只在視窗提示） ===
set H15_TG_TOKEN=
set H15_TG_CHAT_ID=

python H15_Spot_Signal_Scanner.py --risk %RISK_U% --watch --interval %INTERVAL%
echo.
pause
