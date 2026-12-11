#include "sensor_math.h"

uint8_t SensorMath_Crc8(const uint8_t *data, uint32_t length)
{
  uint8_t crc = 0xFFU;
  for (uint32_t i = 0U; i < length; ++i)
  {
    crc ^= data[i];
    for (uint32_t bit = 0U; bit < 8U; ++bit)
    {
      crc = (uint8_t)((crc & 0x80U) != 0U ?
                     ((uint32_t)crc << 1U) ^ 0x31U :
                     ((uint32_t)crc << 1U));
    }
  }
  return crc;
}

bool SensorMath_DecodeSht31(const uint8_t frame[6], int32_t *temperature_x100,
                          uint32_t *humidity_x100)
{
  if (SensorMath_Crc8(frame, 2U) != frame[2] ||
      SensorMath_Crc8(&frame[3], 2U) != frame[5])
  {
    return false;
  }

  const uint32_t temperature_raw = ((uint32_t)frame[0] << 8U) | frame[1];
  const uint32_t humidity_raw = ((uint32_t)frame[3] << 8U) | frame[4];
  /* Sensirion SHT3x-DIS: T=-45+175*raw/65535; RH=100*raw/65535. */
  *temperature_x100 = -4500 + (int32_t)((17500U * temperature_raw + 32767U) / 65535U);
  *humidity_x100 = (10000U * humidity_raw + 32767U) / 65535U;
  return true;
}

bool SensorMath_VddaMv(uint16_t factory_calibration, uint16_t vrefint_raw,
                       uint32_t *vdda_mv)
{
  if (factory_calibration == 0U || factory_calibration > 4095U ||
      vrefint_raw == 0U || vrefint_raw > 4095U)
  {
    return false;
  }

  /* STM32F072 factory VREFINT calibration was measured with VDDA=3300 mV. */
  const uint32_t voltage = (3300U * factory_calibration + vrefint_raw / 2U) / vrefint_raw;
  if (voltage < 2400U || voltage > SENSOR_ADC_MAX_MV)
  {
    return false;
  }
  *vdda_mv = voltage;
  return true;
}

uint32_t SensorMath_AdcToMv(uint16_t raw, uint32_t vdda_mv)
{
  return ((uint32_t)raw * vdda_mv + 2047U) / 4095U;
}

