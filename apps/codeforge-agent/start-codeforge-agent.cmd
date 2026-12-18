@echo off
rem CodeForge Agent launcher — double-click to start
setlocal
cd /d "%~dp0"
start "" "node_modules\electron\dist\electron.exe" .
endlocal
