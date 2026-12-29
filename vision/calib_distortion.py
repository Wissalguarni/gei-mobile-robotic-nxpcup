from pathlib import Path
import cv2
import numpy as np

# Dossier où se trouve ce script (vision/)
BASE_DIR = Path(__file__).resolve().parent
IMAGES_DIR = BASE_DIR / "photos_calib_distort"
OUT_FILE = BASE_DIR / "calib_imx219_d160.npz"

# Nombre de coins INTERIEURS du damier (largeur, hauteur)
CHECKERBOARD = (9, 9)

# Coordonnées 3D théoriques du damier (sur un plan Z=0)
objp = np.zeros((1, CHECKERBOARD[0] * CHECKERBOARD[1], 3), np.float32)
objp[0, :, :2] = np.mgrid[0:CHECKERBOARD[0], 0:CHECKERBOARD[1]].T.reshape(-1, 2)

objpoints = []  # points 3D réels
imgpoints = []  # points 2D détectés sur les photos
img_shape = None

subpix_criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.1)
flags_chess = (
    cv2.CALIB_CB_ADAPTIVE_THRESH
    + cv2.CALIB_CB_FAST_CHECK
    + cv2.CALIB_CB_NORMALIZE_IMAGE
)

images = sorted(list(IMAGES_DIR.glob("*.jpg")) + list(IMAGES_DIR.glob("*.png")))
print(f"{len(images)} images trouvées dans {IMAGES_DIR}")

for path in images:
    img = cv2.imread(str(path))
    if img is None:
        continue
    if img_shape is None:
        img_shape = img.shape[:2][::-1]  # (largeur, hauteur)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    ret, corners = cv2.findChessboardCorners(gray, CHECKERBOARD, flags_chess)
    if ret:
        objpoints.append(objp)
        corners2 = cv2.cornerSubPix(gray, corners, (3, 3), (-1, -1), subpix_criteria)
        imgpoints.append(corners2.reshape(1, -1, 2).astype(np.float32))
    else:
        print(f"Damier non détecté : {path.name}")

N_OK = len(objpoints)
print(f"Images valides retenues : {N_OK}")
if N_OK == 0:
    raise RuntimeError("Aucune image valide : vérifie le dossier et CHECKERBOARD.")

# Calibration Fisheye
K = np.zeros((3, 3))
D = np.zeros((4, 1))
rvecs = [np.zeros((1, 1, 3), dtype=np.float64) for _ in range(N_OK)]
tvecs = [np.zeros((1, 1, 3), dtype=np.float64) for _ in range(N_OK)]

calib_flags = (
    getattr(cv2.fisheye, "CALIB_CHECK_COND", 0)
    + getattr(cv2.fisheye, "CALIB_FIX_SKEW", 0)
)

rms, K, D, rvecs, tvecs = cv2.fisheye.calibrate(
    objpoints,
    imgpoints,
    img_shape,
    K,
    D,
    rvecs,
    tvecs,
    calib_flags,
    (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 1e-6),
)

# Permet de détecter d'éventuelles images de calibrations incorrectes
# for i in range(N_OK):
#     projected, _ = cv2.fisheye.projectPoints(objpoints[i], rvecs[i], tvecs[i], K, D)
#     p_obs = imgpoints[i].reshape(-1, 2)
#     p_proj = projected.reshape(-1, 2)
#     err = np.sqrt(np.mean(np.sum((p_obs - p_proj) ** 2, axis=1)))
#     print(f"{images[i].name} -> erreur = {err:.2f} px")

print(f"Erreur de reprojection (RMS) : {rms:.3f} px (idéalement inférieure à 0.5)")
print("K =\n", K)
print("D =\n", D)

np.savez(OUT_FILE, K=K, D=D, img_shape=np.array(img_shape))
print(f"Fichier sauvegardé : {OUT_FILE}")