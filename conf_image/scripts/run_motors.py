
#!/usr/bin/env python3

import time
from mcx_i2c import MCXBoard

# Configuration
I2C_BUS = 2
MOTOR_SPEED_CM_S = 15
DIRECTION = 0

COMMAND_PERIOD_S = 0.040  # 40 ms

def main():
    board = MCXBoard(bus=I2C_BUS)

    try:
        print("===================================")
        print("       MAINTIEN DES MOTEURS")
        print("===================================")

        # VÃ©rification de la carte
        status = board.get_status()
        print(f"Carte dÃ©tectÃ©e : 0x{status.board_id:02X}")

        # Activation du contrÃ´le moteur (PID)
        board.set_motor_control(True)

        if not board.is_motor_control_enabled():
            raise RuntimeError("Activation du contrÃ´le moteur impossible")

        print("PID activÃ©")
        print(f"Consigne : {MOTOR_SPEED_CM_S} cm/s")
        print("Envoi des commandes toutes les 40 ms")
        print("Appuyer sur CTRL+C pour arrÃªter\n")

        next_command = time.monotonic()

        while True:
            # Envoi d'une commande aux deux moteurs
            board.set_speeds_and_direction(
                MOTOR_SPEED_CM_S,
                MOTOR_SPEED_CM_S,
                DIRECTION
            )

            next_command += COMMAND_PERIOD_S

            remaining = next_command - time.monotonic()
            if remaining > 0:
                time.sleep(remaining)
            else:
                # Ã‰vite de cumuler un retard si une transaction est lente
                next_command = time.monotonic()

    except KeyboardInterrupt:
        print("\nArrÃªt demandÃ© par l'utilisateur")

    finally:
        # ArrÃªt explicite des moteurs
        try:
            board.set_speeds_and_direction(0, 0, 0)
            print("Consignes moteur remises Ã  zÃ©ro")
        except Exception as error:
            print(f"Erreur lors de l'arrÃªt : {error}")

        board.close()


if __name__ == "__main__":
    main()








