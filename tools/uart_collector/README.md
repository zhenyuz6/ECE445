# 电子鼻数据采集

在工作区双击 `Collect-UART.cmd`，或在 PowerShell 执行 `./Collect-UART.cmd`。程序使用 Windows .NET Framework 4.8 和工作区里的串口读取器。默认串口为 COM3，参数为 115200、8N1、无流控。

1. 释放 Tera Term 或其他终端占用的 COM3，然后点击 **Connect**。
2. 在 **Live Capture** 中确认读数更新，点击 **Start Saving**，选择一个新的 CSV 文件。默认目录为 `output/banana_training`。
3. **Pause Saving** 时界面继续显示实时数据。点击 **Resume Saving** 会接着写入当前文件。切换到另一份香蕉样本时，先点击 **Finish Saving**，再开一个新文件。
4. 在 **History** 中打开采集 CSV、现有终端 `.log` 或原始串口 `.bin`。表格预览最近 200 行，**Export CSV** 会保存全部有效行。

CSV 每行保存以下六列，温度单位是 °C，湿度单位是 %RH，四路电压单位是 mV。采集以 ADC、电压和温湿度的固件有效标志及错误码过滤数据。不同样本或熟度可用文件名区分，例如 `banana_fresh_01.csv`、`banana_ripe_01.csv`、`banana_overripe_01.csv`。

```csv
ch0_mv,ch1_mv,ch2_mv,ch3_mv,temperature_c,humidity_rh_pct
```

串口采集和完整 UART 日志导入时，电脑端使用同一行的 `adc3` 与 `vdda_mv` 重算 `ch3_mv`，获得 MQ138 所接 PA3 的实际电压，同时消除旧固件的 1.100–1.200 倍随机增益。仅含六列电压与温湿度的历史 CSV 按原记录值导入。

从 PowerShell 录制到按 Ctrl+C 停止，或在文件名后加秒数做定时采集。

```powershell
.\Collect-UART.cmd record .\output\banana_training\banana_ripe_01.csv
.\Collect-UART.cmd record .\output\banana_training\banana_ripe_02.csv 60
.\Collect-UART.cmd convert .\logs\uart_d3_removed_20261108_c70b084f.log .\output\banana_training\converted_example.csv
```

原有 `Read-UART.cmd` 可直接在终端查看原始或带单位的串口输出。采集窗口断开串口后，可切回该命令或 Tera Term。

电脑端源码在 `tools/uart_collector`，可运行该目录下的 `build.cmd` 重新编译。
