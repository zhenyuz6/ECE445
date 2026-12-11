#ifndef OLED_DISPLAY_H
#define OLED_DISPLAY_H

#include <stdint.h>

enum
{
  OLED_OK = 0,
  OLED_NOT_FOUND = 1,
  OLED_INIT_FAILED = 2,
  OLED_COMMAND_FAILED = 3,
  OLED_DATA_FAILED = 4
};

typedef struct
{
  uint32_t present;           /* Address ACK received, not a pixel-level test. */
  uint32_t initialized;       /* First complete frame and display-on command sent. */
  uint32_t address_7bit;      /* Automatically probes 0x3C then 0x3D. */
  uint32_t frame_count;
  uint32_t last_ok_ms;
  uint32_t error;
  uint32_t i2c_hal_error;
  uint32_t error_count;
} OledStatus;

extern volatile OledStatus oled_status;
void OledDisplay_Init(void);
void OledDisplay_Task(void);

#endif
