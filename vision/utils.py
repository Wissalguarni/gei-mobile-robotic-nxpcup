import numpy as np
import cv2
from cv2.typing import MatLike

def show_frames(frames: list[MatLike], title: str = "") -> None:

    # Aligner toutes les images sur la même hauteur (en gardant les proportions)
    target_h = max(frame.shape[0] for frame in frames)
    resized = []
    for f in frames:
        if f.ndim == 2:  # au cas où une image serait en niveaux de gris
            f = cv2.cvtColor(f, cv2.COLOR_GRAY2BGR)
        h, w = f.shape[:2]
        if h != target_h:
            new_w = int(w * (target_h / h))
            f = cv2.resize(f, (new_w, target_h), interpolation=cv2.INTER_AREA)
        resized.append(f)

    comparaison = np.hstack(resized)
    cv2.imshow(title, comparaison)
    cv2.waitKey(0)
    cv2.destroyAllWindows()