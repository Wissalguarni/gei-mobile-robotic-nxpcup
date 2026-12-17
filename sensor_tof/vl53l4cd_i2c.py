#!/usr/bin/env python3
"""
vl53l4cd_i2c.py

Bibliothèque de communication I2C avec le capteur télémètre ToF VL53L4CD
depuis un hôte Linux (ex: NXP FRDM-IMX8MPLUS), sur le même style que mcx_i2c.py.

Dépendance : smbus2 (`pip install smbus2`), Linux uniquement.
"""

from __future__ import annotations

import struct
import threading
import time
from dataclasses import dataclass
from enum import IntEnum
from types import TracebackType
from typing import List, Optional, Type

try:
    from smbus2 import SMBus, i2c_msg
except ImportError as exc:
    raise ImportError(
        "Le module 'smbus2' est requis pour utiliser vl53l4cd_i2c.\n"
        "Installez-le avec : pip install smbus2"
    ) from exc


VL53L4CD_DEFAULT_ADDRESS = 0x29
VL53L4CD_MODEL_ID = 0xEBAA


class VL53L4CDRegister(IntEnum):
    """Registres clés du VL53L4CD (adresses 16 bits big-endian)."""

    SYSTEM_START = 0x0087
    SYSTEM_INTERRUPT_CLEAR = 0x0086
    GPIO_HV_MUX_ACTIVE_HIGH = 0x0030
    GPIO_TIO_HV_STATUS = 0x0031
    RESULT_RANGE_STATUS = 0x0089
    RESULT_DISTANCE_MM = 0x0096
    RESULT_AMBIENT_RATE_KCPS = 0x0090
    RESULT_SIGNAL_RATE_KCPS = 0x0094
    FIRMWARE_SYSTEM_STATUS = 0x00E5
    IDENTIFICATION_MODEL_ID = 0x010F


class VL53L4CDError(Exception):
    """Erreur de communication ou d'initialisation avec le VL53L4CD."""


@dataclass
class RangeMeasurement:
    """Résultat d'une mesure de distance du VL53L4CD."""

    distance_mm: int
    range_status: int
    signal_kcps: int
    ambient_kcps: int

    @property
    def is_valid(self) -> bool:
        """Indique si le statut de mesure est nominal (0 ou 9 selon profil ST)."""
        return self.range_status in (0, 9)

    def __str__(self) -> str:
        validity = "OK" if self.is_valid else f"STATUT={self.range_status}"
        return (
            f"DIST={self.distance_mm} mm ({validity}) | "
            f"SIGNAL={self.signal_kcps} kcps | AMB={self.ambient_kcps} kcps"
        )


class VL53L4CD:
    """
    Encapsule la communication I2C avec un capteur VL53L4CD.

    Exemple :
        with VL53L4CD(bus=2, address=0x29) as tof:
            tof.start_ranging()
            print(tof.read_measurement())
            tof.stop_ranging()
    """

    def __init__(
        self,
        bus: int = 2,
        address: int = VL53L4CD_DEFAULT_ADDRESS,
        auto_open: bool = True,
        auto_init: bool = True,
    ) -> None:
        self._bus_number = bus
        self._address = address
        self._bus: Optional[SMBus] = None
        self._lock = threading.Lock()
        self._ranging = False

        if auto_open:
            self.open()
            if auto_init:
                self.init_sensor()

    def open(self) -> None:
        """Ouvre le bus I2C (/dev/i2c-N)."""
        if self._bus is None:
            try:
                self._bus = SMBus(self._bus_number)
            except (FileNotFoundError, OSError) as exc:
                raise VL53L4CDError(
                    f"Impossible d'ouvrir /dev/i2c-{self._bus_number} : {exc}"
                ) from exc

    def close(self) -> None:
        """Ferme le bus I2C."""
        if self._bus is not None:
            self._bus.close()
            self._bus = None

    def __enter__(self) -> "VL53L4CD":
        self.open()
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc_val: Optional[BaseException],
        exc_tb: Optional[TracebackType],
    ) -> None:
        try:
            if self._ranging:
                self.stop_ranging()
        finally:
            self.close()

    def read_bytes(self, reg: int, length: int) -> List[int]:
        """Lit `length` octets à partir de l'adresse registre 16 bits `reg` via i2c_rdwr."""
        if self._bus is None:
            raise VL53L4CDError("Bus I2C non ouvert")
        reg_hi = (reg >> 8) & 0xFF
        reg_lo = reg & 0xFF
        with self._lock:
            try:
                write_addr = i2c_msg.write(self._address, [reg_hi, reg_lo])
                read_data = i2c_msg.read(self._address, length)
                self._bus.i2c_rdwr(write_addr, read_data)
                return list(read_data)
            except OSError as exc:
                raise VL53L4CDError(
                    f"Échec lecture I2C (reg=0x{reg:04X}, len={length}) : {exc}"
                ) from exc

    def write_bytes(self, reg: int, data: List[int]) -> None:
        """Écrit `data` à partir de l'adresse registre 16 bits `reg` via i2c_rdwr."""
        if self._bus is None:
            raise VL53L4CDError("Bus I2C non ouvert")
        reg_hi = (reg >> 8) & 0xFF
        reg_lo = reg & 0xFF
        with self._lock:
            try:
                write_msg = i2c_msg.write(self._address, [reg_hi, reg_lo] + list(data))
                self._bus.i2c_rdwr(write_msg)
            except OSError as exc:
                raise VL53L4CDError(
                    f"Échec écriture I2C (reg=0x{reg:04X}, len={len(data)}) : {exc}"
                ) from exc

    def read_u8(self, reg: int) -> int:
        return self.read_bytes(reg, 1)[0]

    def write_u8(self, reg: int, value: int) -> None:
        if not 0 <= value <= 0xFF:
            raise ValueError("Valeur uint8 hors plage (0..255)")
        self.write_bytes(reg, [value])

    def read_u16(self, reg: int) -> int:
        raw = self.read_bytes(reg, 2)
        return struct.unpack(">H", bytes(raw))[0]

    def write_u16(self, reg: int, value: int) -> None:
        if not 0 <= value <= 0xFFFF:
            raise ValueError("Valeur uint16 hors plage (0..65535)")
        self.write_bytes(reg, list(struct.pack(">H", value)))

    def get_model_id(self) -> int:
        """Lit l'identifiant modèle du capteur (attendu : 0xEBAA)."""
        return self.read_u16(VL53L4CDRegister.IDENTIFICATION_MODEL_ID)

    def is_present(self) -> bool:
        """Vérifie la présence du VL53L4CD et la cohérence de son ID."""
        try:
            return self.get_model_id() == VL53L4CD_MODEL_ID
        except VL53L4CDError:
            return False

    def init_sensor(self) -> None:
        """V  rifie l'identit   du capteur et acquitte l'interruption initiale."""
        model_id = self.get_model_id()
        if model_id != VL53L4CD_MODEL_ID:
            raise VL53L4CDError(
                f"ID mod  le inattendu : 0x{model_id:04X} (attendu : 0x{VL53L4CD_MODEL_ID:04X})"
            )

    def start_ranging(self) -> None:
        """Démarre la mesure de distance continue."""
        self.clear_interrupt()
        self.write_u8(VL53L4CDRegister.SYSTEM_START, 0x40)
        time.sleep(0.02)
        self._ranging = True

    def stop_ranging(self) -> None:
        """Arrête la mesure de distance."""
        self.write_u8(VL53L4CDRegister.SYSTEM_START, 0x00)
        self._ranging = False

    def clear_interrupt(self) -> None:
        """Acquitte l'interruption de mesure."""
        self.write_u8(VL53L4CDRegister.SYSTEM_INTERRUPT_CLEAR, 0x01)

    def is_data_ready(self) -> bool:
        """Indique si une nouvelle mesure est disponible."""
        status = self.read_u8(VL53L4CDRegister.GPIO_TIO_HV_STATUS)
        polarity = self.read_u8(VL53L4CDRegister.GPIO_HV_MUX_ACTIVE_HIGH) & 0x10
        ready_bit = 1 if polarity == 0 else 0
        return (status & 0x01) == ready_bit

    def wait_for_boot(self, timeout_s: float = 1.0, poll_s: float = 0.01) -> None:
        """Attend que le firmware interne du VL53L4CD soit prêt après mise sous tension."""
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            status = self.read_u8(VL53L4CDRegister.FIRMWARE_SYSTEM_STATUS)
            if status & 0x01:
                return
            time.sleep(poll_s)
        raise VL53L4CDError("Timeout en attente du démarrage interne du VL53L4CD")

    def wait_for_data_ready(self, timeout_s: float = 1.0, poll_s: float = 0.01) -> None:
        """Attend qu'une donnée soit prête avant `timeout_s` secondes."""
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if self.is_data_ready():
                return
            time.sleep(poll_s)
        raise VL53L4CDError("Timeout en attente d'une mesure VL53L4CD prête")

    def get_distance_mm(self, wait_ready: bool = True, timeout_s: float = 1.0) -> int:
        """Retourne la distance mesurée en millimètres."""
        if wait_ready:
            self.wait_for_data_ready(timeout_s=timeout_s)
        distance = self.read_u16(VL53L4CDRegister.RESULT_DISTANCE_MM)
        self.clear_interrupt()
        return distance

    def read_measurement(self, wait_ready: bool = True, timeout_s: float = 1.0) -> RangeMeasurement:
        """Lit distance, statut, signal et lumière ambiante."""
        if wait_ready:
            self.wait_for_data_ready(timeout_s=timeout_s)

        range_status = self.read_u8(VL53L4CDRegister.RESULT_RANGE_STATUS)
        ambient_kcps = self.read_u16(VL53L4CDRegister.RESULT_AMBIENT_RATE_KCPS)
        signal_kcps = self.read_u16(VL53L4CDRegister.RESULT_SIGNAL_RATE_KCPS)
        distance_mm = self.read_u16(VL53L4CDRegister.RESULT_DISTANCE_MM)
        self.clear_interrupt()

        return RangeMeasurement(
            distance_mm=distance_mm,
            range_status=range_status,
            signal_kcps=signal_kcps,
            ambient_kcps=ambient_kcps,
        )
