#include "oled_display.h"
#include "oled_view.h"
#include "i2c.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

I2C_HandleTypeDef hi2c1;
volatile SensorData sensor_data;
static uint32_t tick;
static uint16_t installed_address;
static uint32_t error_bits;
static uint32_t transfers;
static uint32_t data_packets;
static uint32_t deinit_count;
static uint32_t init_count;
static uint32_t filter_count;
static uint32_t command_count;
static uint32_t display_on_count;
static uint32_t mock_page;
static uint32_t mock_column;
static uint8_t gddram[OLED_FRAME_BYTES];
static HAL_StatusTypeDef fail_next_data;

static void Require(int condition, const char *message)
{
  if (!condition) { fprintf(stderr, "FAIL: %s\n", message); exit(1); }
}
uint32_t HAL_GetTick(void) { return tick; }
uint32_t HAL_I2C_GetError(I2C_HandleTypeDef *handle) { (void)handle; return error_bits; }
HAL_StatusTypeDef HAL_I2C_IsDeviceReady(I2C_HandleTypeDef *handle, uint16_t address,
                                      uint32_t trials, uint32_t timeout)
{
  Require(handle == &hi2c1 && trials == 1U && timeout <= 10U, "Bounded display probe");
  Require(address == 0x78U || address == 0x7AU, "Probe only OLED addresses, not SHT31");
  error_bits = address == installed_address ? 0U : 4U;
  return address == installed_address ? HAL_OK : HAL_ERROR;
}
HAL_StatusTypeDef HAL_I2C_Master_Transmit(I2C_HandleTypeDef *handle, uint16_t address,
                                        uint8_t *bytes, uint16_t length, uint32_t timeout)
{
  Require(handle == &hi2c1 && address == installed_address && timeout == 10U, "I2C target and timeout");
  transfers++;
  if (length == 17U && bytes[0] == 0x40U)
  {
    if (fail_next_data != HAL_OK)
    {
      HAL_StatusTypeDef failure = fail_next_data;
      fail_next_data = HAL_OK; error_bits = failure == HAL_TIMEOUT ? 0x20U : 4U;
      return failure;
    }
    Require(mock_page < 8U && mock_column <= 112U, "Page-mode GDDRAM bounds");
    memcpy(&gddram[mock_page * OLED_WIDTH + mock_column], &bytes[1], 16U);
    mock_column = (mock_column + 16U) % 128U;
    data_packets++;
  }
  else if (length == 4U && bytes[0] == 0U && (bytes[1] & 0xF8U) == 0xB0U)
  {
    Require(bytes[2] == 0U && bytes[3] == 0x10U, "Reset column at each page");
    mock_page = bytes[1] & 7U; mock_column = 0U;
  }
  else if (length == 26U)
  {
    Require(bytes[0] == 0U && bytes[1] == 0xAEU && bytes[4] == 0xA8U && bytes[5] == 0x3FU,
              "SSD1306 64-row init and panel initially off");
    Require(bytes[9] == 0x8DU && bytes[10] == 0x14U && bytes[11] == 0x20U && bytes[12] == 0x02U,
              "Internal charge pump and page addressing");
    command_count++;
  }
  else if (length == 2U && bytes[0] == 0U && bytes[1] == 0xAFU)
  {
    Require(data_packets >= 64U, "Write first full image before display-on");
    display_on_count++;
  }
  else Require(0, "Unexpected OLED packet");
  error_bits = 0U;
  return HAL_OK;
}
HAL_StatusTypeDef HAL_I2C_DeInit(I2C_HandleTypeDef *handle) { (void)handle; deinit_count++; return HAL_OK; }
HAL_StatusTypeDef HAL_I2C_Init(I2C_HandleTypeDef *handle) { (void)handle; init_count++; return HAL_OK; }
HAL_StatusTypeDef HAL_I2CEx_ConfigAnalogFilter(I2C_HandleTypeDef *handle, uint32_t value)
{ (void)handle; Require(value == I2C_ANALOGFILTER_ENABLE, "Restore analog filter"); filter_count++; return HAL_OK; }
HAL_StatusTypeDef HAL_I2CEx_ConfigDigitalFilter(I2C_HandleTypeDef *handle, uint32_t value)
{ (void)handle; Require(value == 0U, "Restore digital filter"); filter_count++; return HAL_OK; }

static void Reset(uint16_t address)
{
  memset((void *)&sensor_data, 0, sizeof(sensor_data));
  sensor_data.adc_valid = 1U; sensor_data.voltage_valid = 1U;
  sensor_data.adc_raw[0] = 1234U; sensor_data.adc_mv[0] = 990U;
  sensor_data.heater_output_mask = 7U;
  tick = 0U; installed_address = address; error_bits = 0U;
  transfers = data_packets = deinit_count = init_count = filter_count = command_count = display_on_count = 0U;
  mock_page = mock_column = 0U; fail_next_data = HAL_OK;
  memset(gddram, 0xA5, sizeof(gddram));
  OledDisplay_Init();
}
static void Step(void)
{
  const uint32_t before = transfers;
  OledDisplay_Task();
  Require(transfers - before <= 1U, "At most one display write per main-loop turn");
  tick += 4U;
}
static void UntilFrame(uint32_t count)
{
  for (uint32_t i = 0U; i < 1000U && oled_status.frame_count < count; ++i) Step();
  Require(oled_status.frame_count >= count, "Display eventually completes a frame");
}
static void UntilError(uint32_t count)
{
  for (uint32_t i = 0U; i < 1000U && oled_status.error_count < count; ++i) Step();
  Require(oled_status.error_count >= count, "Expected display failure is reported");
}
int main(void)
{
  uint8_t expected[OLED_FRAME_BYTES];
  char lines[OLED_PAGES][OLED_TEXT_COLS + 1U];
  Reset(0x78U);
  for (uint32_t i = 0U; i < 25U; ++i) Step();
  Require(transfers == 0U, "Nonblocking power-on wait");
  UntilFrame(1U);
  Require(oled_status.present == 1U && oled_status.initialized == 1U && oled_status.address_7bit == 0x3CU,
            "Detect and initialize address 0x3C");
  Require(data_packets == 64U && command_count == 1U && display_on_count == 1U,
            "Complete exactly one initial frame");
  OledView_FormatLines(&sensor_data, lines); OledView_Render(expected, lines);
  Require(memcmp(expected, gddram, sizeof(expected)) == 0, "I2C stream reproduces complete framebuffer");
  UntilFrame(2U);
  Require(display_on_count == 1U && oled_status.error_count == 0U, "Refresh without unnecessary reinitialization");

  Reset(0x7AU); UntilFrame(1U);
  Require(oled_status.address_7bit == 0x3DU, "Fallback address 0x3D");
  fail_next_data = HAL_ERROR;
  UntilError(1U);
  Require(oled_status.error == OLED_DATA_FAILED && oled_status.initialized == 0U, "Record transfer failure");
  Require(deinit_count == 0U, "NACK does not reset shared I2C peripheral");
  UntilFrame(2U);
  Require(oled_status.error == OLED_OK && oled_status.initialized == 1U, "Retry after failure");
  fail_next_data = HAL_TIMEOUT;
  const uint32_t errors_before = oled_status.error_count;
  UntilError(errors_before + 1U);
  Require(deinit_count == 1U && init_count == 1U && filter_count == 2U, "Recover peripheral after timeout");
  Require(sensor_data.adc_raw[0] == 1234U && sensor_data.heater_output_mask == 7U,
            "Display faults do not change sensor data or heaters");

  Reset(0U);
  for (uint32_t i = 0U; i < 1100U; ++i) Step();
  Require(oled_status.initialized == 0U && oled_status.error == OLED_NOT_FOUND &&
          oled_status.error_count == 3U && transfers == 0U, "Missing OLED uses 2-second probe backoff");
  installed_address = 0x78U; UntilFrame(1U);
  Require(oled_status.error == OLED_OK, "Late-connected OLED recovers");

  Reset(0x78U); tick = UINT32_MAX - 80U; OledDisplay_Init(); UntilFrame(1U);
  Require(oled_status.initialized == 1U, "Timers survive tick rollover");
  puts("PASS: OLED I2C packets, GDDRAM layout, addresses, refresh, missing display, NACK/timeout recovery and timer rollover.");
  return 0;
}
