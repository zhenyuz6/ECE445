@echo off
setlocal
set "banana_detector=%~dp0tools\banana_detector\banana_detector.exe"
if not exist "%banana_detector%" (
    echo The banana detector is missing. Run tools\banana_detector\build.cmd first.
    exit /b 1
)
start "" "%banana_detector%"
