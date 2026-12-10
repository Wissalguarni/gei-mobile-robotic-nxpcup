#!/usr/bin/env python3

import time
from mcx_i2c import MCXBoard, MCXBoardError

# ---------------- CONFIGURATION ----------------

I2C_BUS = 2

MOTOR_SPEED_CM_S = 15
DIRECTION = 0

COMMAND_PERIOD_S = 0.040       # 40 ms
COMMAND_DURATION_S = 3.0       # 3 secondes
WATCHDOG_TIMEOUT_S = 0.500     # fenetre d'observation
POLL_PERIOD_S = 0.010          # lecture toutes les 10 ms

# ------------------------------------------------


def main():
    board = MCXBoard(bus=I2C_BUS)

    try:
        print("\n===================================")
        print("       TEST DU WATCHDOG I2C")
        print("===================================\n")

        # 1. Verification de la carte
        status = board.get_status()
        print(f"Carte detectee : ID = 0x{status.board_id:02X}")
        print(f"Firmware : v{status.firmware_version}")
        print(f"Registre CR initial : 0x{status.control_register:02X}")

        if status.board_id != 0x10:
            raise RuntimeError("Identifiant de carte inattendu.")

        # 2. Activation du controle moteur / PID
        print("\n[1] Activation du controle moteur...")
        board.set_motor_control(True)

        if not board.is_motor_control_enabled():
            raise RuntimeError("Impossible d'activer le bit moteur dans CR.")

        print("Controle moteur active.")

        # 3. Envoi periodique des consignes
        print("\n[2] Envoi des commandes pendant 3 secondes...")
        print(f"Consigne : {MOTOR_SPEED_CM_S} cm/s par moteur")
        print(f"Periode : {COMMAND_PERIOD_S * 1000:.0f} ms")

        start = time.monotonic()
        next_command = start
        command_count = 0

        while time.monotonic() - start < COMMAND_DURATION_S:
            board.set_speeds_and_direction(
                MOTOR_SPEED_CM_S,
                MOTOR_SPEED_CM_S,
                DIRECTION
            )

            command_count += 1
            next_command += COMMAND_PERIOD_S

            remaining = next_command - time.monotonic()
            if remaining > 0:
                time.sleep(remaining)

        print(f"{command_count} commandes envoyees.")

        # Verification que les consignes sont bien presentes
        status = board.get_status()
        print(
            f"Avant interruption : "
            f"MOT1={status.motor1}, MOT2={status.motor2}, "
            f"CR=0x{status.control_register:02X}"
        )

        if status.motor1 == 0 and status.motor2 == 0:
            raise RuntimeError(
                "Les consignes moteur sont deja a zero. "
                "Le test ne peut pas verifier la coupure."
            )

        # 4. Interruption des commandes
        print("\n[3] INTERRUPTION DES COMMUNICATIONS I2C")
        print("Aucune commande moteur ne sera envoyee.")
        print("Surveillance des registres...\n")

        last_command_time = time.monotonic()
        detection_time = None

        # 5. Surveillance de la coupure
        while time.monotonic() - last_command_time < WATCHDOG_TIMEOUT_S:
            status = board.get_status()
            elapsed_ms = (time.monotonic() - last_command_time) * 1000

            if status.motor1 == 0 and status.motor2 == 0:
                detection_time = elapsed_ms
                break

            time.sleep(POLL_PERIOD_S)

        print("-----------------------------------")

        if detection_time is not None:
            print("SUCCES : COUPURE DETECTEE")
            print(f"Temps mesure : {detection_time:.1f} ms")
            print(f"MOT1 = {status.motor1}")
            print(f"MOT2 = {status.motor2}")
        else:
            print("ECHEC : AUCUNE COUPURE DETECTEE")
            print(f"Dernieres valeurs : MOT1={status.motor1}, "
                  f"MOT2={status.motor2}")
            print("Verifier le firmware et le fonctionnement du watchdog.")

        print("-----------------------------------")

    except KeyboardInterrupt:
        print("\nTest interrompu par l'utilisateur.")

    except (MCXBoardError, RuntimeError) as error:
        print(f"\nERREUR : {error}")

    finally:
        # Arret de securite apres les observations
        print("\nEnvoi d'une consigne nulle pour securiser les moteurs...")
        try:
            board.set_speeds_and_direction(0, 0, 0)
            print("Consigne nulle envoyee.")
        except Exception as error:
            print(f"Impossible d'envoyer la consigne d'arret : {error}")

        board.close()
        print("Bus I2C ferme.")


if __name__ == "__main__":
    main()
