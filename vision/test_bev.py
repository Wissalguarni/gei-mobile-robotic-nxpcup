from pathlib import Path
import cv2
import numpy as np
import undistort
import bev
import utils

BASE_DIR = Path(__file__).resolve().parent
IMAGES_DIR = BASE_DIR / "photos_calib_bev"

# 2. Prendre la première image du dossier pour tester
images = sorted(list(IMAGES_DIR.glob("*.jpg")) + list(IMAGES_DIR.glob("*.png")))
if not images:
    raise RuntimeError(f"Aucune image trouvée dans {IMAGES_DIR}")

img_id=1
img_path = Path(str(images[img_id]))
frame = cv2.imread(img_path)
print(f"Image testée : {images[img_id].name} ({frame.shape[1]}x{frame.shape[0]})")

undistort.init_undistort()
bev.init_bev()

undistorted = undistort.undistort(frame)
bev_frame = bev.to_bev(undistorted)

utils.show_frames([frame, undistorted, bev_frame])

cv2.imwrite(img_path.with_stem(f"{img_path.stem}_out"), bev_frame)