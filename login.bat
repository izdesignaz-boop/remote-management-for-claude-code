@echo off
for /f "delims=" %%i in ('powershell -NoProfile -Command "(Get-ChildItem $env:LOCALAPPDATA\Claude-Data\*\claude-code\*\*\claude.exe | Sort-Object LastWriteTime | Select-Object -Last 1).FullName"') do set "CLAUDE=%%i"
"%CLAUDE%" auth login
pause
