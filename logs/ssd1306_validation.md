# SSD1306 firmware validation — 2026-11-01

Scope: add a 128×64 SSD1306 OLED on the existing I2C1 PB6/PB7 bus and display four ADC channels plus SHT31 temperature/humidity. The user requested firmware first because the display is not wired yet. No firmware download or physical display test was performed in this change.

## ARM build

STM32CubeIDE 1.19.0 headless Debug build completed with **0 errors, 0 warnings**. Full output: `build_ssd1306.log`.

```text
text=24832  data=228  bss=3284  total=28344
```

Flash load (text + data): 25,060 bytes. Static RAM (data + bss): 3,512 bytes, excluding stack/heap. Target STM32F072CB has 128 KiB Flash and 16 KiB RAM.

Artifact: `../ElectronicNose_BringUp/Debug/ElectronicNose_BringUp.elf`.

## Host tests

Command: `tests/run_oled_tests.cmd`, compiled with MSVC C11 `/W4 /WX`. Full output: `test_ssd1306.log`.

- View tests passed: channel mapping, raw/mV units, invalid/stale flags, negative temperature, humidity limits, valid ADC zero, bounded text and framebuffer, glyph row/column margins.
- Driver tests passed against a fake I2C HAL: initialization and page commands, complete emulated 1,024-byte GDDRAM comparison, 0x3C/0x3D addresses, first-frame display-on ordering, periodic refresh, at most one display write per task call, absent-display backoff, late connection, NACK recovery, timeout peripheral/filter restoration, sensor-state preservation, and timer rollover.
- `ssd1306_layout_preview.png` was rendered from the host test's example framebuffer and visually inspected for eight readable rows. It contains simulated values, not measurements from the PCB.

## Preservation checks

Compared byte-for-byte with `../backups/ElectronicNose_before_ssd1306_20261101.zip`:

- `ElectronicNose_BringUp.ioc`: unchanged.
- `Core/Src/i2c.c`: unchanged (100 kHz, PB6/PB7).
- `Core/Src/sensor_monitor.c`: unchanged (ADC/SHT31, first three heaters enabled).
- `Core/Src/gpio.c`: unchanged.
- `Core/Src/usart.c`: unchanged.

`main.c` has three additions inside USER CODE regions: display header, initialization call, and main-loop task call. Four new OLED source/header files implement the feature.

## Hardware verification still pending

After wiring and downloading, check actual OLED text and refresh, CH0–CH3 against `sensor_data`, SHT31 readings with both devices on the bus, and `oled_status.frame_count`. Passing host tests and a successful ARM build do not establish physical I2C wiring, display identification or pixel operation.
