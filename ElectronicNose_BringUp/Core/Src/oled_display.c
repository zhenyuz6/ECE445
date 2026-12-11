#include "oled_display.h"
#include "oled_view.h"
#include "i2c.h"
#include "sensor_monitor.h"
#include <string.h>

#define OLED_REFRESH_MS      500U
#define OLED_RETRY_MS        2000U
#define OLED_POWER_ON_MS     100U
#define OLED_TIMEOUT_MS      10U
#define OLED_CHUNK_BYTES     16U

typedef enum
{
  DISPLAY_PROBE,
  DISPLAY_INIT,
  DISPLAY_FRAME_START,
  DISPLAY_SET_PAGE,
  DISPLAY_DATA,
  DISPLAY_ON,
  DISPLAY_WAIT
} DisplayState;

volatile OledStatus oled_status;
static DisplayState state;
static uint8_t frame[OLED_FRAME_BYTES];
static uint8_t page;
static uint8_t column;
static uint32_t power_on_ms;
static uint32_t last_probe_ms;
static uint32_t last_frame_start_ms;

static void Failed(uint32_t error, HAL_StatusTypeDef status)
{
  oled_status.present = 0U;
  oled_status.initialized = 0U;
  oled_status.error = error;
  oled_status.i2c_hal_error = HAL_I2C_GetError(&hi2c1);
  oled_status.error_count++;
  last_probe_ms = HAL_GetTick();
  state = DISPLAY_PROBE;
  /* No fatal error for an absent display. Restore the shared peripheral only
     after a timeout/busy fault; an ordinary OLED NACK does not reset I2C1. */
  if (status == HAL_BUSY || status == HAL_TIMEOUT)
  {
    if (HAL_I2C_DeInit(&hi2c1) == HAL_OK && HAL_I2C_Init(&hi2c1) == HAL_OK)
    {
      (void)HAL_I2CEx_ConfigAnalogFilter(&hi2c1, I2C_ANALOGFILTER_ENABLE);
      (void)HAL_I2CEx_ConfigDigitalFilter(&hi2c1, 0U);
    }
  }
}

static HAL_StatusTypeDef Write(const uint8_t *bytes, uint16_t length)
{
  return HAL_I2C_Master_Transmit(&hi2c1, (uint16_t)(oled_status.address_7bit << 1U),
                                 (uint8_t *)bytes, length, OLED_TIMEOUT_MS);
}

static void FrameComplete(void)
{
  oled_status.frame_count++;
  oled_status.last_ok_ms = HAL_GetTick();
  oled_status.error = OLED_OK;
  oled_status.i2c_hal_error = HAL_I2C_ERROR_NONE;
  state = DISPLAY_WAIT;
}

void OledDisplay_Init(void)
{
  memset((void *)&oled_status, 0, sizeof(oled_status));
  power_on_ms = HAL_GetTick();
  last_probe_ms = power_on_ms - OLED_RETRY_MS;
  last_frame_start_ms = power_on_ms;
  page = 0U;
  column = 0U;
  state = DISPLAY_PROBE;
}

void OledDisplay_Task(void)
{
  HAL_StatusTypeDef status;
  const uint32_t now = HAL_GetTick();
  if ((uint32_t)(now - power_on_ms) < OLED_POWER_ON_MS) return;

  switch (state)
  {
    case DISPLAY_PROBE:
    {
      static const uint8_t addresses[] = {0x3CU, 0x3DU};
      if ((uint32_t)(now - last_probe_ms) < OLED_RETRY_MS) return;
      last_probe_ms = now;
      oled_status.address_7bit = 0U;
      for (uint32_t i = 0U; i < sizeof(addresses); ++i)
      {
        status = HAL_I2C_IsDeviceReady(&hi2c1, (uint16_t)(addresses[i] << 1U), 1U, 3U);
        if (status == HAL_OK)
        {
          oled_status.address_7bit = addresses[i];
          oled_status.present = 1U;
          state = DISPLAY_INIT;
          return;
        }
        if (status == HAL_BUSY || status == HAL_TIMEOUT)
        {
          Failed(OLED_NOT_FOUND, status);
          return;
        }
      }
      Failed(OLED_NOT_FOUND, HAL_ERROR);
      return;
    }
    case DISPLAY_INIT:
    {
      /* SSD1306 128x64, internal charge pump, page addressing mode.
         Keep panel off until the first complete image has been written. */
      static const uint8_t commands[] = {
        0x00U, 0xAEU, 0xD5U, 0x80U, 0xA8U, 0x3FU, 0xD3U, 0x00U,
        0x40U, 0x8DU, 0x14U, 0x20U, 0x02U, 0xA1U, 0xC8U, 0xDAU,
        0x12U, 0x81U, 0x7FU, 0xD9U, 0xF1U, 0xDBU, 0x20U, 0xA4U,
        0xA6U, 0x2EU
      };
      status = Write(commands, (uint16_t)sizeof(commands));
      if (status != HAL_OK) { Failed(OLED_INIT_FAILED, status); return; }
      state = DISPLAY_FRAME_START;
      return;
    }
    case DISPLAY_FRAME_START:
    {
      char lines[OLED_PAGES][OLED_TEXT_COLS + 1U];
      /* Sampling and rendering both run in the main loop: this frame is a
         coherent snapshot, even though its I2C transfer spans many loop turns. */
      OledView_FormatLines(&sensor_data, lines);
      OledView_Render(frame, lines);
      page = 0U;
      column = 0U;
      last_frame_start_ms = now;
      state = DISPLAY_SET_PAGE;
      return;
    }
    case DISPLAY_SET_PAGE:
    {
      const uint8_t commands[] = {0x00U, (uint8_t)(0xB0U | page), 0x00U, 0x10U};
      status = Write(commands, (uint16_t)sizeof(commands));
      if (status != HAL_OK) { Failed(OLED_COMMAND_FAILED, status); return; }
      state = DISPLAY_DATA;
      return;
    }
    case DISPLAY_DATA:
    {
      uint8_t packet[OLED_CHUNK_BYTES + 1U];
      packet[0] = 0x40U;
      memcpy(&packet[1], &frame[(uint32_t)page * OLED_WIDTH + column], OLED_CHUNK_BYTES);
      status = Write(packet, (uint16_t)sizeof(packet));
      if (status != HAL_OK) { Failed(OLED_DATA_FAILED, status); return; }
      column = (uint8_t)(column + OLED_CHUNK_BYTES);
      if (column >= OLED_WIDTH)
      {
        column = 0U;
        page++;
        if (page < OLED_PAGES) state = DISPLAY_SET_PAGE;
        else if (oled_status.initialized == 0U) state = DISPLAY_ON;
        else FrameComplete();
      }
      return;
    }
    case DISPLAY_ON:
    {
      static const uint8_t commands[] = {0x00U, 0xAFU};
      status = Write(commands, (uint16_t)sizeof(commands));
      if (status != HAL_OK) { Failed(OLED_COMMAND_FAILED, status); return; }
      oled_status.initialized = 1U;
      FrameComplete();
      return;
    }
    case DISPLAY_WAIT:
      if ((uint32_t)(now - last_frame_start_ms) >= OLED_REFRESH_MS)
        state = DISPLAY_FRAME_START;
      return;
    default:
      state = DISPLAY_PROBE;
      return;
  }
}
