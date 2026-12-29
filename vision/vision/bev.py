from pathlib import Path
import cv2
import numpy as np
from .constants import *

M = None
out_size = None


def init_bev():
    global M, out_size

    data = np.load(BEV_FILE)
    M = data["M"]
    out_size = tuple(data["out_size"])  # (largeur, hauteur)


def to_bev(frame):
    if M is None or out_size is None:
        raise RuntimeError("Initialisation nécessaire avant l'appel de to_bev")

    return cv2.warpPerspective(
        frame,
        M,
        out_size,
        flags=cv2.INTER_NEAREST,  # plus rapide que INTER_LINEAR en course
    )