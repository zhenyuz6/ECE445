@echo off
setlocal
set "collector=%~dp0tools\uart_collector\uart_collector.exe"
if not exist "%collector%" (
    echo The collector is missing. Run tools\uart_collector\build.cmd first.
    exit /b 1
)
"%collector%" %*
exit /b %errorlevel%
