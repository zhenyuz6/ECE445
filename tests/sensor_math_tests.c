#include "sensor_math.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
  const uint8_t datasheet_word[2] = {0xBEU, 0xEFU};
  const uint8_t cold_dry[6] = {0U, 0U, 0x81U, 0U, 0U, 0x81U};
  const uint8_t hot_wet[6] = {0xFFU, 0xFFU, 0xACU, 0xFFU, 0xFFU, 0xACU};
  /* Independently known CRCs for raw T=0x6666 (25 C), RH=0x8000 (50%). */
  const uint8_t nominal[6] = {0x66U, 0x66U, 0x93U, 0x80U, 0x00U, 0xA2U};
  uint8_t damaged[6];
  int32_t temperature = 12345;
  uint32_t humidity = 6789U;
  uint32_t vdda = 9876U;

  assert(SensorMath_Crc8(datasheet_word, 2U) == 0x92U);
  assert(SensorMath_DecodeSht31(cold_dry, &temperature, &humidity));
  assert(temperature == -4500 && humidity == 0U);
  assert(SensorMath_DecodeSht31(hot_wet, &temperature, &humidity));
  assert(temperature == 13000 && humidity == 10000U);
  assert(SensorMath_DecodeSht31(nominal, &temperature, &humidity));
  assert(temperature == 2500 && humidity == 5000U);

  /* Every single-bit corruption, including CRC bytes, must be rejected
     without publishing even a partially updated temperature/RH pair. */
  for (unsigned int byte = 0U; byte < 6U; ++byte)
  {
    for (unsigned int bit = 0U; bit < 8U; ++bit)
    {
      memcpy(damaged, nominal, sizeof(damaged));
      damaged[byte] ^= (uint8_t)(1U << bit);
      temperature = 12345;
      humidity = 6789U;
      assert(!SensorMath_DecodeSht31(damaged, &temperature, &humidity));
      assert(temperature == 12345 && humidity == 6789U);
    }
  }

  assert(SensorMath_VddaMv(1500U, 1500U, &vdda) && vdda == 3300U);
  assert(SensorMath_VddaMv(1500U, 1650U, &vdda) && vdda == 3000U);
  assert(SensorMath_VddaMv(1500U, 1375U, &vdda) && vdda == 3600U);
  assert(SensorMath_VddaMv(1200U, 1650U, &vdda) && vdda == 2400U);
  vdda = 9876U;
  assert(!SensorMath_VddaMv(0U, 1500U, &vdda));
  assert(!SensorMath_VddaMv(0xFFFFU, 1500U, &vdda));
  assert(!SensorMath_VddaMv(1500U, 0U, &vdda));
  assert(!SensorMath_VddaMv(1500U, 4096U, &vdda));
  assert(!SensorMath_VddaMv(1500U, 100U, &vdda));
  assert(!SensorMath_VddaMv(1500U, 3000U, &vdda));
  assert(vdda == 9876U);
  assert(SensorMath_AdcToMv(0U, 3320U) == 0U);
  assert(SensorMath_AdcToMv(4095U, 3320U) == 3320U);
  assert(SensorMath_AdcToMv(2048U, 3300U) == 1650U);
  for (uint16_t raw = 1U; raw <= 4095U; ++raw)
  {
    assert(SensorMath_AdcToMv(raw, 3320U) >= SensorMath_AdcToMv((uint16_t)(raw - 1U), 3320U));
  }
  puts("PASS: SHT31 CRC and conversion, VREFINT validation, and ADC conversion.");
  return 0;
}
