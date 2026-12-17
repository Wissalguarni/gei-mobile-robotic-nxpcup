/**
  *
  * Copyright (c) 2023 STMicroelectronics.
  * All rights reserved.
  *
  * This software is licensed under terms that can be found in the LICENSE file
  * in the root directory of this software component.
  * If no LICENSE file comes with this software, it is provided AS-IS.
  *
  ******************************************************************************
  */


#ifndef __PLATFORM_H__
#define __PLATFORM_H__

#include <stdint.h>

/* `dev` stocke le descripteur de fichier Linux (fd) ouvert sur /dev/i2c-2 */
typedef int Dev_t;

uint8_t VL53L4CD_RdByte(Dev_t dev, uint16_t register_addr, uint8_t *value);
uint8_t VL53L4CD_RdWord(Dev_t dev, uint16_t register_addr, uint16_t *value);
uint8_t VL53L4CD_RdDWord(Dev_t dev, uint16_t register_addr, uint32_t *value);

uint8_t VL53L4CD_WrByte(Dev_t dev, uint16_t register_addr, uint8_t value);
uint8_t VL53L4CD_WrWord(Dev_t dev, uint16_t register_addr, uint16_t value);
uint8_t VL53L4CD_WrDWord(Dev_t dev, uint16_t register_addr, uint32_t value);

uint8_t VL53L4CD_WaitMs(Dev_t dev, uint32_t time_ms);

/* Fonctions utilitaires pour ouvrir/fermer /dev/i2c-N depuis Python */
int VL53L4CD_Linux_Open(const char *i2c_dev_path, uint8_t addr_7bit);
void VL53L4CD_Linux_Close(int dev);

#endif
