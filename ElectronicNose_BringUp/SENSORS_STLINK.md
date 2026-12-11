# 用 ST-Link 查看传感器数据

2026-11-01 新增 SSD1306 OLED 支持：四路 ADC、温湿度也可在屏幕显示，接线和下载步骤见 [OLED_SSD1306.md](OLED_SSD1306.md)。显示固件已编译并通过主机模拟测试；屏幕尚未飞线，本次未烧录或验证实屏。以下 ST-Link 查看方法仍适用。

此版本使用 STM32F072 的 ADC 采集四路模拟输入，使用 I2C1 读取 SHT31。
所有结果保存在全局变量 `sensor_data`，通过现有 J2 / SWD 连接即可查看。
无需连接 J3、USB 转串口或 SWO。整板仍需要由 J1 USB-C 正常供电。

2026-10-29 已完成四路 ADC 和 SHT31 的编译、ST-Link 下载校验及实板运行验证。
当前固件启用 MQ-3B、MQ135、MQ136、MQ138 四路加热。正常运行时预期 `heater_output_mask=1031`（十六进制 `0x0407`）。

## 在哪里看结果

下载并运行固件后，在“现场表达式（Live Expressions）”添加并展开 `sensor_data` 查看实时数值。

以后从关闭状态重新操作：

1. 连接板子 J1 USB-C 电源，并连接 ST-Link 到电脑及 J2；J4（BOOT0）保持断开。
2. 打开 STM32CubeIDE，选择工作区 `D:\STM32CubeIDE_1.19.0\final`，打开 `ElectronicNose_BringUp` 工程。
3. 修改代码后按 Ctrl+Shift+S 保存全部文件，按 Ctrl+B 编译；本次保存的版本已编译通过。
4. 选择 `ElectronicNose_BringUp Debug` 配置，按 F11 开始下载和调试。若上一次调试仍在运行，先点红色方块 Terminate 结束旧会话。
5. Console 出现 `Download verified successfully` 表示下载并校验成功。若程序停在 `main()` 或断点，按 F8 / Resume 继续运行。
6. 打开 Window > Show View > Other...，搜索 `Live Expressions`；中文界面名称是“现场表达式”。已经打开时直接切换到该标签。
7. 在添加表达式的空白行输入 `sensor_data`，按 Enter。已经存在时不用重复添加。
8. 展开 `sensor_data`，再展开 `adc_raw` 和 `adc_mv` 数组，按下面的变量说明查看。
9. 确认 `adc_valid`、`voltage_valid`、`sht31_valid` 均为 1，两个 `sample_count` 持续增加，`fatal_error=0`。
10. 结束观察时点红色方块 Terminate 退出调试。固件写入 Flash 后，每次上电运行会自动采样并开启四路加热。

当前 `.launch` 已启用 Enable live expressions，SWV 保持关闭。
普通 Expressions 在程序暂停时更新；Live Expressions 在运行中定期刷新。
如果计数没有增加，先检查是否停在断点，再按 F8。暂停期间 ADC/I2C 采样也停止。
为连续观察，可用工具栏 Skip All Breakpoints 暂时跳过旧断点。当前已开启；以后需要用断点调试时，再切换关闭，快捷键 Ctrl+Alt+B。
双击“现场表达式”的标签可在最大化视图与普通布局之间切换。

建议添加：

```text
sensor_data.adc_raw[0]
sensor_data.adc_raw[1]
sensor_data.adc_raw[2]
sensor_data.adc_raw[3]
sensor_data.adc_mv[0]
sensor_data.adc_mv[1]
sensor_data.adc_mv[2]
sensor_data.adc_mv[3]
sensor_data.ch3_output_mv
sensor_data.ch3_gain_permille
sensor_data.temperature_c
sensor_data.humidity_pct
sensor_data.adc_valid
sensor_data.voltage_valid
sensor_data.sht31_valid
sensor_data.adc_sample_count
sensor_data.sht31_sample_count
sensor_data.adc_error
sensor_data.sht31_error
sensor_data.i2c_hal_error
sensor_data.vdda_mv
sensor_data.heater_output_mask
sensor_data.fatal_error
```

## 通道及单位

| 数组下标 | 传感器 | MCU / ADC | 测试点 |
| --- | --- | --- | --- |
| 0 | MQ-3B | PA0 / IN0 | TP4 |
| 1 | MQ135 | PA1 / IN1 | TP5 |
| 2 | MQ136 | PA2 / IN2 | TP6 |
| 3 | MQ138 | PA3 / IN3 | TP7 |

- `adc_raw[]`：12 位原始值，0 到 4095，约每 100 ms 更新一组。
- `adc_mv[]`：ADC 引脚处的电压，单位 mV，例如 1650 表示 1.650 V。
- UART 和 OLED 的第四路 mV 直接使用 `adc_mv[3]`。兼容已有 Live Expressions 的 `ch3_output_mv` 同步为该读数，`ch3_gain_permille` 在有效采样后为 1000，表示 1.000 倍。
- `vdda_mv`：由内部 VREFINT 和芯片出厂校准值估算的 ADC 参考电源电压。
- `temperature_c`：摄氏度，例如 25.30 表示 25.30 C。
- `humidity_pct`：相对湿度百分比，例如 48.20 表示 48.20 %RH。
- SHT31 约每秒读取一次，7 位地址 0x44，PB6=SCL，PB7=SDA，校验温度和湿度各自的 CRC。
- `temperature_c_x100`、`humidity_pct_x100` 是整数形式，例如 2530、4820，便于串口输出或保存。

`adc_mv[]` 对应板上的分压、运放之后的电压。100k / 150k 分压的理想比例为 0.6，
如果后续需要还原 MQ 原始输出电压，应在此基础上再除以 0.6，并考虑实测误差。
ADC 数据本身不是 ppm 浓度或气味分类结果。

## 如何判断数据有效

| 变量 | 正常情况 | 含义 |
| --- | --- | --- |
| `adc_valid` | 1 | 最新一组四路 ADC 原始值采集成功 |
| `voltage_valid` | 1 | 内部参考有效，电压换算可用 |
| `sht31_valid` | 1 | 最新温湿度读取成功且两组 CRC 均正确 |
| `adc_sample_count` | 持续增加，约每秒 10 次 | ADC 采样在进行 |
| `sht31_sample_count` | 持续增加，约每秒 1 次 | 温湿度采样在进行 |
| `fatal_error` | 0 | 没有进入初始化失败的 Error_Handler |
| `heater_output_mask` | 1031（`0x0407`） | PB0、PB1、PB2、PB10 均为高电平 |

首次温湿度读取成功前，两个浮点读数为 NaN，且 `sht31_valid=0`。
运行中某次读取失败时保留上次成功数值，同时清除对应的 valid 标志；
结合 `adc_last_ok_ms`、`sht31_last_ok_ms` 和 `uptime_ms` 判断数值是否已经过时。
传感器缺失、通信失败或 CRC 错误不会伪装成有效的零读数，也不会阻止另一类传感器继续采样。

`adc_valid=1` 只表示 ADC 转换成功，并不证明 MQ 已焊好或气敏元件已预热。
需要用万用表对照 TP4 到 TP7 的电压，验证模拟前端和通道对应关系。

## 错误代码

`adc_error`：0=正常，1=校准失败，2=启动失败，3=转换超时/失败，4=停止失败，
5=VREFINT/参考电压无效，6=溢出。代码 5 时原始值仍可能有效，但不能使用旧电压换算值。
`adc_hal_error` 保留 HAL 层的错误位。

`sht31_error`：0=正常，1=软复位命令失败，2=测量命令失败，3=读取失败，4=CRC 校验失败。
结合 `i2c_hal_error` 定位底层错误，其中位 0x04 表示 NACK。
如果 SHT31 尚未焊接、没有供电或地址/连线不对，常见表现是 valid=0、NACK、错误计数增加。
设备会每秒重试。超时或总线忙时会尝试重新初始化 I2C 外设。

## 本版本的加热状态

初始化完成后，PB0、PB1、PB2 和 PB10 置高，持续开启四路加热。GPIO 初始化时四路先关闭，进入 `Error_Handler` 时也强制关闭。
SHT31 的内部加热功能没有开启。

- `sensor_data.heater_output_mask=0x0407` 表示四个 GPIO 的输出锁存器均已置高。
- 确认四路加热时 J1 输入和 HEATER_5V 保持稳定，并实测各传感器的 H 端电压。
- 用万用表测量 MQ-3B 两个 H 加热端（U2 的 2、5 脚）之间的电压，应接近厂商规定的 5.0±0.1 V；需要板上 J1 USB-C 的 5 V 供电。
- 停止加热请断开板子的 5 V 电源（包括其他可能的供电路径）。固件每次上电恢复运行会重新开启四路。
- 先在清洁空气中预热并观察基线。厂商标准测试要求预热超过 48 小时；新传感器的初期读数漂移不能用来判断稳定性或浓度。
- 酒精测试让传感器接触挥发的蒸气，不把液体滴到传感器或 PCB；先观察接近蒸气和移开后的变化。
- 未加热时也可能读到变化；ADC 转换有效不等于气敏元件已处于规定工作温度。
- 加热前后对比可用 `adc_raw[]` 和 `adc_mv[]`，四路均为实际采样及电压换算结果。

[MQ-3B 官方手册](https://www.winsen-sensor.com/d/files/manual/mq-3b.pdf)

## 可选 UART 输出

如果以后连接 J3，USART1 仍为 115200 / 8N1 / 无流控，每秒输出一行 CSV，字段为：

```text
ms,adc0,adc1,adc2,adc3,mv0,mv1,mv2,mv3,vdda_mv,temp_c_x100,rh_pct_x100,adc_valid,voltage_valid,sht31_valid,adc_error,sht31_error
```

UART 未接线不影响 SWD 观察或采样；UART 发送错误只累计 `uart_error_count`。

## 验证依据

- STM32CubeIDE Debug 编译：最初版本见 `logs/build_sensor_monitor.log`，启用 MQ-3B 加热的版本见 `logs/build_mq3b_heater.log`，启用第一至第三路的版本见 `logs/build_heaters_1_2_3.log`。
- 实板验证记录：原始采集版本见 `logs/sensor_monitor_hardware_check.md`，单路加热版本见 `logs/mq3b_heater_hardware_check.md`，第一至第三路版本见 `logs/heaters_1_2_3_validation.md`。
- `tests/sensor_math_tests.c` 验证官方 CRC 示例、温湿度换算端点、正常帧、48 种单比特损坏、内部参考校准和 ADC 电压换算。
- [SHT3x-DIS 数据手册](https://sensirion.com/media/documents/213E6A3B/63A5A569/Datasheet_SHT3x_DIS.pdf)
- [STM32F072 数据手册](https://www.st.com/resource/en/datasheet/stm32f072cb.pdf)
