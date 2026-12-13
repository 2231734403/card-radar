@echo off
rem Bandori biweekly scrape entry (pure ASCII).
rem Own runner log per scraper (T26): concurrent >> to one shared file makes
rem the losers fail silently with errorlevel 0 (boot catch-up fires all four).
cd /d "%~dp0.."
if not exist data\logs mkdir data\logs
py -X utf8 scraper\bandori_scrape.py %* >> data\logs\runner_bandori.log 2>&1
if errorlevel 1 powershell -NoProfile -ExecutionPolicy Bypass -File scripts\popup_fail.ps1 -Module "Bandori" -LogFile "bandori_scrape.log" -RetryCmd "scripts\run_bandori_scrape.cmd"
exit /b 0
