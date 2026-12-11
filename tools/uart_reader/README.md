# 终端读取电子鼻 UART

这是电脑端的串口读取程序，不修改 MCU 固件，也不发送串口命令。
已经按当前连接设置为 **COM3、115200、8N1、无流控**，DTR/RTS 关闭。
使用 Windows 自带串口接口，编译后的程序不需要安装 Python 或额外库。

## 直接运行

先关闭 Tera Term 的 COM3 连接，避免两个程序争用同一端口。
板子由 J1 USB-C 正常供电，J4 保持断开；拆掉回环测试的 TXD–RXD 短接。
至少连接 J3-1 GND → 转接器 GND、J3-2 TX → 转接器 TTL RXD。

在 PowerShell 或 CMD 中进入工程工作区后运行：

```powershell
cd D:\STM32CubeIDE_1.19.0\final
.\Read-UART.cmd
```

按 **Ctrl+C** 停止，串口会被释放。程序不需要 ST-Link。
当前固件运行时四路气体传感器会持续加热。停止加热需要断开板子的 5 V 电源。

## 输出与参数

默认将固件每秒一行的 17 列 CSV 转成带单位的文字：
四路 `raw`、四路 ADC 引脚电压 `mV`、温度 `T`、相对湿度 `RH`、参考电压 `VDDA`、有效标志及错误码。
数组顺序为 MQ-3B、MQ135、MQ136、MQ138。
当前固件的 `mv3` 为 PA3 的实际 ADC 电压换算结果，原始 ADC 计数在 `adc3`，参考电压在 `vdda_mv`。旧版固件记录的 `mv3` 曾乘以 1.100–1.200 的伪随机系数，历史数据可通过文件名或采集版本区分。
温湿度和电压的 valid 标志为 0 时显示 N/A，避免把旧值当成有效值；raw 是否有效请看 ADC 标志。
启动提示、CSV 表头和其他非传感器文本仍会显示，不伪造传感器数据。

```powershell
.\Read-UART.cmd --list
.\Read-UART.cmd --raw
.\Read-UART.cmd --hex --duration 15
.\Read-UART.cmd --port COM3 --baud 115200
.\Read-UART.cmd --log .\logs\uart_capture.csv
```

- `--list`：列出 COM1～COM256 中存在的串口。
- `--raw`：显示收到的原始文本行。
- `--hex`：同时显示收到的十六进制字节，用来排查乱码或没有换行的数据。
- `--duration 15`：读取约 15 秒后退出；默认一直读取。
- `--log 路径`：追加保存实际收到的原始字节；建议为每次实验使用新的文件名。

## 怎样判断结果

- `Opened COM3...`：电脑成功打开串口，不代表 MCU 已经发送数据。
- `Waiting: no UART bytes...` 且总字节数为 0：该时段电脑没有从 COM3 收到字节，应继续核对板子启动及 TX 连线。
- `TEXT abc123`：收到文本但不是固件的传感器 CSV，不能当成传感器测试通过。
- `Windows error 5`：通常端口被 Tera Term 或其他程序占用；也可能是系统访问权限问题。
- 串口错误位 BREAK / FRAME / PARITY：驱动报告了线路或帧错误，需要结合波形、电平和接线判断。

## 源码和验证

`build.cmd` 使用本机现有 Visual Studio 2019 C++ 编译器构建程序并运行协议解析测试。
测试覆盖 17 列映射、温湿度百分之一单位、负温度、无效标志和畸形输入。
实机串口读取的结果另见本目录 `verification.md`。

Windows 接口依据：[串口配置](https://learn.microsoft.com/en-us/windows/win32/devio/configuring-a-communications-resource)、[超时设置](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-commtimeouts)、[串口错误状态](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-clearcommerror)。
