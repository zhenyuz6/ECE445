@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2019\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
pushd "%~dp0"
if not exist build mkdir build
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT uart_reader.cpp /Fo:build\uart_reader.obj /Fe:uart_reader.exe
if errorlevel 1 goto failed
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT protocol_tests.cpp /Fo:build\protocol_tests.obj /Fe:build\protocol_tests.exe
if errorlevel 1 goto failed
build\protocol_tests.exe
if errorlevel 1 goto failed
popd
exit /b 0
:failed
popd
exit /b 1
