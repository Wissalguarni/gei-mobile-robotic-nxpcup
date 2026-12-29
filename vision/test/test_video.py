"""Test sur une vidéo : suivi de piste, vidéo annotée et diagnostics CSV. Q pour arrêter."""
import argparse
import csv
from pathlib import Path
from time import monotonic

import cv2
import numpy as np

from vision.threshold import thresholding_noise_removal
from vision.track_center_detection import (
    find_regions,
    find_region_centers,
    track_boundaries,
    compute_track_centers,
)

from vision.constants import *

FILE_NAME = "Intersection video.mov"


# Cette fonction reçoit une image couleur, une liste de points (x, y), une couleur
# au format BGR et l'option cross. Elle relie les points et dessine des cercles,
# ou des croix si cross vaut True. Elle ne renvoie rien : les dessins sont ajoutés
# directement sur l'image reçue. Si la liste est vide, elle ne modifie pas l'image.
def draw_points(image, coordinates, color, cross=False):
    """Relier les points et les marquer par des cercles ou des croix."""
    if not len(coordinates):
        return
    points = np.rint(coordinates).astype(np.int32).reshape(-1, 2)
    cv2.polylines(image, [points], False, color, 2, cv2.LINE_AA)
    for x, y in points:
        if cross:
            cv2.drawMarker(image, (int(x), int(y)), color, cv2.MARKER_CROSS, 10, 2)
        else:
            cv2.circle(image, (int(x), int(y)), 3, color, -1)


class SuiviAnormal(Exception):
    pass


# Cette fonction reçoit les points actuels, ceux du dernier suivi accepté,
# un seuil de déplacement horizontal en pixels et un nom pour le message d'erreur.
# Elle compare les positions x des points qui ont la même hauteur y. Si un écart
# dépasse le seuil, elle déclenche une erreur SuiviAnormal pour signaler le saut.
# Elle ne renvoie rien et ne compare pas les points qui n'ont pas de hauteur commune.
def verifier_sauts(points, points_valides, seuil_saut, nom):
    for x, y in points:
        for x_valide, y_valide in points_valides:
            if y == y_valide and abs(x - x_valide) > seuil_saut:
                raise SuiviAnormal(f"{nom} jump at y={y}")


def main():
    #gestion du chemin de sortie et du fichier CSV associé
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='Vidéo MP4 de sortie (CSV au même emplacement).')
    args = parser.parse_args()
    output = (args.output or Path(__file__).resolve().parent / 'dest_img_piste' / 'test_video.mp4').resolve()
    if args.output is None:
        default_output = output
        suffix = 2
        while output.exists() or output.with_suffix('.csv').exists():
            output = default_output.with_name(f'{default_output.stem}_{suffix}.mp4')
            suffix += 1
    report = output.with_suffix('.csv')
    if output.suffix.lower() != '.mp4':
        parser.error('La sortie doit avoir une extension .mp4.')
    if output.exists() or report.exists():
        parser.error('La sortie existe déjà : choisir un autre --output.')
    #ouverture de la vidéo, si webcam live remplacer par capture = cv2.VideoCapture(0)
    capture = cv2.VideoCapture(f"{SRC_IMG_DIR}/{FILE_NAME}")
    writer = None
    count = 0
    try:
        if not capture.isOpened():
            raise RuntimeError('Impossible d’ouvrir la webcam.')
        fps = capture.get(cv2.CAP_PROP_FPS)
        if not np.isfinite(fps) or fps <= 0:
            fps = 30.0
        # Cette cadence sert au MP4 ; les diagnostics utilisent le temps réellement écoulé.
        ok, frame = capture.read()
        if not ok:
            raise ValueError('Aucune image reçue de la webcam.')
        height, width = frame.shape[:2]
        if height <= 300:
            raise ValueError('La webcam doit fournir une hauteur supérieure à 300 px pour ce test.')
        lines = np.linspace(int(0.50 * height), int(0.70 * height), 50, dtype=int)
        output.parent.mkdir(parents=True, exist_ok=True)
        # Le bandeau et les éventuels pixels de remplissage ne changent pas les calculs.
        video_size = (2 * width, height + 100 + height % 2)  # Bandeau et hauteur paire.
        writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*'mp4v'), fps, video_size)
        if not writer.isOpened():
            raise RuntimeError(f'Impossible de créer {output}')
        started = monotonic()
        print('Webcam ouverte. Q ou Échap pour arrêter.')
        with report.open('x', newline='', encoding='utf-8') as handle:
            log = csv.writer(handle)
            log.writerow(['frame', 'time_s', 'boundaries', 'left_points', 'right_points', 'track_centers'])

            #début de la boucle principale de traitement des images
            dernier_suivi_valide = None
            seuil_saut = 100  # Déplacement horizontal maximal en pixels à hauteur égale.
            while ok:
                stamp = monotonic() - started #temps écoulé depuis le début du test, en secondes
                # Extraire les marquages noirs dans un masque binaire.
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                mask = thresholding_noise_removal(gray, blocksize=101, MIN_AREA=1000)
                # Repérer les marquages sur les lignes de balayage.
                #all_centers=[régions trouvées sur chaque ligne]
                all_centers = [
                    find_region_centers(find_regions(mask, line))
                    for line in lines
                ]
                # Suivre les deux bordures et calculer leurs milieux.
                #left=[(x, y) pour chaque point de la bordure gauche], right=[(x, y) pour chaque point de la bordure droite]
                left, right = track_boundaries(
                    lines, all_centers, max_distance=50, min_width=0.20 * width
                )
                centers = compute_track_centers(left, right)
                #exception: suivi anormal si moins de 2 centres détectés 
                # ou si un saut horizontal trop important
                try:
                    if len(centers) < 2:
                        raise SuiviAnormal("fewer than 2 centers detected")

                    # La première mesure exploitable initialise la référence.
                    if dernier_suivi_valide is not None:
                        left_valide, right_valide, centers_valides = dernier_suivi_valide
                        verifier_sauts(left, left_valide, seuil_saut, "left boundary")
                        verifier_sauts(right, right_valide, seuil_saut, "right boundary")
                        verifier_sauts(centers, centers_valides, seuil_saut, "center")
                except SuiviAnormal as erreur:
                    centers = []
                    etat_suivi = f"(Tracking lost - probable intersection or turn) - {erreur}"
                else:
                    dernier_suivi_valide = (left, right, centers)
                    etat_suivi = "Normal tracking"

                # Vérifier que les centres retournés utilisent les deux bords à la même hauteur.
                left_by_y = dict((y, x) for x, y in left)
                right_by_y = dict((y, x) for x, y in right)
                assert all(y in left_by_y and y in right_by_y
                           and np.isclose(x, (left_by_y[y] + right_by_y[y]) / 2)
                           for x, y in centers)

                # Dessiner sur une copie couleur, sans modifier le masque.
                normal_view = frame.copy()
                for line in (lines[0], lines[-1]):
                    cv2.line(normal_view, (0, int(line)), (width - 1, int(line)), (255, 255, 0), 1)
                # Dessiner les points détectés sur les images de sortie
                draw_points(normal_view, left, (0, 255, 255))
                draw_points(normal_view, right, (255, 0, 255))
                draw_points(normal_view, centers, (255, 0, 0), cross=True)
                boundaries = int(bool(left)) + int(bool(right))
                diagnostic = (f'Frame {count} | {stamp:.2f}s | Boundaries {boundaries}/2 '
                             f'(L:{len(left)} R:{len(right)}) | Centers {len(centers)}')
                canvas = np.full((video_size[1], video_size[0], 3), 245, dtype=np.uint8)
                canvas[100:100 + height, :width] = normal_view
                canvas[100:100 + height, width:] = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
                for text, origin in [(diagnostic, (12, 25)),
                                     (f'Left: yellow | Right: magenta | Centers: blue | Zone y={lines[0]}..{lines[-1]} (50 lines)', (12, 55)),
                                     (etat_suivi, (12, 82))]:
                    cv2.putText(canvas, text, origin, cv2.FONT_HERSHEY_SIMPLEX,
                                0.55, (20, 20, 20), 1, cv2.LINE_AA)
                writer.write(canvas)
                log.writerow([count, f'{stamp:.6f}', boundaries, len(left), len(right),
                              len(centers)])
                print(diagnostic, flush=True)
                count += 1
                cv2.imshow('Suivi de piste - webcam', canvas)
                if cv2.waitKey(1) & 0xFF in (ord('q'), 27):
                    break
                ok, frame = capture.read()
        print(f'Terminé : {count} images\nVidéo : {output}\nDiagnostics : {report}')
    except KeyboardInterrupt:
        print('Arrêt demandé au clavier.')
    finally:
        # Libérer les ressources même si le traitement échoue.
        capture.release()
        if writer is not None:
            writer.release()
        cv2.destroyAllWindows()


if __name__ == '__main__':
    main()
