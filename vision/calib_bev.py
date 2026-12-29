from pathlib import Path
import cv2
import numpy as np

from undistort import init_undistort, undistort

BASE_DIR = Path(__file__).resolve().parent
IMAGE_PATH = BASE_DIR / "photos_calib_bev" /"photo1.png"
OUT_BEV_FILE = BASE_DIR / "bev_calib.npz"

# 1. Initialiser et redresser l'image via ton module
init_undistort()
frame = cv2.imread(str(IMAGE_PATH))
if frame is None:
    raise FileNotFoundError(f"Image introuvable : {IMAGE_PATH}")

undistorted = undistort(frame)

# 2. Proportions exactes A4 (210 x 297 mm) dans la vue aérienne
A4_W, A4_H = 105, 149
OUT_W, OUT_H = 400, 500
offset_x = (OUT_W - A4_W) // 2
offset_y = OUT_H - A4_H - 30

dst_pts = np.float32([
    [offset_x, offset_y],                  # haut-gauche
    [offset_x + A4_W, offset_y],           # haut-droit
    [offset_x + A4_W, offset_y + A4_H],    # bas-droit
    [offset_x, offset_y + A4_H],           # bas-gauche
])

points = []
labels = ["1: haut-gauche", "2: haut-droit", "3: bas-droit", "4: bas-gauche"]
display = undistorted.copy()


def update_bev():
    src_pts = np.float32(points)
    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    bev = cv2.warpPerspective(undistorted, M, (OUT_W, OUT_H))

    cv2.imshow("Vue aerienne (BEV)", bev)
    np.savez(
        OUT_BEV_FILE,
        M=M,
        src_pts=src_pts,
        dst_pts=dst_pts,
        out_size=np.array([OUT_W, OUT_H]),
    )
    print(f"\nCalibration BEV sauvegardee dans {OUT_BEV_FILE}")
    print("M =\n", M)


def on_mouse(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN and len(points) < 4:
        points.append([x, y])
        cv2.circle(display, (x, y), 5, (0, 255, 0), -1)
        cv2.putText(
            display,
            labels[len(points) - 1],
            (x + 8, y - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 255, 0),
            1,
        )
        if len(points) == 4:
            update_bev()


cv2.namedWindow("Cliquez les 4 coins de la feuille A4")
cv2.setMouseCallback("Cliquez les 4 coins de la feuille A4", on_mouse)

print("Ordre des clics : 1. Haut-gauche  2. Haut-droit  3. Bas-droit  4. Bas-gauche")
print("Touche 'r' pour recommencer | 'q' ou Echap pour quitter")

while True:
    cv2.imshow("Cliquez les 4 coins de la feuille A4", display)
    key = cv2.waitKey(20) & 0xFF
    if key == ord("r"):
        points.clear()
        display = undistorted.copy()
    elif key in (ord("q"), 27):
        break

cv2.destroyAllWindows()