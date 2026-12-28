from pathlib import Path
import cv2
import numpy as np

BASE_DIR = Path(__file__).resolve().parent
CALIB_FILE = BASE_DIR / "calib_imx219_d160.npz"
IMAGES_DIR = BASE_DIR / "photos_calib"

# 1. Charger la calibration
data = np.load(CALIB_FILE)
K = data["K"]
D = data["D"]
dim = tuple(data["img_shape"])  # (largeur, hauteur)

# 2. Prendre la première image du dossier photos_calib pour tester
images = sorted(list(IMAGES_DIR.glob("*.jpg")) + list(IMAGES_DIR.glob("*.png")))
if not images:
    raise RuntimeError(f"Aucune image trouvée dans {IMAGES_DIR}")

img_id=2
frame = cv2.imread(str(images[img_id]))
print(f"Image testée : {images[img_id].name} ({frame.shape[1]}x{frame.shape[0]})")

# 3. Calculer les tables de redressement (à faire 1 seule fois au démarrage)
# balance=0.0 : zoome pour supprimer les bords noirs
# balance=1.0 : garde 100 % du champ de vision (avec bords noirs courbés)
BALANCE = 0.0

# new_K = cv2.fisheye.estimateNewCameraMatrixForUndistortRectify(
#     K, D, dim, np.eye(3), balance=BALANCE
# )
map1, map2 = cv2.fisheye.initUndistortRectifyMap(
    K, D, np.eye(3), K, dim, cv2.CV_16SC2
)

# 4. Appliquer la correction
undistorted = cv2.remap(
    frame,
    map1,
    map2,
    interpolation=cv2.INTER_LINEAR,
    borderMode=cv2.BORDER_CONSTANT,
)

# 5. Afficher côte à côte
comparaison = np.hstack((frame, undistorted))
cv2.imshow("Gauche: Avant (fisheye) | Droite: Apres (redressee)", comparaison)
cv2.waitKey(0)
cv2.destroyAllWindows()