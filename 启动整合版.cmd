@echo off
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
  echo Node.js is required. See README_DELIVERY.md.
  pause
  exit /b 1
)
if not exist node_modules\tsx\dist\cli.mjs (
  call npm.cmd ci --no-audit --no-fund
  if errorlevel 1 exit /b 1
)
if not exist dist\index.html (
  call npm.cmd run build
  if errorlevel 1 exit /b 1
)
echo Open http://127.0.0.1:3000 in your browser.
call npm.cmd start
pause
