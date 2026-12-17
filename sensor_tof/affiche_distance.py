import ctypes
import time

lib = ctypes.CDLL("/scripts/sensor_tof/libvl53l4cd.so")


class VL53L4CDResultsData(ctypes.Structure):
    _fields_ = [
        ("range_status", ctypes.c_uint8),
        ("distance_mm", ctypes.c_uint16),
        ("ambient_rate_kcps", ctypes.c_uint16),
        ("ambient_per_spad_kcps", ctypes.c_uint16),
        ("signal_rate_kcps", ctypes.c_uint16),
        ("signal_per_spad_kcps", ctypes.c_uint16),
        ("number_of_spad", ctypes.c_uint16),
        ("sigma_mm", ctypes.c_uint16),
    ]


lib.VL53L4CD_Linux_Open.argtypes = [ctypes.c_char_p, ctypes.c_uint8]
lib.VL53L4CD_Linux_Open.restype = ctypes.c_int

dev = lib.VL53L4CD_Linux_Open(b"/dev/i2c-2", 0x29)
if dev < 0:
    raise RuntimeError("Impossible d'ouvrir /dev/i2c-2")

try:
    sensor_id = ctypes.c_uint16(0)
    lib.VL53L4CD_GetSensorId(dev, ctypes.byref(sensor_id))
    print(f"Sensor ID : 0x{sensor_id.value:04X}")

    status = lib.VL53L4CD_SensorInit(dev)
    print(f"SensorInit status : {status}")

    lib.VL53L4CD_SetRangeTiming(dev, 50, 0)
    lib.VL53L4CD_StartRanging(dev)

    is_ready = ctypes.c_uint8(0)
    results = VL53L4CDResultsData()

    for _ in range(1):
        is_ready.value = 0
        while is_ready.value == 0:
            lib.VL53L4CD_CheckForDataReady(dev, ctypes.byref(is_ready))
            time.sleep(0.005)

        lib.VL53L4CD_ClearInterrupt(dev)
        lib.VL53L4CD_GetResult(dev, ctypes.byref(results))
        print(
            f"DIST={results.distance_mm} mm | "
            f"STATUT={results.range_status} | "
            f"SIGNAL={results.signal_rate_kcps} kcps | "
            f"AMB={results.ambient_rate_kcps} kcps"
        )
        time.sleep(0.1)

    lib.VL53L4CD_StopRanging(dev)
finally:
    lib.VL53L4CD_Linux_Close(dev)
