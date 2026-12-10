#!/usr/bin/env python3
"""
step_response.py

Acquisition sûre de la réponse indicielle en boucle ouverte (PID désactivé)
via I2C, à fréquence maximale, avec arrêt automatique des moteurs et export CSV.

Par défaut :
  - PWM = 30 % sur les deux moteurs (ligne droite, direction = 0)
  - Durée = 4,0 s
  - Lecture exclusive de ODO1 par itération (~2x plus rapide sur I2C), avec
    rafraîchissement de la vitesse MCU toutes les 100 ms
  - Plafond de sécurité à 50 % (modifiable via --allow-high-duty)
  - Compte à rebours de 3 s avant démarrage

Exemples :
    python3 step_response.py
    python3 step_response.py --duty 30 --duration 4.0 -o essai_30.csv
    python3 step_response.py --duty 25 --duration 5.0 --no-mcu-speed
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from typing import Optional

from mcx_i2c import MCXBoard, MCXBoardError, odometer_delta

TICKS_PER_REV = 571.0
WHEEL_CIRCUMFERENCE_CM = 19.5
CM_PER_TICK = WHEEL_CIRCUMFERENCE_CM / TICKS_PER_REV  # ~0.03415 cm/tick
MAX_SAFE_DUTY = 50


def mesure_echelon_moteur1(
    bus: int = 2,
    duty_cycle: int = 30,
    duration_s: float = 4.0,
    dt_speed_s: float = 0.02,
    csv_path: str = "step_response_mot1.csv",
    *,
    both_motors: bool = True,
    encoder: int = 1,
    direction: int = 0,
    mcu_speed_period_s: float = 0.1,
    countdown_s: int = 3,
    allow_high_duty: bool = False,
) -> list[tuple[float, int, float, float]]:
    """
    Applique un échelon PWM sûr en boucle ouverte (PID explicitement désactivé)
    et échantillonne l'odomètre le plus vite possible pendant `duration_s` secondes.

    Retourne une liste de tuples :
        (temps_s, odo_ticks, vitesse_inst_cm_s, vitesse_reg_mcu_cm_s)
    """
    if not 0 < duty_cycle <= 100:
        raise ValueError("duty_cycle doit être compris entre 1 et 100 %")
    if duty_cycle > MAX_SAFE_DUTY and not allow_high_duty:
        raise ValueError(
            f"Sécurité : duty_cycle={duty_cycle}% dépasse le plafond sûr de {MAX_SAFE_DUTY}%. "
            "Utilisez --allow-high-duty (ou allow_high_duty=True) uniquement sur cales ou piste dégagée."
        )
    if duration_s <= 0:
        raise ValueError("duration_s doit être strictement positif")
    if dt_speed_s <= 0:
        raise ValueError("dt_speed_s doit être strictement positif")
    if encoder not in (1, 2):
        raise ValueError("encoder doit valoir 1 ou 2")
    if not -100 <= direction <= 100:
        raise ValueError("direction doit être comprise entre -100 et 100")
    if mcu_speed_period_s < 0:
        raise ValueError("mcu_speed_period_s doit être >= 0")
    if countdown_s < 0:
        raise ValueError("countdown_s doit être >= 0")

    if both_motors:
        mot1_duty, mot2_duty = duty_cycle, duty_cycle
    elif encoder == 1:
        mot1_duty, mot2_duty = duty_cycle, 0
    else:
        mot1_duty, mot2_duty = 0, duty_cycle

    samples_raw: list[tuple[float, int, int]] = []

    with MCXBoard(bus=bus) as board:
        # 1. Sécurité : désactiver le PID pour garantir une commande en % PWM (boucle ouverte)
        #    et éviter tout emballement si un encodeur est défaillant.
        board.set_motor_control(False)
        board.set_motors_and_direction(0, 0, direction)
        time.sleep(0.3)

        # 2. Compte à rebours avant mise sous puissance
        for remaining in range(countdown_s, 0, -1):
            print(f"Départ à {duty_cycle}% dans {remaining} s... (Ctrl+C pour annuler)", flush=True)
            time.sleep(1.0)

        odo_prev = board.get_odometer(encoder)
        odo_cumul = 0
        speed_mcu_mm_s = 0
        next_mcu_speed_t = 0.0
        t0 = time.perf_counter()

        try:
            # 3. Envoi de l'échelon à t = 0
            board.set_motors_and_direction(mot1_duty, mot2_duty, direction)

            # 4. Boucle d'acquisition à fréquence maximale sur le bus I2C
            while True:
                t = time.perf_counter() - t0
                if t > duration_s:
                    break

                odo_raw = board.get_odometer(encoder)
                odo_cumul += odometer_delta(odo_raw, odo_prev)
                odo_prev = odo_raw

                # Lecture périodique de SPEEDx (mis à jour toutes les 100 ms côté MCU)
                # pour ne pas diviser par ~3 la fréquence d'acquisition de ODOx.
                if mcu_speed_period_s > 0.0 and t >= next_mcu_speed_t:
                    try:
                        _, _, speed1_mm_s, speed2_mm_s = board.get_speeds()
                        speed_mcu_mm_s = speed1_mm_s if encoder == 1 else speed2_mm_s
                    except Exception:
                        pass
                    while next_mcu_speed_t <= t:
                        next_mcu_speed_t += mcu_speed_period_s

                samples_raw.append((t, odo_cumul, speed_mcu_mm_s))

        finally:
            # 5. Toujours couper les moteurs à la fin (même en cas de Ctrl+C ou d'erreur)
            board.set_motors_and_direction(0, 0, direction)

    # 6. Calcul de la vitesse instantanée glissante sur `dt_speed_s` (ex: 20 ms)
    #    à partir de ODOx (rafraîchi toutes les 1 ms sur le MCXA153)
    results: list[tuple[float, int, float, float]] = []
    j = 0
    for i, (t_i, odo_i, raw_speed_mcu_mm_s) in enumerate(samples_raw):
        while j < i and (t_i - samples_raw[j][0]) > dt_speed_s:
            j += 1
        dt = t_i - samples_raw[j][0]
        d_odo = odo_i - samples_raw[j][1]
        v_inst_cm_s = (d_odo * CM_PER_TICK / dt) if dt > 1e-4 else 0.0
        v_mcu_cm_s = raw_speed_mcu_mm_s / 10.0
        results.append((t_i, odo_i, v_inst_cm_s, v_mcu_cm_s))

    # 7. Sauvegarde dans un fichier CSV
    with open(csv_path, mode="w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time_s", f"odo{encoder}_ticks", "speed_inst_cm_s", "speed_reg_mcu_cm_s"])
        for row in results:
            writer.writerow([f"{row[0]:.5f}", row[1], f"{row[2]:.2f}", f"{row[3]:.2f}"])

    if len(results) > 1 and results[-1][0] > 0:
        actual_dur = results[-1][0]
        freq_hz = len(results) / actual_dur
        print(f"{len(results)} points acquis en {actual_dur:.2f} s ({freq_hz:.0f} Hz) -> {csv_path}")
        steady_samples = [r[2] for r in results if r[0] >= 0.7 * duration_s]
        if steady_samples:
            v_inf = sum(steady_samples) / len(steady_samples)
            k_static = v_inf / duty_cycle
            print(
                f"Vitesse régime établi (t >= {0.7 * duration_s:.2f} s) : "
                f"{v_inf:.2f} cm/s | Gain statique K = {k_static:.3f} (cm/s)/%"
            )

    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="step_response.py",
        description="Acquisition sûre de réponse indicielle (boucle ouverte, PID désactivé).",
    )
    parser.add_argument("--bus", type=int, default=2, help="Numéro du bus I2C Linux (défaut : 2)")
    parser.add_argument("--duty", type=int, default=30, help="Échelon PWM en %% (défaut : 30)")
    parser.add_argument("--duration", type=float, default=4.0, help="Durée d'acquisition en s (défaut : 4.0)")
    parser.add_argument("--dt-speed", type=float, default=0.02, help="Fenêtre de lissage vitesse en s (défaut : 0.02)")
    parser.add_argument("-o", "--output", default="step_response_mot1.csv", help="Fichier CSV de sortie")
    parser.add_argument(
        "--single-motor",
        action="store_true",
        help="N'alimenter que le moteur de l'encodeur choisi (au lieu des deux moteurs)",
    )
    parser.add_argument("--encoder", type=int, choices=[1, 2], default=1, help="Odomètre mesuré (défaut : 1)")
    parser.add_argument("--direction", type=int, default=0, help="Direction servo -100..100 (défaut : 0)")
    parser.add_argument("--countdown", type=int, default=3, help="Compte à rebours avant départ en s (défaut : 3)")
    parser.add_argument(
        "--no-mcu-speed",
        action="store_true",
        help="Ne lit pas SPEED1/2 pendant la boucle pour maximiser la fréquence I2C",
    )
    parser.add_argument(
        "--allow-high-duty",
        action="store_true",
        help=f"Autorise un duty cycle > {MAX_SAFE_DUTY}%% (à utiliser avec prudence)",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        data = mesure_echelon_moteur1(
            bus=args.bus,
            duty_cycle=args.duty,
            duration_s=args.duration,
            dt_speed_s=args.dt_speed,
            csv_path=args.output,
            both_motors=not args.single_motor,
            encoder=args.encoder,
            direction=args.direction,
            mcu_speed_period_s=0.0 if args.no_mcu_speed else 0.1,
            countdown_s=args.countdown,
            allow_high_duty=args.allow_high_duty,
        )
    except KeyboardInterrupt:
        print("\nArrêt d'urgence demandé par l'utilisateur (moteurs coupés).", file=sys.stderr)
        return 130
    except (ValueError, MCXBoardError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1

    if data:
        odo_col = f"ODO{args.encoder}"
        print(f"\n  t (s)  | {odo_col:>12s} | V_inst (cm/s) | V_reg_MCU (cm/s)")
        print("-" * 58)
        step = max(1, len(data) // 30)
        for t, odo, v_inst, v_mcu in data[::step]:
            print(f" {t:6.3f}  | {odo:12d} | {v_inst:13.2f} | {v_mcu:16.2f}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
