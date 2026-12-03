@echo off
chcp 65001 >nul
cd /d "%~dp0"
title H14-4B-Extended66 v1.3 (12多/12空)

REM === 山寨幣專用 Telegram 推播頻道（留空則沿用 .env / config.json 的 TG_BOT_TOKEN 與 TG_CHAT_ID） ===
set H14_ALT_TG_TOKEN=
set H14_ALT_TG_CHAT_ID=

set PY_CMD=
where python >nul 2>&1 && set PY_CMD=python
if not defined PY_CMD (where py >nul 2>&1 && set PY_CMD=py -3)
if not defined PY_CMD (
    echo [錯誤] 找不到 Python 3，請先安裝並勾選 Add to PATH。
    pause
    exit /b 1
)
%PY_CMD% "H14_4B_Extended66_Orchestrator.py"
pause
