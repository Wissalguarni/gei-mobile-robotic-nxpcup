from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

CALIB_DIR = ROOT_DIR / "calibration"

PHOTOS_CALIB_BEV = CALIB_DIR / "photos_calib_bev"
PHOTOS_CALIB_DIST = CALIB_DIR / "photos_calib_dist"

DIST_FILE = CALIB_DIR / "calib_distortion.npz"

BEV_FILE = CALIB_DIR / "calib_bev.npz"

SRC_IMG_DIR = ROOT_DIR / "src_img_piste"
DEST_IMG_DIR = ROOT_DIR / "dest_img_piste"