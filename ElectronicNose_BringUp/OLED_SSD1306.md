# SSD1306 屏幕接线和使用

2026-11-01：已完成 SSD1306 128×64 I2C 显示固件并编译通过（0 errors、0 warnings）。用户的屏幕尚未飞线，本次未烧录、未做实屏验证。

## 接线

OLED 与板上的 SHT31 共用 I2C1，不需要新增 MCU 引脚。先断开整板电源，再按屏幕上的引脚文字接线，不要按排针左右顺序猜测。

| OLED 引脚 | PCB 连接 | 可用的飞线位置 |
| --- | --- | --- |
| VCC | 板上 3.3 V | 3V3 电源网络 |
| GND | 板上 GND | 地网络，例如 J3-1 |
| SCL | PB6 / I2C_SCL | R27 的总线端（PCB pad 2，连接 PB6 的一端） |
| SDA | PB7 / I2C_SDA | R28 的总线端（PCB pad 2，连接 PB7 的一端） |

R27/R28 均为现有 4.7 kΩ 上拉电阻；它们的 pad 1 是 3V3，不能把 SCL/SDA 飞到该端。也可以接到 SHT31 的同名信号网络。已有上拉可共用，初次接线不必再加上拉。屏幕使用 3.3 V 供电，使模块可能自带的上拉也保持在 3.3 V。

固件保留 PB6/PB7、100 kHz I2C1 配置。SHT31 的 7 位地址为 0x44；显示驱动自动尝试 0x3C 和 0x3D，无需手工修改地址。

## 下载和运行

1. 在 STM32CubeIDE 打开 `ElectronicNose_BringUp` 工程。若 IDE 未显示新增文件，先选中工程按 F5 刷新。
2. 接好 OLED，接通 J1 USB-C 整板电源，连接 ST-Link 到电脑及 J2。J4（BOOT0）保持断开。
3. 按 Ctrl+B 编译，选择现有 `ElectronicNose_BringUp Debug` 配置，按 F11 下载。若有旧调试会话，先 Terminate。
4. 下载成功后，若程序停在 `main()` 或断点，按 F8 / Resume。通常运行后约一秒内出现第一幅画面。
5. 固件写入 Flash 后可脱离 ST-Link，整板重新上电会自动运行；显示不需要 UART 转 USB。

使用现有 `.ioc` 配置编译即可。当前固件启动后开启四路加热。

## 屏幕内容

布局示例，下面数字只是模拟数据：

```text
E-NOSE  HEAT:0407
CH   RAW     mV
CH0 1234  990mV
CH1 2345 1882mV
CH2 3456 2772mV
CH3 1241 1000mV
T:25.30C RH:48.2%
A1 V1 S1 12s
```

| 字段 | 含义 |
| --- | --- |
| CH0 / CH1 / CH2 / CH3 | MQ-3B / MQ135 / MQ136 / MQ138；分别连接 PA0 / PA1 / PA2 / PA3 |
| RAW | 12 位 ADC 原始计数，范围 0–4095 |
| mV | CH0–CH3 均为 ADC 引脚电压，使用 VREFINT 估算 VDDA 后换算 |
| T / RH | SHT31 温度（°C）和相对湿度（%） |
| A / V / S | ADC 原始采样有效 / 电压换算有效 / SHT31 数据有效；1 有效，0 无效 |
| HEAT:0407 | GPIO 输出位掩码的十六进制值，PB0、PB1、PB2、PB10 均已置高 |
| 末尾 s | 本次启动后已运行的秒数 |

读取失败时对应数值显示 `----` 或温湿度占位符，避免继续把旧值当作新测量值。未焊接的模拟通道可能浮动，非零值本身不代表连接了传感器。

屏幕目标刷新周期为 500 ms（约 2 次/秒），每幅画面显示同一次数据快照。ADC 原有采样周期约 100 ms，SHT31 约 1 s，UART 原有输出约 1 s。显示数据按 16 字节分段发送，每轮主循环最多发送一个显示数据包，让传感器任务继续运行。

屏幕未接或不应答时不会进入 `Error_Handler`，驱动约每 2 秒重试；OLED 缺席不会停止 ADC 采样或加热。两器件共用物理总线，若飞线把 SCL/SDA 拉低，温湿度通信也会受到影响。

## 屏幕不亮时用 ST-Link 看什么

在 Live Expressions 添加 `oled_status`：

| 字段 | 正常运行的预期 |
| --- | --- |
| present | 1：地址探测收到 ACK |
| initialized | 1：首帧和显示开启命令均已发送成功 |
| address_7bit | 0x3C 或 0x3D；十进制分别是 60、61 |
| frame_count | 持续增加 |
| error | 0 最近一帧完成；1 未发现屏幕，2 初始化失败，3 命令失败，4 图像数据失败 |
| i2c_hal_error | HAL 的 I2C 错误位 |
| error_count | 累计显示错误次数，正常连接后不应持续增加 |

这些字段证明 MCU 侧的通信状态，不能单独证明屏幕像素已实际点亮。继续展开 `sensor_data` 可查看全部传感器及有效标志。

## 文件和验证

- `Core/Src/oled_display.c`：初始化、地址探测、分段传输和失败重试。
- `Core/Src/oled_view.c`：文字布局、数值格式及帧缓冲生成。
- `Core/Src/main.c`：USER CODE 区的显示初始化及周期任务。
- `../logs/ssd1306_layout_preview.png`：模拟数据的布局预览，不是实屏照片或实测结果。
- `../logs/ssd1306_validation.md`：编译和主机模拟测试记录。
- `../backups/ElectronicNose_before_ssd1306_20261101.zip`：修改前备份。

参考：[用户指定的 128×64 SSD1306 模块](https://www.amazon.com/dp/B072Q2X2LL)、[SSD1306 数据手册](https://cdn-shop.adafruit.com/datasheets/SSD1306.pdf)。
