#!/usr/bin/env python3
"""
vl53l4cd_cli.py

Application CLI pour lire le capteur télémètre VL53L4CD via I2C,
sur le même modèle que mcx_cli.py.

Exemples d'utilisation :
    ./vl53l4cd_cli.py --bus 2 --address 0x29 info
    ./vl53l4cd_cli.py --bus 2 --address 0x29 distance
    ./vl53l4cd_cli.py --bus 2 --address 0x29 status --watch --interval 0.2
"""

from __future__ import annotations

import argparse
import sys
import time
from typing import Optional

from vl53l4cd_i2c import (
    VL53L4CD,
    VL53L4CD_DEFAULT_ADDRESS,
    VL53L4CD_MODEL_ID,
    VL53L4CDError,
)


def _auto_int(value: str) -> int:
    """Permet de saisir un entier en décimal (41) ou en hexadécimal (0x29)."""
    return int(value, 0)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vl53l4cd_cli.py",
        description="Client CLI pour le télémètre I2C VL53L4CD.",
    )
    parser.add_argument(
        "--bus", type=int, default=2,
        help="Numéro du bus I2C Linux (/dev/i2c-N). Défaut : 2.",
    )
    parser.add_argument(
        "--address", type=_auto_int, default=VL53L4CD_DEFAULT_ADDRESS,
        help=f"Adresse I2C 7 bits du capteur. Défaut : 0x{VL53L4CD_DEFAULT_ADDRESS:02X}.",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("info", help="Vérifie l'ID modèle du VL53L4CD")

    p_dist = sub.add_parser("distance", help="Lit la distance en millimètres")
    p_dist.add_argument("--no-wait", action="store_true", help="Lit sans attendre le flag data-ready")

    p_status = sub.add_parser("status", help="Affiche distance, statut et signaux")
    p_status.add_argument("--watch", action="store_true", help="Rafraîchit en continu (Ctrl+C pour arrêter)")
    p_status.add_argument("--interval", type=float, default=0.5, help="Intervalle en secondes (défaut : 0.5)")

    return parser


def cmd_info(sensor: VL53L4CD) -> None:
    model_id = sensor.get_model_id()
    state = "OK" if model_id == VL53L4CD_MODEL_ID else "INATTENDU"
    print(f"Modèle ID : 0x{model_id:04X} ({state})")


def cmd_distance(sensor: VL53L4CD, no_wait: bool) -> None:
    sensor.start_ranging()
    dist = sensor.get_distance_mm(wait_ready=not no_wait)
    print(f"DISTANCE = {dist} mm")


def cmd_status(sensor: VL53L4CD, args: argparse.Namespace) -> None:
    sensor.start_ranging()

    def _print_once() -> None:
        print(sensor.read_measurement(wait_ready=True))

    if not args.watch:
        _print_once()
        return

    try:
        while True:
            _print_once()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print()


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        with VL53L4CD(bus=args.bus, address=args.address, auto_init=True) as sensor:
            if args.command == "info":
                cmd_info(sensor)
            elif args.command == "distance":
                cmd_distance(sensor, args.no_wait)
            elif args.command == "status":
                cmd_status(sensor, args)
    except VL53L4CDError as exc:
        print(f"Erreur I2C VL53L4CD : {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
