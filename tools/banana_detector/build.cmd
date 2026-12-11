@echo off
setlocal
set "detector_csc=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%detector_csc%" set "detector_csc=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
pushd "%~dp0"
"%detector_csc%" /nologo /utf8output /codepage:65001 /langversion:5 /target:winexe /optimize+ /warnaserror+ /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.DataVisualization.dll /reference:System.Web.Extensions.dll /out:banana_detector.exe DetectorForm.cs Detection.cs ..\uart_collector\CaptureData.cs ..\uart_collector\EnglishUi.cs
set "detector_exit=%errorlevel%"
popd
exit /b %detector_exit%
