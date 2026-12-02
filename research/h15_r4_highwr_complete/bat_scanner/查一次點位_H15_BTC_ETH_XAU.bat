@echo off
chcp 65001 >nul
title H15 BTC / ETH / XAU 高勝率點位查詢（單次掃描）
cd /d "%~dp0"

REM === 單筆固定風險 R (USDT)，可依你的習慣修改 ===
set RISK_U=150

python H15_Spot_Signal_Scanner.py --risk %RISK_U%
echo.
pause
