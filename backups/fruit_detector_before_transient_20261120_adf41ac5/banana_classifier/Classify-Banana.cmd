@echo off
setlocal
set "BANANA_BUNDLED_PYTHON=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%BANANA_BUNDLED_PYTHON%" (
    "%BANANA_BUNDLED_PYTHON%" "%~dp0banana_classifier.py" %*
) else (
    py -3 "%~dp0banana_classifier.py" %*
)
exit /b %errorlevel%
