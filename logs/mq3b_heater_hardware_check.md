# MQ-3B 加热版本验证

日期：2026-10-29。

- 修改前工程备份：backups/ElectronicNose_before_MQ3B_heater_20261029.zip。
- 核对 PCB：U2=MQ-3B，H 端为引脚 2（HEATER_5V）、5（HEAT_RETURN1）；Q1=PMV16XN，源极接地、漏极接 HEAT_RETURN1，栅极由 HEAT_EN1 经门极电阻控制。
- 正常初始化结束仅 HEAT_EN1 / PB0 置高，其他三路仍为低电平；GPIO 初始化和 Error_Handler 仍强制四路关闭。
- 编译通过：0 errors、0 warnings，text=21840、data=228、bss=2204 字节。完整日志为 build_mq3b_heater.log。
- CubeIDE 使用既有 Debug 配置下载并校验，Console 显示 Download verified successfully。
- Live Expressions 实测 heater_output_mask=1、fatal_error=0。
- 运行快照约 uptime_ms=33633、adc_sample_count=336、sht31_sample_count=34；采样计数持续增加。
- adc_valid=1、voltage_valid=1、sht31_valid=1，ADC/I2C/SHT31 错误码和计数均为 0。
- 第一路预热期间 adc_raw[0] 约 1315、adc_mv[0] 约 1056 mV；其余三路约 0～1。未改变 ADC 增益或电压换算。
- 未测量物理加热电压或电流，尚不能仅凭 GPIO 状态证明加热电气参数符合规定；应实测 U2 引脚 2 与 5 之间的电压。
- 未完成空气基线稳定性、酒精响应或气体浓度标定。新固件每次上电会自动启用第一路加热；暂停或结束调试不保证关闭加热，停止需断开板子电源。
