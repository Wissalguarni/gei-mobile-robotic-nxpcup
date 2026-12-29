from pathlib import Path
import cv2
import numpy as np
import vision.undistort as undistort
import vision.bev as bev
import vision.utils as utils
from vision.constants import *


# 2. Prendre la première image du dossier pour tester
images = sorted(list(PHOTOS_CALIB_BEV.glob("*.jpg")) + list(PHOTOS_CALIB_BEV.glob("*.png")))
if not images:
    raise RuntimeError(f"Aucune image trouvée dans {PHOTOS_CALIB_BEV}")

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