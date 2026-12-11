#include "oled_view.h"
#include "sensor_math.h"
#include <stdio.h>
#include <string.h>

typedef struct
{
  char character;
  uint8_t column[5];
} Glyph;

/* Five columns, seven pixels per glyph; bit zero is the top pixel. */
static const Glyph font[] = {
  {' ', {0x00,0x00,0x00,0x00,0x00}},
  {'-', {0x08,0x08,0x08,0x08,0x08}},
  {'.', {0x00,0x60,0x60,0x00,0x00}},
  {':', {0x00,0x36,0x36,0x00,0x00}},
  {'%', {0x63,0x13,0x08,0x64,0x63}},
  {'0', {0x3E,0x51,0x49,0x45,0x3E}},
  {'1', {0x00,0x42,0x7F,0x40,0x00}},
  {'2', {0x42,0x61,0x51,0x49,0x46}},
  {'3', {0x21,0x41,0x45,0x4B,0x31}},
  {'4', {0x18,0x14,0x12,0x7F,0x10}},
  {'5', {0x27,0x45,0x45,0x45,0x39}},
  {'6', {0x3C,0x4A,0x49,0x49,0x30}},
  {'7', {0x01,0x71,0x09,0x05,0x03}},
  {'8', {0x36,0x49,0x49,0x49,0x36}},
  {'9', {0x06,0x49,0x49,0x29,0x1E}},
  {'A', {0x7E,0x11,0x11,0x11,0x7E}},
  {'B', {0x7F,0x49,0x49,0x49,0x36}},
  {'C', {0x3E,0x41,0x41,0x41,0x22}},
  {'D', {0x7F,0x41,0x41,0x22,0x1C}},
  {'E', {0x7F,0x49,0x49,0x49,0x41}},
  {'F', {0x7F,0x09,0x09,0x09,0x01}},
  {'G', {0x3E,0x41,0x49,0x49,0x7A}},
  {'H', {0x7F,0x08,0x08,0x08,0x7F}},
  {'I', {0x00,0x41,0x7F,0x41,0x00}},
  {'J', {0x20,0x40,0x41,0x3F,0x01}},
  {'K', {0x7F,0x08,0x14,0x22,0x41}},
  {'L', {0x7F,0x40,0x40,0x40,0x40}},
  {'M', {0x7F,0x02,0x0C,0x02,0x7F}},
  {'N', {0x7F,0x04,0x08,0x10,0x7F}},
  {'O', {0x3E,0x41,0x41,0x41,0x3E}},
  {'P', {0x7F,0x09,0x09,0x09,0x06}},
  {'Q', {0x3E,0x41,0x51,0x21,0x5E}},
  {'R', {0x7F,0x09,0x19,0x29,0x46}},
  {'S', {0x46,0x49,0x49,0x49,0x31}},
  {'T', {0x01,0x01,0x7F,0x01,0x01}},
  {'U', {0x3F,0x40,0x40,0x40,0x3F}},
  {'V', {0x1F,0x20,0x40,0x20,0x1F}},
  {'W', {0x3F,0x40,0x38,0x40,0x3F}},
  {'X', {0x63,0x14,0x08,0x14,0x63}},
  {'Y', {0x07,0x08,0x70,0x08,0x07}},
  {'Z', {0x61,0x51,0x49,0x45,0x43}},
  {'m', {0x7C,0x04,0x18,0x04,0x78}},
  {'s', {0x48,0x54,0x54,0x54,0x24}}
};

static const uint8_t *FindGlyph(char character)
{
  for (uint32_t i = 0U; i < sizeof(font) / sizeof(font[0]); ++i)
  {
    if (font[i].character == character) return font[i].column;
  }
  return font[1].column;
}

void OledView_FormatLines(const volatile SensorData *data,
                          char lines[OLED_PAGES][OLED_TEXT_COLS + 1U])
{
  memset(lines, 0, OLED_PAGES * (OLED_TEXT_COLS + 1U));
  (void)snprintf(lines[0], OLED_TEXT_COLS + 1U, "E-NOSE  HEAT:%04lX",
                 (unsigned long)data->heater_output_mask);
  (void)snprintf(lines[1], OLED_TEXT_COLS + 1U, "CH   RAW     mV");
  for (uint32_t i = 0U; i < 4U; ++i)
  {
    char raw[12];
    char mv[12];
    if (data->adc_valid != 0U && data->adc_raw[i] <= 4095U)
      (void)snprintf(raw, sizeof(raw), "%4lu", (unsigned long)data->adc_raw[i]);
    else
      (void)snprintf(raw, sizeof(raw), "----");
    if (data->adc_valid != 0U && data->voltage_valid != 0U && data->adc_mv[i] <= SENSOR_ADC_MAX_MV)
      (void)snprintf(mv, sizeof(mv), "%4lu", (unsigned long)data->adc_mv[i]);
    else
      (void)snprintf(mv, sizeof(mv), "----");
    (void)snprintf(lines[i + 2U], OLED_TEXT_COLS + 1U, "CH%lu %.4s %.4smV",
                   (unsigned long)i, raw, mv);
  }
  if (data->sht31_valid != 0U && data->temperature_c_x100 >= -4500 &&
      data->temperature_c_x100 <= 13000 && data->humidity_pct_x100 <= 10000U)
  {
    const int32_t temperature = data->temperature_c_x100;
    const uint32_t magnitude = temperature < 0 ? 0U - (uint32_t)temperature : (uint32_t)temperature;
    const uint32_t humidity_tenths = (data->humidity_pct_x100 + 5U) / 10U;
    char temperature_text[14];
    char humidity_text[12];
    (void)snprintf(temperature_text, sizeof(temperature_text), "%s%lu.%02lu",
                   temperature < 0 ? "-" : "", (unsigned long)(magnitude / 100U),
                   (unsigned long)(magnitude % 100U));
    (void)snprintf(humidity_text, sizeof(humidity_text), "%lu.%lu",
                   (unsigned long)(humidity_tenths / 10U),
                   (unsigned long)(humidity_tenths % 10U));
    (void)snprintf(lines[6], OLED_TEXT_COLS + 1U, "T:%.7sC RH:%.5s%%", temperature_text, humidity_text);
  }
  else
  {
    (void)snprintf(lines[6], OLED_TEXT_COLS + 1U, "T:--.--C RH:--.-%%");
  }
  (void)snprintf(lines[7], OLED_TEXT_COLS + 1U, "A%lu V%lu S%lu %lus",
                 (unsigned long)(data->adc_valid != 0U),
                 (unsigned long)(data->voltage_valid != 0U),
                 (unsigned long)(data->sht31_valid != 0U),
                 (unsigned long)(data->uptime_ms / 1000U));
}

void OledView_Render(uint8_t frame[OLED_FRAME_BYTES],
                     char lines[OLED_PAGES][OLED_TEXT_COLS + 1U])
{
  memset(frame, 0, OLED_FRAME_BYTES);
  for (uint32_t page = 0U; page < OLED_PAGES; ++page)
  {
    for (uint32_t character = 0U;
         character < OLED_TEXT_COLS && lines[page][character] != '\0'; ++character)
    {
      const uint8_t *glyph = FindGlyph(lines[page][character]);
      for (uint32_t column = 0U; column < 5U; ++column)
        frame[page * OLED_WIDTH + character * 6U + column] = glyph[column];
    }
  }
}
