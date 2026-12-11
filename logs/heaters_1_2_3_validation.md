# 第一至第三路加热固件验证

日期：2026-11-01。

- 用户确认第二、第三个气体传感器已焊接；沿用第一路加热。
- SensorMonitor_Init 完成外设初始化后，将 PB0 / HEAT_EN1、PB1 / HEAT_EN2、PB2 / HEAT_EN3 置高。PB10 / HEAT_EN4 保持低电平。
- GPIO 初始化阶段、Error_Handler 关闭全部加热的逻辑保留。正常运行时 heater_output_mask 预期为 7（0x0007）。
- UART 启动提示改为 heaters 1-3 ON; heater 4 OFF；ADC 100 ms、温湿度 1 s、UART 1 s 的周期未修改，CSV 列未修改。
- IOC 与修改前备份逐字节相同。已检查源码差异。
- Debug 编译通过，0 errors、0 warnings。text=21836、data=228、bss=2204 字节。构建日志：build_heaters_1_2_3.log。
- 固件文件：ElectronicNose_BringUp/Debug/ElectronicNose_BringUp.elf。
- 本次 STM32CubeProgrammer 枚举结果为 No ST-Link detected，因此尚未烧录到实板，也未验证新增加热通道的物理电压、采样值或 UART 输出。
- 完成下载并运行后应在 Live Expressions 检查 heater_output_mask=7；用万用表核对各传感器加热电压和带载 5 V 供电。
- 修改前完整工程已备份至 backups/ElectronicNose_before_heaters_1_2_3_20261101.zip。
