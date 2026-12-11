# CP210x 驱动与 STM32 UART 参数核对

日期：2026-11-01。此次为只读核对。

## 本机驱动

- 设备：Silicon Labs CP210x USB to UART Bridge（COM3）。
- USB Hardware ID：VID_10C4 / PID_EA60。
- 服务和文件：silabser，C:/Windows/System32/drivers/silabser.sys。
- 提供商：Silicon Laboratories Inc.；文件和安装包版本均为 6.7.6.2130；DriverDate=2018-05-23。
- INF：oem29.inf，原始名称 slabvcp.inf；匹配 ID 为 USB\VID_10C4&PID_EA60。
- PnP 状态：Started；签名：Microsoft Windows Hardware Compatibility Publisher。
- Driver Status=Best Ranked / Installed 仅表示现有本机候选驱动中的选择，不代表互联网最新版本。
- 另有 2016-09-19 的 6.7.4.261 存于驱动仓库，但未被选用。
- 系统 DisplayVersion=23H2、CurrentBuildNumber=22631、UBR=6199。
- Silicon Labs 官方下载页当前列出 Universal Windows Driver v11.6.0，页面日期 2026-10-02。当前版本较旧，但设备 ID 匹配、已启动；用户此前报告回环成功，目前不能据此认定或排除兼容问题。

## 电脑端实际串口状态

使用 mode.com COM3: 查询到：115200，Parity=None，8 数据位，1 停止位；XON/XOFF、CTS、DSR 流控均 OFF；DTR、RTS 均 OFF。
电脑端 Read-UART.cmd 的程序同样主动设置这些参数。

## 芯片实际固件与配置

- Hot Plug 只读连接 STM32F07x，Device ID=0x448，探针报告电压=3.32 V。
- 从 Flash 0x08000000 读取当前固件覆盖的 22064 字节，与工程 Debug ELF 经 objcopy 导出的二进制逐字节完全一致。
- 期望镜像与实读镜像 SHA256 均为 84a4edba9fab02498171e6a71110fa15e77326c4c894d79f9d9f27266ba08533。
- RCC_CR=0x00005583；RCC_CFGR=0；RCC_CFGR3=0。SYSCLK 为内部 HSI 标称 8 MHz，无 AHB/APB 分频，USART1 时钟源为 PCLK。
- USART1 CR1=0x0000000D、CR2=0、CR3=0、BRR=0x00000045（69）。UE/TE/RE 已启用，8 位数据、无校验、1 停止位、无硬件流控、16 倍过采样、非反相、LSB first。
- 按标称 8 MHz 计算，8,000,000/69 约为 115942 baud，相对 115200 约 +0.64%，是分频取整结果；没有把 MCU 配成 9600 或其他波特率。物理位宽仍需要逻辑分析仪确认。
- GPIOA MODER=0x282800FF、AFRH=0x00000110：PA9 / PA10 为 AF1，分别为 USART1_TX / RX，PCB 连接 J3-2 / J3-3。
- USART1 TDR 最后值为 0x0A；ISR=0x006200F2，TXE/TC 置位。uart_error_count=0、fatal_error=0、heater_output_mask=7。
- 这些内部状态说明发送流程未超时，并不等同于已经测得正确的引脚波形；此前 PA9 的离散低电平读数和万用表约 0.8 V 仍需波形测量解释。

## 输出协议与匹配

约每秒一次，ASCII CSV 文本，CRLF 换行，17 列：

ms,adc0,adc1,adc2,adc3,mv0,mv1,mv2,mv3,vdda_mv,temp_c_x100,rh_pct_x100,adc_valid,voltage_valid,sht31_valid,adc_error,sht31_error

温湿度字段除以 100 得到摄氏度和 %RH。PC 解析器与字段顺序一致。
串口传输参数已匹配；驱动版本较旧，可以将官方驱动更新前后的回环/实际接收作为后续对照，但不能预先把无数据归因于驱动。

## 来源

- https://www.silabs.com/software-and-tools/usb-to-uart-bridge-vcp-drivers?tab=downloads
- https://www.silabs.com/documents/public/application-notes/an220-usb-driver-customization.pdf
- https://www.st.com/resource/en/datasheet/stm32f072cb.pdf
- 本机 pnputil /enum-devices /class Ports /connected /drivers、mode COM3、STM32CubeProgrammer 只读结果，以及当前工程 Core/Src/usart.c、main.c、sensor_monitor.c。
