"""Aéroports : trouver ceux qui desservent une ville.

    from backend.adaptateurs import aeroports

    aeroports.aeroports_proches([2.3522, 48.8566])   # Paris -> ORY puis CDG

Ce n'est pas une API : le fichier est embarqué dans backend/donnees/aeroports.csv.
Source : OurAirports, airports.csv (domaine public), téléchargé le 2026-12-09 (avec runways.csv, pour la longueur des pistes) et
réduit par scripts/preparer_aeroports.py aux grands et moyens aéroports ayant des
vols réguliers et un code IATA.

Règle (réglages dans donnees/disponibilites.json, « avion », conventions du projet) :
- un aéroport dessert une ville s'il est à moins de 100 km à vol d'oiseau ;
- on garde les 5 plus proches, grands ou moyens : l'aéroport d'Ajaccio (moyen, à 5 km)
  passe avant celui de Figari (grand, à 56 km) ;
- pour un long vol (plus de 3 000 km), on ne garde que les grands : c'est le
  comparateur qui le demande, avec « grands_seulement ».
Le fichier ne dit ni quel aéroport a le plus de vols, ni vers où l'on peut voler :
c'est le Travel Impact Model qui sert ensuite à écarter les paires sans vol connu.

Pour deviner l'aéroport principal d'une ville (fonction « classer_par_importance »), on
prend, parmi les aéroports presque aussi proches que le plus proche (30 km de plus au
maximum), celui qui a la plus longue piste. À Paris, cela donne Roissy avant Orly ; à
New York, JFK avant LaGuardia ; à Ajaccio, l'aéroport d'Ajaccio et non Figari, à 56 km.
Ce n'est qu'un indice : la longueur d'une piste ne mesure pas le trafic.
"""

import csv
import functools
import json

from backend.adaptateurs import commun

FICHIER_AEROPORTS = commun.DOSSIER_BACKEND / "donnees" / "aeroports.csv"
SOURCE = "OurAirports (domaine public)"

FICHIER_REGLAGES = commun.DOSSIER_BACKEND / "donnees" / "disponibilites.json"


def charger_reglages(chemin=FICHIER_REGLAGES):
    """Lit les réglages de l'avion (donnees/disponibilites.json, conventions du projet)."""
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)["avion"]


# functools.cache : le fichier n'est lu qu'une fois, puis gardé en mémoire.
@functools.cache
def charger_aeroports(chemin=FICHIER_AEROPORTS):
    with open(chemin, encoding="utf-8", newline="") as fichier:
        return [
            {
                "iata": ligne["iata_code"],
                "nom": ligne["name"],
                "grand": ligne["type"] == "large_airport",
                # Longueur de la plus longue piste, en mètres (0 si le fichier ne la donne pas).
                "piste_m": int(ligne["piste_max_m"] or 0),
                "point": [float(ligne["longitude_deg"]), float(ligne["latitude_deg"])],
            }
            for ligne in csv.DictReader(fichier)
        ]


def classer_par_importance(proches):
    """Range des aéroports proches d'une même ville, le plus probable aéroport principal d'abord.

    D'abord ceux qui ne sont pas à plus de « paire_de_calcul_ecart_km » de plus que le plus
    proche, par longueur de piste décroissante ; ensuite les autres, de la même façon.
    """
    if not proches:
        return []
    limite_km = min(aeroport["eloignement_km"] for aeroport in proches) + charger_reglages()["paire_de_calcul_ecart_km"]
    return sorted(proches, key=lambda aeroport: (aeroport["eloignement_km"] > limite_km, -aeroport["piste_m"]))


def aeroports_proches(point, grands_seulement=False, chemin=FICHIER_AEROPORTS):
    """Renvoie les aéroports qui desservent un point [longitude, latitude], du plus proche au plus loin.

    grands_seulement  ne garder que les grands aéroports (pour un long vol)

    Chaque aéroport est un dictionnaire {"iata", "nom", "grand", "piste_m", "point", "eloignement_km"}.
    La liste est vide s'il n'y a aucun aéroport à moins de 100 km.
    """
    reglages = charger_reglages()
    proches = []
    for aeroport in charger_aeroports(chemin):
        if grands_seulement and not aeroport["grand"]:
            continue
        eloignement_km = commun.distance_vol_oiseau_km(point, aeroport["point"])
        if eloignement_km <= reglages["rayon_km"]:
            proches.append({**aeroport, "eloignement_km": eloignement_km})
    return sorted(proches, key=lambda aeroport: aeroport["eloignement_km"])[: reglages["nombre_max"]]
