# 第一阶段：下载和串口输出

> 本文为第一阶段的历史记录。2026-10-29 已升级为四路 ADC 和 SHT31 采样固件，
> 已下载并通过实板验证；当前配置和操作步骤请查看同目录的 `SENSORS_STLINK.md`。

本阶段用于确认自制 PCB 上的 STM32 能下载程序并持续运行。
已完成 CubeMX 配置读取校验、初始化代码生成和 STM32CubeIDE Debug 编译。
编译通过不代表实物已验证；尚未向 PCB 下载程序。

## 当前配置

| 项目 | 设置 |
| --- | --- |
| MCU | STM32F072CBT6，LQFP48 |
| 时钟 | 内部 HSI，SYSCLK / HCLK / PCLK1 均为 8 MHz |
| 调试 | PA13 = SWDIO，PA14 = SWCLK |
| 串口 | USART1，PA9 = TX，PA10 = RX，115200，8N1，无流控 |
| 加热控制 | PB0 / PB1 / PB2 / PB10，推挽、低速、无上下拉、初始低电平 |
| 应用行为 | 启动信息，以及约每秒一次的运行提示；始终保持四路加热关闭 |
| 后续外设 | I2C1 和 ADC 尚未初始化；PC13 状态灯暂不驱动 |

初始化分放在 `Core/Src/gpio.c` 和 `Core/Src/usart.c`。
应用代码放在 `main.c` 的 `USER CODE` 区域，供后续 CubeMX 生成代码时保留。
`heartbeat_count` 可以在调试器中观察，每成功发送一次运行提示就递增。

## 在 STM32CubeIDE 中查看

1. 在工程上按 F5 刷新；如果 `.ioc` 原来已打开，请关闭后重新打开，读取磁盘上的配置。
2. 打开 `ElectronicNose_BringUp.ioc`，确认 PA9/PA10、PA13/PA14 和四路 HEAT_EN 的分配。
3. 当前源码已经生成，可直接执行 Project > Build Project。
4. 工程固定使用已安装的 STM32Cube FW_F0 V1.11.6。

## 第一次下载

先检查供电和接线，确认板上 5 V、3.3 V 正常，BOOT0 的 J4 保持断开。
J2 是 1.27 mm 间距的 2x5 接口，按焊盘编号接线：

| J2 焊盘 | 信号 |
| --- | --- |
| 2 | SWDIO |
| 4 | SWCLK |
| 3、5 或 9 | GND |
| 10 | NRST，建议接上 |
| 1 | 板上 3.3 V，只接具有 VTref 输入的探针参考端 |

若下载器标的是 3.3 V 电源输出，不能直接把它当作 VTref 输入使用，需先核对下载器型号。
J2 的 SWO 脚本阶段不接。

在 Debug Configurations 中选择该工程的 STM32 C/C++ Application，使用 ST-LINK / SWD。
下载后若停在 `main()`，按 Resume 继续运行，串口才会开始输出。

## 查看串口

J1 USB-C 仅用于整板供电，电脑数据通过 J3 连接 3.3 V 逻辑电平的 USB 转串口模块。

| 板上 J3 | 转串口模块 |
| --- | --- |
| 1：GND | GND |
| 2：TX | RX |
| 3：RX | TX |

整板独立供电时，转串口模块的电源脚先不接。
串口终端设置 115200、8 数据位、无校验、1 停止位、无流控。
打开终端后复位 PCB，应看到：

```text
ElectronicNose stage1 ready
USART1: 115200 8N1
Heaters: OFF
ALIVE heaters=OFF
ALIVE heaters=OFF
```

如果终端在启动之后才打开，可能只看到后续的 `ALIVE` 行，这是预期行为。
本阶段仅验证发送；尚未加入串口接收命令或加热开启命令。

通过标准：程序可以下载和运行，串口持续输出，四路 HEAT_EN 实测保持低电平。
下一阶段再加入 SHT31 温湿度读取和四路 ADC 采样。
