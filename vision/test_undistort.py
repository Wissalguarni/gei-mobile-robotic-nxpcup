from pathlib import Path
import cv2
import numpy as np
import undistort
import utils

BASE_DIR = Path(__file__).resolve().parent
IMAGES_DIR = BASE_DIR / "photos_calib_distort"

# 2. Prendre la première image du dossier photos_calib pour tester
images = sorted(list(IMAGES_DIR.glob("*.jpg")) + list(IMAGES_DIR.glob("*.png")))
if not images:
    raise RuntimeError(f"Aucune image trouvée dans {IMAGES_DIR}")

img_id=0
frame = cv2.imread(str(images[img_id]))
print(f"Image testée : {images[img_id].name} ({frame.shape[1]}x{frame.shape[0]})")

undistort.init_undistort()

undistorted = undistort.undistort(frame)

utils.show_frames([frame, undistorted])