# 传感器实板验证记录

日期：2026-10-29。工程：ElectronicNose_BringUp，MCU：STM32F072CBT6。

- Debug 编译通过：0 errors、0 warnings。text=21788、data=228、bss=2204 字节。
- 通过 ST-Link / SWD 下载，Console 显示 Download verified successfully。
- CubeIDE “现场表达式（Live Expressions）”直接读取 sensor_data；未连接 UART。
- 采样计数持续增加。观察快照：uptime_ms=56886、adc_sample_count=569、sht31_sample_count=57。
- 四路 ADC 已配置 PA0/IN0、PA1/IN1、PA2/IN2、PA3/IN3。用户确认目前只接入第一个气体传感器。
- 观察值约 adc_raw=[125,0,0,0]、adc_mv=[100,0,0,0] mV；其余三路尚未接入。
- 内部参考换算：vdda_mv=3285、vrefint_raw=1529、vrefint_cal=1522。
- SHT31 温度约 25.55 °C、相对湿度约 39.83 %RH，CRC 校验通过。读数随环境变化。
- adc_valid=1、voltage_valid=1、sht31_valid=1；所有错误码、错误计数及 fatal_error 均为 0。
- heater_output_mask=0。尚未验证加热、预热后的气敏响应或气体浓度标定。
- Live Expressions 已展开 sensor_data。Skip All Breakpoints 已开启，原有断点未删除。
