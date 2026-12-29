from pathlib import Path
import cv2
import numpy as np
import vision.undistort as undistort
import vision.utils as utils
from vision.constants import *


# Prendre la première image du dossier photos_calib pour tester
images = sorted(list(PHOTOS_CALIB_DIST.glob("*.jpg")) + list(PHOTOS_CALIB_DIST.glob("*.png")))
if not images:
    raise RuntimeError(f"Aucune image trouvée dans {PHOTOS_CALIB_DIST}")

img_id=0
frame = cv2.imread(str(images[img_id]))
print(f"Image testée : {images[img_id].name} ({frame.shape[1]}x{frame.shape[0]})")

undistort.init_undistort()

undistorted = undistort.undistort(frame)

utils.show_frames([frame, undistorted])