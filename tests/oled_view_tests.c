#include "oled_view.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void Require(int condition, const char *message)
{
  if (!condition) { fprintf(stderr, "FAIL: %s\n", message); exit(1); }
}

int main(void)
{
  SensorData sample = {0};
  char lines[OLED_PAGES][OLED_TEXT_COLS + 1U];
  struct { uint8_t before[16]; uint8_t pixels[OLED_FRAME_BYTES]; uint8_t after[16]; } guarded;
  sample.uptime_ms = 12345U;
  sample.adc_valid = 1U;
  sample.voltage_valid = 1U;
  sample.sht31_valid = 1U;
  sample.heater_output_mask = 0x0407U;
  sample.adc_raw[0] = 1234U; sample.adc_raw[1] = 2345U; sample.adc_raw[2] = 3456U;
  sample.adc_mv[0] = 990U; sample.adc_mv[1] = 1882U; sample.adc_mv[2] = 2772U;
  sample.adc_raw[3] = 4095U; sample.adc_mv[3] = 3600U;
  sample.ch3_output_mv = 4320U; /* A stale legacy field must not affect the displayed measurement. */
  sample.temperature_c_x100 = 2530; sample.humidity_pct_x100 = 4820U;
  OledView_FormatLines(&sample, lines);
  Require(strcmp(lines[0], "E-NOSE  HEAT:0407") == 0, "Four heaters status formatting");
  Require(strcmp(lines[2], "CH0 1234  990mV") == 0, "CH0 column mapping");
  Require(strcmp(lines[3], "CH1 2345 1882mV") == 0, "CH1 column mapping");
  Require(strcmp(lines[4], "CH2 3456 2772mV") == 0, "CH2 column mapping");
  Require(strcmp(lines[5], "CH3 4095 3600mV") == 0, "CH3 shows the measured voltage");
  Require(strcmp(lines[6], "T:25.30C RH:48.2%") == 0, "Temperature and RH units");
  Require(strcmp(lines[7], "A1 V1 S1 12s") == 0, "Validity and uptime");
  memset(&guarded, 0xA5, sizeof(guarded));
  OledView_Render(guarded.pixels, lines);
  for (uint32_t i = 0U; i < 16U; ++i)
    Require(guarded.before[i] == 0xA5 && guarded.after[i] == 0xA5, "Framebuffer bounds");
  for (uint32_t page = 0U; page < OLED_PAGES; ++page)
  {
    uint32_t lit = 0U;
    for (uint32_t x = 0U; x < OLED_WIDTH; ++x)
    {
      lit |= guarded.pixels[page * OLED_WIDTH + x];
      Require((guarded.pixels[page * OLED_WIDTH + x] & 0x80U) == 0U, "Row spacing");
    }
    Require(lit != 0U && guarded.pixels[page * OLED_WIDTH + 127U] == 0U, "Visible row and right margin");
    Require(strlen(lines[page]) <= OLED_TEXT_COLS, "Text width");
  }
  FILE *preview = NULL;
  Require(fopen_s(&preview, "logs/ssd1306_preview_frame.bin", "wb") == 0 && preview != NULL, "Preview file");
  Require(fwrite(guarded.pixels, 1U, OLED_FRAME_BYTES, preview) == OLED_FRAME_BYTES, "Preview write");
  Require(fclose(preview) == 0, "Preview close");
  for (uint32_t page = 0U; page < OLED_PAGES; ++page) puts(lines[page]);

  sample.temperature_c_x100 = -4500; sample.humidity_pct_x100 = 10000U;
  OledView_FormatLines(&sample, lines);
  Require(strcmp(lines[6], "T:-45.00C RH:100.0%") == 0, "Negative temperature and max RH");
  sample.adc_valid = 0U; sample.voltage_valid = 0U; sample.sht31_valid = 0U;
  OledView_FormatLines(&sample, lines);
  Require(strcmp(lines[2], "CH0 ---- ----mV") == 0, "Do not present stale ADC values");
  Require(strcmp(lines[5], "CH3 ---- ----mV") == 0, "Do not present stale CH3 output");
  Require(strcmp(lines[6], "T:--.--C RH:--.-%") == 0, "Do not present stale SHT31 values");
  sample.adc_valid = 1U; sample.voltage_valid = 0U;
  OledView_FormatLines(&sample, lines);
  Require(strcmp(lines[2], "CH0 1234 ----mV") == 0, "Raw valid without VREF conversion");
  sample.uptime_ms = UINT32_MAX; sample.heater_output_mask = UINT32_MAX;
  sample.adc_raw[0] = UINT32_MAX; sample.adc_mv[0] = UINT32_MAX; sample.voltage_valid = 1U;
  OledView_FormatLines(&sample, lines);
  for (uint32_t page = 0U; page < OLED_PAGES; ++page)
    Require(strlen(lines[page]) <= OLED_TEXT_COLS, "Worst-case input text width");
  Require(strstr(lines[2], "----") != NULL, "Out-of-range ADC values");
  sample.adc_raw[3] = 0U; sample.adc_mv[3] = 0U;
  OledView_FormatLines(&sample, lines);
  Require(strcmp(lines[5], "CH3    0    0mV") == 0, "CH3 zero measurement");
  sample.adc_mv[3] = 3601U;
  OledView_FormatLines(&sample, lines);
  Require(strcmp(lines[5], "CH3    0 ----mV") == 0, "CH3 rejects out-of-range voltage");
  puts("PASS: OLED channel mapping, units, invalid/stale values, font layout and buffer bounds.");
  return 0;
}
