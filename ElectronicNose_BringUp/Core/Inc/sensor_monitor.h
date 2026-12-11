#ifndef SENSOR_MONITOR_H
#define SENSOR_MONITOR_H

#include <stdint.h>

enum
{
  SENSOR_ADC_OK = 0,
  SENSOR_ADC_CALIBRATION_FAILED = 1,
  SENSOR_ADC_START_FAILED = 2,
  SENSOR_ADC_CONVERSION_FAILED = 3,
  SENSOR_ADC_STOP_FAILED = 4,
  SENSOR_ADC_REFERENCE_INVALID = 5,
  SENSOR_ADC_OVERRUN = 6
};

enum
{
  SENSOR_SHT31_OK = 0,
  SENSOR_SHT31_RESET_FAILED = 1,
  SENSOR_SHT31_COMMAND_FAILED = 2,
  SENSOR_SHT31_READ_FAILED = 3,
  SENSOR_SHT31_CRC_FAILED = 4
};

typedef struct
{
  uint32_t uptime_ms;
  uint32_t adc_raw[4];           /* PA0..PA3: MQ-3B, MQ135, MQ136, MQ138. */
  uint32_t adc_mv[4];            /* Voltage at MCU ADC pins / TP4..TP7. */
  uint32_t adc_valid;            /* Complete four-channel conversion succeeded. */
  uint32_t voltage_valid;        /* VREFINT-based voltage conversion succeeded. */
  uint32_t adc_sample_count;
  uint32_t adc_last_ok_ms;
  uint32_t vdda_mv;
  uint32_t vrefint_raw;
  uint32_t vrefint_cal;
  uint32_t adc_error;
  uint32_t adc_hal_error;
  uint32_t adc_error_count;
  float temperature_c;
  float humidity_pct;
  int32_t temperature_c_x100;
  uint32_t humidity_pct_x100;
  uint32_t sht31_valid;          /* Both words passed CRC in the latest read. */
  uint32_t sht31_address_7bit;
  uint32_t sht31_sample_count;
  uint32_t sht31_last_ok_ms;
  uint32_t sht31_error;
  uint32_t i2c_hal_error;
  uint32_t sht31_error_count;
  uint32_t uart_error_count;
  uint32_t heater_output_mask;   /* GPIO output latch: 0x0407 = all four heaters on. */
  uint32_t fatal_error;
  uint32_t ch3_output_mv;        /* Compatibility field, mirrors adc_mv[3]. */
  uint32_t ch3_gain_permille;    /* Compatibility field, 1000 = 1.000x on a valid scan. */
} SensorData;

/* Expand this global object in CubeIDE Live Expressions or Expressions. */
extern volatile SensorData sensor_data;

void SensorMonitor_Init(void);
void SensorMonitor_Task(void);
void SensorMonitor_ReportUart(void);

#endif
