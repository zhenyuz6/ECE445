#ifndef SENSOR_MATH_H
#define SENSOR_MATH_H

#include <stdbool.h>
#include <stdint.h>

#define SENSOR_ADC_MAX_MV              3600U

uint8_t SensorMath_Crc8(const uint8_t *data, uint32_t length);
bool SensorMath_DecodeSht31(const uint8_t frame[6], int32_t *temperature_x100,
                          uint32_t *humidity_x100);
bool SensorMath_VddaMv(uint16_t factory_calibration, uint16_t vrefint_raw,
                       uint32_t *vdda_mv);
uint32_t SensorMath_AdcToMv(uint16_t raw, uint32_t vdda_mv);

#endif
