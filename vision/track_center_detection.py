import numpy as np


# Cette ancienne fonction reçoit un masque binaire et le numéro d'une ligne.
# Elle cherche le début des deux premières régions blanches et renvoie la colonne
# située à mi-chemin, ou None si elle n'en trouve pas deux. Elle servait à obtenir
# un premier centre de piste ; elle est conservée mais n'est plus utilisée ici.
def find_track_center(bin_img, line):
    left_side = None
    right_side = None

    is_left = True
    is_in_region = False

    for col_idx, pixel in enumerate(bin_img[line]):
        if not is_in_region and pixel == 255:
            is_in_region = True

            if is_left:
                left_side = col_idx
                is_left = False
            else:
                right_side = col_idx
                break

        if pixel == 0:
            is_in_region = False

    if left_side == None or right_side == None:
        print("Warning, no center detected, None returned")
        return None

    center_col = (left_side + right_side) // 2

    return center_col


# Cette fonction reçoit un masque binaire et le numéro de la ligne à parcourir.
# Elle repère les groupes de pixels blancs et renvoie leurs limites sous forme
# de couples (début, fin), avec les deux limites incluses, ou une liste vide.
# Cela permet de localiser les marquages noirs devenus blancs après le seuillage.
def find_regions(bin_img, line):

    regions = []
    is_in_region = False

    for col_idx, pixel in enumerate(bin_img[line]):

        if not is_in_region and pixel == 255:
            is_in_region = True
            region_start = col_idx

        if is_in_region and pixel == 0:
            is_in_region = False
            region_end = col_idx - 1
            regions.append((region_start, region_end))

    # Fermer aussi une région qui atteint le bord droit.
    if is_in_region:
        region_end = len(bin_img[line]) - 1
        regions.append((region_start, region_end))

    return regions


# Cette fonction reçoit les intervalles (début, fin) trouvés sur une ligne.
# Elle calcule leur milieu et renvoie la liste des positions horizontales,
# dans le même ordre. On représente ainsi chaque marquage par un seul point
# pour pouvoir ensuite relier les points appartenant à une même bordure.
def find_region_centers(regions_line):
    centers = []

    for start, end in regions_line:

        center = (start + end) / 2

        centers.append(center)

    return centers


# Cette fonction reçoit les lignes analysées, rangées du haut vers le bas,
# les centres trouvés sur chacune et un écart minimal en pixels (min_width).
# Elle remonte depuis le bas et cherche une ligne avec exactement deux centres
# assez espacés. Elle renvoie les deux points (x, y), gauche puis droite, ou None.
# Cette paire sert de départ au suivi, sans garantir que ce sont les bons bords.
def find_initial_boundaries(lines, all_centers, min_width=0):
    # Deux centres ne garantissent pas qu’il s’agit des bonnes bordures.
    for line, centers in zip(reversed(lines), reversed(all_centers)):
        if len(centers) == 2:
            left_center, right_center = sorted(centers)

            if right_center - left_center < min_width:
                continue

            return (left_center, line), (right_center, line)

    return None


# Cette fonction reçoit les lignes rangées du haut vers le bas et leurs centres.
# max_distance limite l'écart horizontal entre deux points associés, en pixels ;
# min_width fixe l'écart minimal de la paire de départ. Après cette initialisation,
# elle remonte les lignes et relie les points proches, sans partager un même point
# entre les deux bords ni inverser gauche et droite. Elle renvoie deux listes
# de points (x, y), éventuellement vides ou partielles. Ces bordures servent
# ensuite à calculer le milieu de la piste là où les deux côtés sont présents.
def track_boundaries(lines, all_centers, max_distance=50, min_width=0):
    initial_points = find_initial_boundaries(lines, all_centers, min_width)

    if initial_points is None:
        return [], []

    left_point, right_point = initial_points

    left_boundary = [left_point]
    right_boundary = [right_point]

    start_line = left_point[1]

    # Deux pas verticaux autorisent une ligne sans détection.
    line_step = max(int(y2) - int(y1) for y1, y2 in zip(lines[:-1], lines[1:]))
    max_gap_y = 2 * line_step

    for line, centers in zip(reversed(lines), reversed(all_centers)):

        if line >= start_line:
            continue

        candidates = []

        for center in centers:
            left_distance = abs(center - left_point[0])
            right_distance = abs(center - right_point[0])

            if left_distance <= max_distance and left_point[1] - line <= max_gap_y:
                candidates.append((left_distance, "left", center))

            if right_distance <= max_distance and right_point[1] - line <= max_gap_y:
                candidates.append((right_distance, "right", center))

        # Traiter les associations les plus proches en premier.
        candidates.sort()

        used_centers = set()
        assigned_sides = set()

        for _, side, center in candidates:

            # Un centre et une bordure ne sont associés qu’une fois par ligne.
            if center in used_centers or side in assigned_sides:
                continue

            if side == "left":

                if center >= right_point[0]:
                    continue

                left_point = (center, line)
                left_boundary.append(left_point)

            else:

                if center <= left_point[0]:
                    continue

                right_point = (center, line)
                right_boundary.append(right_point)

            used_centers.add(center)
            assigned_sides.add(side)

    return left_boundary, right_boundary


# Cette fonction reçoit les deux listes de points (x, y) des bordures.
# Aux hauteurs où les deux existent et où la gauche est bien avant la droite,
# elle calcule leur milieu. Elle renvoie les centres (x, y) du bas vers le haut,
# ou une liste vide. Ces points donnent une trajectoire centrale candidate,
# sans inventer de centre lorsqu'un côté manque.
def compute_track_centers(left_boundary, right_boundary):

    track_centers = []

    left_dict = {y: x for x, y in left_boundary}
    right_dict = {y: x for x, y in right_boundary}

    # Ne calculer un milieu que si les deux bords sont présents au même y.
    common_lines = left_dict.keys() & right_dict.keys()

    for line in sorted(common_lines, reverse=True):

        left_x = left_dict[line]
        right_x = right_dict[line]

        if left_x < right_x:
            center = (left_x + right_x) / 2
            track_centers.append((center, line))

    return track_centers
