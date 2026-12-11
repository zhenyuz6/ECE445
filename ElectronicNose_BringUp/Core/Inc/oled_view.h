#ifndef OLED_VIEW_H
#define OLED_VIEW_H

#include <stdint.h>
#include "sensor_monitor.h"

#define OLED_WIDTH       128U
#define OLED_PAGES       8U
#define OLED_FRAME_BYTES (OLED_WIDTH * OLED_PAGES)
#define OLED_TEXT_COLS   21U

void OledView_FormatLines(const volatile SensorData *data,
                          char lines[OLED_PAGES][OLED_TEXT_COLS + 1U]);
void OledView_Render(uint8_t frame[OLED_FRAME_BYTES],
                     char lines[OLED_PAGES][OLED_TEXT_COLS + 1U]);

#endif
