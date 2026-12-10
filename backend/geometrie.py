"""Géométrie des tracés affichés sur la carte : décoder, simplifier, mesurer.

    from backend import geometrie

    points = geometrie.decoder_polyligne("cteiHyphMb@gC…")      # [[longitude, latitude], …]
    points = geometrie.alleger(points)                           # moins de points, arrondis
    geometrie.longueur_km(points)                                # longueur du tracé
    geometrie.arc(paris, new_york)                               # arc entre deux aéroports

Tous les points sont dans l'ordre [longitude, latitude], comme partout dans le backend.
Les réglages (finesse de la simplification, nombre de points d'un arc) sont dans
donnees/carte.json (conventions du projet).
"""

import functools
import json
import math

from backend.moteur_co2 import DOSSIER_DONNEES

FICHIER_REGLAGES = DOSSIER_DONNEES / "carte.json"
RAYON_TERRE_KM = 6371


@functools.cache
def charger_reglages(chemin=FICHIER_REGLAGES):
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)


def decoder_polyligne(texte, precision=5):
    """Décode une « polyligne encodée » (format de Google) en liste de points [longitude, latitude].

    Les sources n'envoient pas les tracés en clair mais dans ce format compact : chaque
    point est écrit comme un écart avec le précédent, en caractères.
    precision  nombre de décimales des coordonnées : 5 pour OpenRouteService ; Transitous
               annonce la sienne dans sa réponse (6 ou 7 selon la version de l'API).
    Lève ValueError si le texte est tronqué.
    """
    facteur = 10 ** precision
    points, position, latitude, longitude = [], 0, 0, 0
    while position < len(texte):
        ecarts = []
        for _ in range(2):  # un écart de latitude, puis un écart de longitude
            valeur, decalage = 0, 0
            while True:
                if position >= len(texte):
                    raise ValueError("Polyligne tronquée.")
                morceau = ord(texte[position]) - 63
                position += 1
                valeur |= (morceau & 0x1F) << decalage
                decalage += 5
                if morceau < 0x20:
                    break
            ecarts.append(~(valeur >> 1) if valeur & 1 else valeur >> 1)
        latitude += ecarts[0]
        longitude += ecarts[1]
        points.append([longitude / facteur, latitude / facteur])
    return points


def distance_km(a, b):
    """Distance en ligne droite entre deux points [longitude, latitude] (formule de haversine)."""
    lon1, lat1, lon2, lat2 = map(math.radians, [a[0], a[1], b[0], b[1]])
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * RAYON_TERRE_KM * math.asin(math.sqrt(h))


def longueur_km(points):
    """Longueur d'un tracé : la somme des distances entre ses points successifs."""
    return sum(distance_km(a, b) for a, b in zip(points, points[1:]))


def simplifier(points, tolerance, en_degres=False):
    """Retire les points qui ne changent presque pas la forme du tracé (méthode de Douglas-Peucker).

    Un point est gardé s'il s'écarte de plus de « tolerance » de la ligne droite qui
    relie ses voisins gardés. Le premier et le dernier point sont toujours gardés.
    tolerance  en kilomètres ; en degrés si « en_degres » (pour le fond de carte).
    """
    if len(points) < 3:
        return list(points)
    if en_degres:
        plan = points
    else:
        # On met les points à plat, en kilomètres, autour de la latitude moyenne : suffisant
        # pour comparer des écarts de quelques centaines de mètres.
        latitude_moyenne = math.radians(sum(point[1] for point in points) / len(points))
        km_par_degre = math.pi * RAYON_TERRE_KM / 180
        plan = [[point[0] * km_par_degre * math.cos(latitude_moyenne), point[1] * km_par_degre] for point in points]

    gardes = [False] * len(points)
    gardes[0] = gardes[-1] = True
    a_traiter = [(0, len(points) - 1)]  # une pile plutôt qu'une fonction qui s'appelle elle-même : pas de limite de profondeur
    while a_traiter:
        debut, fin = a_traiter.pop()
        (x1, y1), (x2, y2) = plan[debut], plan[fin]
        dx, dy = x2 - x1, y2 - y1
        longueur_carree = dx * dx + dy * dy
        ecart_max, plus_loin = 0.0, None
        for rang in range(debut + 1, fin):
            x, y = plan[rang]
            if longueur_carree == 0:
                ecart = math.hypot(x - x1, y - y1)
            else:
                # Distance du point au segment [debut, fin].
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / longueur_carree))
                ecart = math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))
            if ecart > ecart_max:
                ecart_max, plus_loin = ecart, rang
        if plus_loin is not None and ecart_max > tolerance:
            gardes[plus_loin] = True
            a_traiter.append((debut, plus_loin))
            a_traiter.append((plus_loin, fin))
    return [point for point, garde in zip(points, gardes) if garde]


def alleger(points, reglages=None):
    """Prépare un tracé pour la carte : simplifié, puis arrondi. Renvoie la nouvelle liste de points.

    La tolérance est une part de la longueur du tracé (« tolerance_relative ») : un
    trajet de 500 km et un trajet de 20 km gardent ainsi à peu près le même nombre de
    points, et le même aspect une fois affichés en entier. Elle ne descend pas sous
    « tolerance_min_m ».
    """
    reglages = reglages or charger_reglages()["traces"]
    tolerance_km = max(longueur_km(points) * reglages["tolerance_relative"], reglages["tolerance_min_m"] / 1000)
    decimales = reglages["decimales"]
    allege = []
    for point in simplifier(points, tolerance_km):
        arrondi = [round(point[0], decimales), round(point[1], decimales)]
        if not allege or arrondi != allege[-1]:  # l'arrondi peut créer des doublons
            allege.append(arrondi)
    return allege


def arc(depart, arrivee, nombre_de_points=None):
    """Points d'un arc de grand cercle entre deux points : le plus court chemin sur le globe.

    Sert à dessiner l'avion entre les deux aéroports de la paire de calcul. Ce n'est pas
    la route réelle d'un vol.
    Si l'arc traverse le méridien 180° (Tokyo-Los Angeles), les longitudes continuent
    au-delà de 180 au lieu de sauter à -180 : la ligne reste d'un seul tenant sur la carte.
    """
    reglages = charger_reglages()["traces"]
    nombre = nombre_de_points or reglages["points_d_un_arc"]
    lon1, lat1, lon2, lat2 = map(math.radians, [depart[0], depart[1], arrivee[0], arrivee[1]])
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    angle = 2 * math.asin(math.sqrt(h))
    if angle == 0:
        return [list(depart), list(arrivee)]
    points = []
    for rang in range(nombre):
        part = rang / (nombre - 1)
        a = math.sin((1 - part) * angle) / math.sin(angle)
        b = math.sin(part * angle) / math.sin(angle)
        x = a * math.cos(lat1) * math.cos(lon1) + b * math.cos(lat2) * math.cos(lon2)
        y = a * math.cos(lat1) * math.sin(lon1) + b * math.cos(lat2) * math.sin(lon2)
        z = a * math.sin(lat1) + b * math.sin(lat2)
        longitude = math.degrees(math.atan2(y, x))
        if points:  # même côté que le point précédent : pas de saut de 360°
            while longitude - points[-1][0] > 180:
                longitude -= 360
            while longitude - points[-1][0] < -180:
                longitude += 360
        points.append([round(longitude, reglages["decimales"]), round(math.degrees(math.atan2(z, math.hypot(x, y))), reglages["decimales"])])
    return points
