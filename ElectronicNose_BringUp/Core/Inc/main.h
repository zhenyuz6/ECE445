/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.h
  * @brief          : Header for main.c file.
  *                   This file contains the common defines of the application.
  ******************************************************************************
  * @attention
  *
  * Copyright (c) 2026 STMicroelectronics.
  * All rights reserved.
  *
  * This software is licensed under terms that can be found in the LICENSE file
  * in the root directory of this software component.
  * If no LICENSE file comes with this software, it is provided AS-IS.
  *
  ******************************************************************************
  */
/* USER CODE END Header */

/* Define to prevent recursive inclusion -------------------------------------*/
#ifndef __MAIN_H
#define __MAIN_H

#ifdef __cplusplus
extern "C" {
#endif

/* Includes ------------------------------------------------------------------*/
#include "stm32f0xx_hal.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */

/* USER CODE END Includes */

/* Exported types ------------------------------------------------------------*/
/* USER CODE BEGIN ET */

/* USER CODE END ET */

/* Exported constants --------------------------------------------------------*/
/* USER CODE BEGIN EC */

/* USER CODE END EC */

/* Exported macro ------------------------------------------------------------*/
/* USER CODE BEGIN EM */

/* USER CODE END EM */

/* Exported functions prototypes ---------------------------------------------*/
void Error_Handler(void);

/* USER CODE BEGIN EFP */

/* USER CODE END EFP */

/* Private defines -----------------------------------------------------------*/
#define GAS_ADC1_Pin GPIO_PIN_0
#define GAS_ADC1_GPIO_Port GPIOA
#define GAS_ADC2_Pin GPIO_PIN_1
#define GAS_ADC2_GPIO_Port GPIOA
#define GAS_ADC3_Pin GPIO_PIN_2
#define GAS_ADC3_GPIO_Port GPIOA
#define GAS_ADC4_Pin GPIO_PIN_3
#define GAS_ADC4_GPIO_Port GPIOA
#define HEAT_EN1_Pin GPIO_PIN_0
#define HEAT_EN1_GPIO_Port GPIOB
#define HEAT_EN2_Pin GPIO_PIN_1
#define HEAT_EN2_GPIO_Port GPIOB
#define HEAT_EN3_Pin GPIO_PIN_2
#define HEAT_EN3_GPIO_Port GPIOB
#define HEAT_EN4_Pin GPIO_PIN_10
#define HEAT_EN4_GPIO_Port GPIOB
#define UART_TX_Pin GPIO_PIN_9
#define UART_TX_GPIO_Port GPIOA
#define UART_RX_Pin GPIO_PIN_10
#define UART_RX_GPIO_Port GPIOA
#define I2C_SCL_Pin GPIO_PIN_6
#define I2C_SCL_GPIO_Port GPIOB
#define I2C_SDA_Pin GPIO_PIN_7
#define I2C_SDA_GPIO_Port GPIOB

/* USER CODE BEGIN Private defines */

/* USER CODE END Private defines */

#ifdef __cplusplus
}
#endif

#endif /* __MAIN_H */
