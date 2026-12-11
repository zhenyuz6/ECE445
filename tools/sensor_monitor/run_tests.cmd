@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2019\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
cl /nologo /W4 /WX /TC /std:c11 /I"ElectronicNose_BringUp\Core\Inc" "ElectronicNose_BringUp\Core\Src\sensor_math.c" "tests\sensor_math_tests.c" /Fo"tools\sensor_monitor\test-build\\" /Fe"tools\sensor_monitor\test-build\sensor_math_tests.exe"
if errorlevel 1 exit /b 1
"tools\sensor_monitor\test-build\sensor_math_tests.exe"
