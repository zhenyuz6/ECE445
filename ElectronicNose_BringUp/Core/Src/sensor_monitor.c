#include "sensor_monitor.h"
#include "sensor_math.h"
#include "adc.h"
#include "i2c.h"
#include "usart.h"
#include <math.h>
#include <stdbool.h>
#include <stdio.h>

#define ADC_PERIOD_MS       100U
#define SHT31_PERIOD_MS     1000U
#define ADC_TIMEOUT_MS      10U
#define I2C_TIMEOUT_MS      25U
#define SHT31_ADDRESS       (0x44U << 1U) /* STM32 HAL expects the shifted address. */
#define HEATER_PINS         (HEAT_EN1_Pin | HEAT_EN2_Pin | HEAT_EN3_Pin | HEAT_EN4_Pin)
/* STM32F072 datasheet Table 4: calibration halfword at 0x1FFFF7BA. */
#define VREFINT_CAL_ADDRESS ((const uint16_t *)0x1FFFF7BAUL)

volatile SensorData sensor_data = {
  .temperature_c = NAN,
  .humidity_pct = NAN,
  .sht31_address_7bit = 0x44U
};

static uint32_t last_adc_ms;
static uint32_t last_sht31_ms;
static bool adc_calibrated;
static bool sht31_needs_reset = true;

static void AdcFailed(uint32_t error)
{
  sensor_data.adc_valid = 0U;
  sensor_data.voltage_valid = 0U;
  sensor_data.adc_error = error;
  sensor_data.adc_hal_error = HAL_ADC_GetError(&hadc);
  sensor_data.adc_error_count++;
}

static void ReadAdc(void)
{
  uint16_t raw[5];
  uint32_t vdda_mv;

  if (!adc_calibrated)
  {
    if (HAL_ADCEx_Calibration_Start(&hadc) != HAL_OK)
    {
      AdcFailed(SENSOR_ADC_CALIBRATION_FAILED);
      return;
    }
    adc_calibrated = true;
  }

  if (HAL_ADC_Start(&hadc) != HAL_OK)
  {
    AdcFailed(SENSOR_ADC_START_FAILED);
    (void)HAL_ADC_Stop(&hadc);
    return;
  }

  /* Forward scan: channels 0, 1, 2, 3, 17 (VREFINT).
     Auto-wait prevents the next result from overwriting an unread sample. */
  for (uint32_t i = 0U; i < 5U; ++i)
  {
    if (HAL_ADC_PollForConversion(&hadc, ADC_TIMEOUT_MS) != HAL_OK)
    {
      AdcFailed(SENSOR_ADC_CONVERSION_FAILED);
      (void)HAL_ADC_Stop(&hadc);
      return;
    }
    raw[i] = (uint16_t)HAL_ADC_GetValue(&hadc);
  }

  if (__HAL_ADC_GET_FLAG(&hadc, ADC_FLAG_OVR) != RESET)
  {
    AdcFailed(SENSOR_ADC_OVERRUN);
    (void)HAL_ADC_Stop(&hadc);
    return;
  }
  if (HAL_ADC_Stop(&hadc) != HAL_OK)
  {
    AdcFailed(SENSOR_ADC_STOP_FAILED);
    return;
  }

  sensor_data.adc_valid = 0U;
  for (uint32_t i = 0U; i < 4U; ++i)
  {
    sensor_data.adc_raw[i] = raw[i];
  }
  sensor_data.vrefint_raw = raw[4];
  sensor_data.adc_hal_error = HAL_ADC_GetError(&hadc);

  if (SensorMath_VddaMv((uint16_t)sensor_data.vrefint_cal, raw[4], &vdda_mv))
  {
    sensor_data.vdda_mv = vdda_mv;
    for (uint32_t i = 0U; i < 4U; ++i)
    {
      sensor_data.adc_mv[i] = SensorMath_AdcToMv(raw[i], vdda_mv);
    }
    /* Retain the existing Live Expressions fields with unity gain. */
    sensor_data.ch3_output_mv = sensor_data.adc_mv[3];
    sensor_data.ch3_gain_permille = 1000U;
    sensor_data.voltage_valid = 1U;
    sensor_data.adc_error = SENSOR_ADC_OK;
  }
  else
  {
    /* Keep last valid voltages; raw ADC data remain useful independently. */
    sensor_data.voltage_valid = 0U;
    sensor_data.adc_error = SENSOR_ADC_REFERENCE_INVALID;
    sensor_data.adc_error_count++;
  }
  sensor_data.adc_last_ok_ms = HAL_GetTick();
  sensor_data.adc_sample_count++;
  sensor_data.adc_valid = 1U;
}

static void Sht31Failed(uint32_t error, HAL_StatusTypeDef status)
{
  sensor_data.sht31_valid = 0U;
  sensor_data.sht31_error = error;
  sensor_data.i2c_hal_error = HAL_I2C_GetError(&hi2c1);
  sensor_data.sht31_error_count++;
  sht31_needs_reset = true;

  /* Recover peripheral state after a timeout/busy condition. A missing sensor
     reports failure and is retried next second; ADC acquisition keeps running. */
  if (status == HAL_BUSY || status == HAL_TIMEOUT)
  {
    if (HAL_I2C_DeInit(&hi2c1) == HAL_OK && HAL_I2C_Init(&hi2c1) == HAL_OK)
    {
      (void)HAL_I2CEx_ConfigAnalogFilter(&hi2c1, I2C_ANALOGFILTER_ENABLE);
      (void)HAL_I2CEx_ConfigDigitalFilter(&hi2c1, 0U);
    }
  }
}

static void ReadSht31(void)
{
  const uint8_t reset_command[2] = {0x30U, 0xA2U};
  const uint8_t measure_command[2] = {0x24U, 0x00U};
  uint8_t frame[6];
  int32_t temperature_x100;
  uint32_t humidity_x100;
  HAL_StatusTypeDef status;

  if (sht31_needs_reset)
  {
    status = HAL_I2C_Master_Transmit(&hi2c1, SHT31_ADDRESS, (uint8_t *)reset_command,
                                    sizeof(reset_command), I2C_TIMEOUT_MS);
    if (status != HAL_OK)
    {
      Sht31Failed(SENSOR_SHT31_RESET_FAILED, status);
      return;
    }
    HAL_Delay(2U); /* Soft reset maximum is 1.5 ms. */
    sht31_needs_reset = false;
  }

  status = HAL_I2C_Master_Transmit(&hi2c1, SHT31_ADDRESS, (uint8_t *)measure_command,
                                  sizeof(measure_command), I2C_TIMEOUT_MS);
  if (status != HAL_OK)
  {
    Sht31Failed(SENSOR_SHT31_COMMAND_FAILED, status);
    return;
  }
  HAL_Delay(20U); /* High-repeatability single shot, no clock stretching. */
  status = HAL_I2C_Master_Receive(&hi2c1, SHT31_ADDRESS, frame, sizeof(frame), I2C_TIMEOUT_MS);
  if (status != HAL_OK)
  {
    Sht31Failed(SENSOR_SHT31_READ_FAILED, status);
    return;
  }
  if (!SensorMath_DecodeSht31(frame, &temperature_x100, &humidity_x100))
  {
    Sht31Failed(SENSOR_SHT31_CRC_FAILED, HAL_OK);
    return;
  }

  sensor_data.sht31_valid = 0U;
  sensor_data.temperature_c_x100 = temperature_x100;
  sensor_data.humidity_pct_x100 = humidity_x100;
  sensor_data.temperature_c = (float)temperature_x100 / 100.0f;
  sensor_data.humidity_pct = (float)humidity_x100 / 100.0f;
  sensor_data.sht31_error = SENSOR_SHT31_OK;
  sensor_data.i2c_hal_error = HAL_I2C_ERROR_NONE;
  sensor_data.sht31_last_ok_ms = HAL_GetTick();
  sensor_data.sht31_sample_count++;
  sensor_data.sht31_valid = 1U;
}

void SensorMonitor_Init(void)
{
  HAL_GPIO_WritePin(GPIOB, HEATER_PINS, GPIO_PIN_RESET);
  sensor_data.vrefint_cal = *VREFINT_CAL_ADDRESS;
  /* Allow the internal reference and the SHT31 power-on sequence to settle. */
  HAL_Delay(2U);
  /* Enable all four active-high heater switches, including MQ138 on PB10. */
  HAL_GPIO_WritePin(GPIOB, HEATER_PINS, GPIO_PIN_SET);
  sensor_data.heater_output_mask = GPIOB->ODR & HEATER_PINS;
  last_adc_ms = HAL_GetTick() - ADC_PERIOD_MS;
  last_sht31_ms = HAL_GetTick() - SHT31_PERIOD_MS;
}

void SensorMonitor_Task(void)
{
  uint32_t now = HAL_GetTick();
  sensor_data.uptime_ms = now;
  sensor_data.heater_output_mask = GPIOB->ODR & HEATER_PINS;
  if ((uint32_t)(now - last_adc_ms) >= ADC_PERIOD_MS)
  {
    last_adc_ms = now;
    ReadAdc();
  }
  now = HAL_GetTick();
  if ((uint32_t)(now - last_sht31_ms) >= SHT31_PERIOD_MS)
  {
    last_sht31_ms = now;
    ReadSht31();
  }
}

void SensorMonitor_ReportUart(void)
{
  char line[256];
  /* Optional CSV. Reading sensor_data over SWD never requires a UART cable. */
  const int length = snprintf(line, sizeof(line),
      "%lu,%lu,%lu,%lu,%lu,%lu,%lu,%lu,%lu,%lu,%ld,%lu,%lu,%lu,%lu,%lu,%lu\r\n",
      (unsigned long)sensor_data.uptime_ms,
      (unsigned long)sensor_data.adc_raw[0], (unsigned long)sensor_data.adc_raw[1],
      (unsigned long)sensor_data.adc_raw[2], (unsigned long)sensor_data.adc_raw[3],
      (unsigned long)sensor_data.adc_mv[0], (unsigned long)sensor_data.adc_mv[1],
      (unsigned long)sensor_data.adc_mv[2], (unsigned long)sensor_data.adc_mv[3],
      (unsigned long)sensor_data.vdda_mv, (long)sensor_data.temperature_c_x100,
      (unsigned long)sensor_data.humidity_pct_x100,
      (unsigned long)sensor_data.adc_valid, (unsigned long)sensor_data.voltage_valid,
      (unsigned long)sensor_data.sht31_valid, (unsigned long)sensor_data.adc_error,
      (unsigned long)sensor_data.sht31_error);
  if (length <= 0 || (unsigned int)length >= sizeof(line) ||
      HAL_UART_Transmit(&huart1, (uint8_t *)line, (uint16_t)length, 100U) != HAL_OK)
  {
    sensor_data.uart_error_count++;
  }
}
