@echo off
cd /d "%~dp0"
title Bot Duda (Telegram)
echo Bot rodando (log em work\bot.log). Feche esta janela para desligar.
powershell -NoProfile -Command "$ErrorActionPreference='Continue'; .\.venv\Scripts\python.exe -u bot.py 2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath work\bot.log"
pause
