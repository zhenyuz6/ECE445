@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2019\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
pushd "%~dp0.."
if not exist tools\oled_tests mkdir tools\oled_tests
cl /nologo /W4 /WX /TC /std:c11 /I ElectronicNose_BringUp\Core\Inc tests\oled_view_tests.c ElectronicNose_BringUp\Core\Src\oled_view.c /Fo:tools\oled_tests\ /Fe:tools\oled_tests\view_tests.exe
if errorlevel 1 goto failed
tools\oled_tests\view_tests.exe
if errorlevel 1 goto failed
cl /nologo /W4 /WX /TC /std:c11 /I tests\oled_stubs /I ElectronicNose_BringUp\Core\Inc tests\oled_driver_tests.c ElectronicNose_BringUp\Core\Src\oled_display.c ElectronicNose_BringUp\Core\Src\oled_view.c /Fo:tools\oled_tests\ /Fe:tools\oled_tests\driver_tests.exe
if errorlevel 1 goto failed
tools\oled_tests\driver_tests.exe
if errorlevel 1 goto failed
popd
exit /b 0
:failed
popd
exit /b 1
