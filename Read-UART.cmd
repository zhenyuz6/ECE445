@echo off
setlocal
if not exist "%~dp0tools\uart_reader\uart_reader.exe" (
    echo UART reader executable is missing. Build it using tools\uart_reader\build.cmd.
    exit /b 1
)
"%~dp0tools\uart_reader\uart_reader.exe" %*
exit /b %errorlevel%
