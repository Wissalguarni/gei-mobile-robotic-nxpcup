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


#define _DEFAULT_SOURCE
#include "platform.h"
#include <fcntl.h>
#include <linux/i2c-dev.h>
#include <linux/i2c.h>
#include <stddef.h>
#include <sys/ioctl.h>
#include <unistd.h>

#define VL53L4CD_I2C_ADDR_7BIT 0x29

static uint8_t g_i2c_addr = VL53L4CD_I2C_ADDR_7BIT;

int VL53L4CD_Linux_Open(const char *i2c_dev_path, uint8_t addr_7bit) {
    int fd = open(i2c_dev_path, O_RDWR);
    if (fd < 0) {
        return -1;
    }
    g_i2c_addr = addr_7bit;
    return fd;
}

void VL53L4CD_Linux_Close(int dev) {
    if (dev >= 0) {
        close(dev);
    }
}

static uint8_t i2c_read_bytes(Dev_t dev, uint16_t reg, uint8_t *buf, uint16_t len) {
    uint8_t reg_buf[2];
    struct i2c_msg msgs[2];
    struct i2c_rdwr_ioctl_data ioctl_data;

    if (dev < 0 || buf == NULL) {
        return 1;
    }

    reg_buf[0] = (uint8_t)((reg >> 8) & 0xFF);
    reg_buf[1] = (uint8_t)(reg & 0xFF);

    msgs[0].addr  = g_i2c_addr;
    msgs[0].flags = 0;
    msgs[0].len   = 2;
    msgs[0].buf   = reg_buf;

    msgs[1].addr  = g_i2c_addr;
    msgs[1].flags = I2C_M_RD;
    msgs[1].len   = len;
    msgs[1].buf   = buf;

    ioctl_data.msgs  = msgs;
    ioctl_data.nmsgs = 2;

    return (ioctl(dev, I2C_RDWR, &ioctl_data) < 0) ? 1 : 0;
}

static uint8_t i2c_write_bytes(Dev_t dev, uint16_t reg, const uint8_t *data, uint16_t len) {
    uint8_t tx_buf[16];
    struct i2c_msg msg;
    struct i2c_rdwr_ioctl_data ioctl_data;
    uint16_t i;

    if (dev < 0 || (len + 2) > sizeof(tx_buf)) {
        return 1;
    }

    tx_buf[0] = (uint8_t)((reg >> 8) & 0xFF);
    tx_buf[1] = (uint8_t)(reg & 0xFF);
    for (i = 0; i < len; i++) {
        tx_buf[2 + i] = data[i];
    }

    msg.addr  = g_i2c_addr;
    msg.flags = 0;
    msg.len   = (uint16_t)(2 + len);
    msg.buf   = tx_buf;

    ioctl_data.msgs  = &msg;
    ioctl_data.nmsgs = 1;

    return (ioctl(dev, I2C_RDWR, &ioctl_data) < 0) ? 1 : 0;
}

uint8_t VL53L4CD_RdByte(Dev_t dev, uint16_t register_addr, uint8_t *value) {
    return i2c_read_bytes(dev, register_addr, value, 1);
}

uint8_t VL53L4CD_RdWord(Dev_t dev, uint16_t register_addr, uint16_t *value) {
    uint8_t buf[2];
    if (i2c_read_bytes(dev, register_addr, buf, 2) != 0) {
        return 1;
    }
    *value = (uint16_t)(((uint16_t)buf[0] << 8) | buf[1]);
    return 0;
}

uint8_t VL53L4CD_RdDWord(Dev_t dev, uint16_t register_addr, uint32_t *value) {
    uint8_t buf[4];
    if (i2c_read_bytes(dev, register_addr, buf, 4) != 0) {
        return 1;
    }
    *value = ((uint32_t)buf[0] << 24) |
             ((uint32_t)buf[1] << 16) |
             ((uint32_t)buf[2] << 8)  |
              (uint32_t)buf[3];
    return 0;
}

uint8_t VL53L4CD_WrByte(Dev_t dev, uint16_t register_addr, uint8_t value) {
    return i2c_write_bytes(dev, register_addr, &value, 1);
}

uint8_t VL53L4CD_WrWord(Dev_t dev, uint16_t register_addr, uint16_t value) {
    uint8_t buf[2] = {
        (uint8_t)((value >> 8) & 0xFF),
        (uint8_t)(value & 0xFF)
    };
    return i2c_write_bytes(dev, register_addr, buf, 2);
}

uint8_t VL53L4CD_WrDWord(Dev_t dev, uint16_t register_addr, uint32_t value) {
    uint8_t buf[4] = {
        (uint8_t)((value >> 24) & 0xFF),
        (uint8_t)((value >> 16) & 0xFF),
        (uint8_t)((value >> 8)  & 0xFF),
        (uint8_t)(value & 0xFF)
    };
    return i2c_write_bytes(dev, register_addr, buf, 4);
}

uint8_t VL53L4CD_WaitMs(Dev_t dev, uint32_t time_ms) {
    (void)dev;
    usleep(time_ms * 1000U);
    return 0;
}
