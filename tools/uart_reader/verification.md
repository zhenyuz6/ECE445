# 验证记录

日期：2026-11-01。

- 使用本机 Visual Studio 2019 MSVC 14.29、C++17、/W4 /WX、静态运行库编译通过，无第三方运行依赖。
- 协议测试通过：17 列映射、负温度、百分之一单位、UInt32 时间上限、无效状态、缺列/多列/非数字/范围错误及二进制诊断。
- 串口枚举实测：COM3 -> \Device\Silabser0。
- 使用 COM3 / 115200 / 8N1 / 无流控实测约 15 秒。成功独占打开串口，收到 bytes=0、lines=0、sensor rows=0。
- 驱动曾报告串口错误位 0x10（BREAK）；这不是有效的传感器数据，也不能单独用来判定某个器件损坏。
- 用户确认测试时已连接 PCB GND/TX，J1 已供电，回环短接已拆掉。当前没有验证到任何来自 MCU 的传感器 CSV。
- 程序正常超时退出并释放串口。日志：logs/uart_reader_initial_test.log；原始捕获文件 logs/uart_reader_initial_capture.bin 大小为 0。
- --list、--help 已运行；不存在的 COM256 返回错误码 2，非法波特率被拒绝。
- 本次只创建电脑端读取程序，没有改动或重新烧录 MCU 固件。
- 后续需要通过 STM32 运行状态、TX 波形/电平及实际接线继续定位无数据问题。

可执行文件 SHA256：`ec06767522c5fed2356f05cbaae7689b91c801fe7b062f334df53adc51d1af2c`。

## ST-Link 运行状态检查

在用户重新连接 ST-Link 后，使用 Hot Plug 模式只读检查，没有重新烧录或改动 MCU 代码。

- STM32F07x，Device ID 0x448，探针报告电压 3.32 V。
- sensor_data 位于 0x20000000。两次 uptime_ms 读数从 21727 增至 88244，后续增至 201287；说明主循环持续运行。
- 初次读取四路 adc_raw 约 [760,782,1689,1]，adc_mv 约 [610,628,1356,1]；ADC/SHT31 valid 为 1。
- uart_error_count=0、heater_output_mask=7、fatal_error=0。
- USART1 CR1=0x0000000D，BRR=0x00000045，CR2=0、CR3=0。USART1 已启用收发，波特率配置与 8 MHz 时钟下的 115200 一致。
- USART1 ISR=0x006200D2 或 0x006200F2，TXE/TC 为 1；TDR 最后为 0x0A（换行）。这些内部状态不能替代 TX 的物理波形测量。
- GPIOA MODER=0x282800FF、AFRH=0x00000110，PA9/PA10 已配置为 AF1；与 ST 数据手册的 USART1_TX/RX 映射一致。
- GPIOA IDR 多次读数 0x0000DDC0 / 0x0000FDC0，其中 PA9 bit9 均为 0。
- 用户断开 PCB TX 到转接器 RXD 的信号线后，GPIOA IDR 仍为 0x0000DDC0；正在等待万用表测量 J3-2 对 GND 的实际电压。
- 再次实际打开 COM3 读取约 8 秒：仍为 0 字节，并报告 BREAK=0x10。日志为 logs/uart_reader_with_stlink_test.log。
- PCB 文件中 U1 的 30 脚连 /UART_TX 至 J3-2；36 脚 VDDIO2 的设计网络为 /3V3。尚未实测该电源引脚，也未确认有焊接或器件损伤。

参考：[STM32F072 数据手册](https://www.st.com/resource/en/datasheet/stm32f072cb.pdf)。

## 万用表读数与判断限制

用户随后测得 J3-2 对 J3-1 约 0.8 V，并指出万用表可能显示串行波形平均值。
这是需要保留的测量限制：软件读到的 PA9 低电平都是离散采样，不能单独证明引脚一直为低；未据此确认短路或器件损坏。
按现有固件约每秒发送一行、缓冲区最多 255 字节、115200/8N1 计算，一行最多约 22.1 ms，其余时间正常 UART TX 应为空闲高。
因此正常短突发通信的整秒平均电压仍通常接近 3.3 V，0.8 V 需要用逻辑分析仪/示波器进一步核对，不能仅用正常发送的平均效应解释或直接判定故障。
下一项建议是保持转接器 RXD 断开，逻辑分析仪共地并采集 J3-2，采样率至少约 2 MS/s（优先 10 MS/s），持续至少 3 秒，使用 115200/8N1、LSB first、非反相 UART 解码。
逻辑分析仪提供门限判定和时序，不替代模拟电压波形测量。
