@echo off
setlocal
set "collector_csc=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%collector_csc%" set "collector_csc=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
pushd "%~dp0"
"%collector_csc%" /nologo /utf8output /codepage:65001 /langversion:5 /target:exe /optimize+ /warnaserror+ /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /out:uart_collector.exe Program.cs CaptureData.cs CollectorForm.cs EnglishUi.cs
set "collector_exit=%errorlevel%"
popd
exit /b %collector_exit%
