from pathlib import Path
import cv2
import numpy as np
import sys

BASE_DIR = Path(__file__).resolve().parent
CALIB_FILE = BASE_DIR / "calib_imx219_d160.npz"

map1 = None
map2 = None


def init_undistort():
    global map1
    global map2

    # 1. Charger la calibration
    data = np.load(CALIB_FILE)
    K = data["K"]
    D = data["D"]
    dim = tuple(data["img_shape"])  # (largeur, hauteur)

    # 2. Calculer les tables de redressement (à faire 1 seule fois au démarrage)
    # balance=0.0 : zoome pour supprimer les bords noirs
    # balance=1.0 : garde 100 % du champ de vision (avec bords noirs courbés)
    BALANCE = 0.0

    # new_K = cv2.fisheye.estimateNewCameraMatrixForUndistortRectify(
    #     K, D, dim, np.eye(3), balance=BALANCE
    # )
    map1, map2 = cv2.fisheye.initUndistortRectifyMap(
        K, D, np.eye(3), K, dim, cv2.CV_16SC2
    )

def undistort(frame):
    if map1 is None or map2 is None:
        raise RuntimeError(f"Initialisation nécessaire avant l'appel de undistort")

    undistorted = cv2.remap(
        frame,
        map1,
        map2,
        interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
    )

    return undistorted

def compare_frames(frame_before, frame_after):
    comparaison = np.hstack((frame_before, frame_after))
    cv2.imshow("Gauche: avant | Droite: apres", comparaison)
    cv2.waitKey(0)
    cv2.destroyAllWindows()