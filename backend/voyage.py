"""Voyage en plusieurs segments : totaux et raccourcis.

Vocabulaire :
- une étape est un lieu (Paris, Barcelone, Madrid) ;
- un segment est le trajet entre deux étapes qui se suivent (Paris → Barcelone) ;
- un voyage est la suite des segments ; l'utilisateur choisit un mode par segment.

    from backend.voyage import totaliser, calculer_raccourcis

    total = totaliser([option_du_segment_1, option_du_segment_2])
    raccourcis = calculer_raccourcis(segments)

Règle du format commun : le prix, la durée et le CO2 s'additionnent d'un segment à
l'autre. Seule la durée ajoute un terme : un temps d'attente entre deux segments,
lu dans donnees/bareme.json (« à valider »).

Les options sont des dictionnaires au format commun (voir modeles.py).
"""

from backend import reperes
from backend.adaptateurs import commun
from backend.moteur_co2 import charger_niveaux, trouver_niveau

# Plafond du premier produit : 6 segments, donc 7 lieux (départ, 5 étapes, arrivée).
SEGMENTS_MAX = 6

# Les trois raccourcis : pour chacun, la valeur à rendre la plus petite possible.
# Le prix étant une fourchette, « le moins cher » compare le milieu des fourchettes.
CRITERES = {
    "moins_emetteur": lambda option: option["co2_kg"],
    "plus_rapide": lambda option: option["duree_min"],
    "moins_cher": lambda option: (option["prix_min"] + option["prix_max"]) / 2,
}


def charger_attente_min():
    """Temps d'attente compté entre deux segments, en minutes (bareme.json, « à valider »)."""
    return commun.charger_reglages_voyage()["attente_entre_segments_min"]


def totaliser(options, attente_min=None, niveaux=None, budget=reperes.BUDGET_DU_FICHIER):
    """Additionne les options choisies, une par segment. Renvoie le total du voyage.

    options      une option par segment, dans l'ordre du voyage
    attente_min  temps d'attente entre deux segments ; par défaut, celui du barème
    """
    if not options:
        raise ValueError("Il faut au moins une option pour calculer un total.")
    if attente_min is None:
        attente_min = charger_attente_min()
    niveaux = niveaux or charger_niveaux()
    if budget == reperes.BUDGET_DU_FICHIER:
        budget = reperes.charger_budget()

    distance_km = sum(option["distance_km"] for option in options)
    co2_kg = sum(option["co2_kg"] for option in options)
    # Une attente entre chaque paire de segments : aucune pour un seul segment.
    attente_totale_min = attente_min * (len(options) - 1)
    # La fourchette du total n'existe que si chaque segment a la sienne.
    incertitude = None
    if all(option["incertitude"] for option in options):
        incertitude = [sum(option["incertitude"][0] for option in options), sum(option["incertitude"][1] for option in options)]
    # Niveau du voyage entier : l'intensité moyenne, pas la moyenne des lettres.
    # Sans distance (départ et arrivée au même endroit), il n'y a pas d'intensité à calculer : 0.
    intensite_g_pkm = co2_kg / distance_km * 1000 if distance_km > 0 else 0.0
    niveau = trouver_niveau(intensite_g_pkm, niveaux)
    # Marche et vélo : jours d'étape des segments qui durent plus d'une journée d'effort.
    jours_d_etape = sum((option.get("effort") or {}).get("jours") or 0 for option in options)
    return {
        "modes": [option["mode"] for option in options],
        "distance_km": distance_km,
        "duree_min": sum(option["duree_min"] for option in options) + attente_totale_min,
        "attente_totale_min": attente_totale_min,
        # La durée ci-dessus additionne des temps d'effort (marche, vélo) : elle ne compte pas les
        # nuits. Ce nombre de jours d'étape le rappelle à l'affichage (0 s'il n'y en a pas).
        "jours_d_etape": jours_d_etape,
        "prix_min": sum(option["prix_min"] for option in options),
        "prix_max": sum(option["prix_max"] for option in options),
        "co2_kg": co2_kg,
        "intensite_g_pkm": intensite_g_pkm,
        "niveau": niveau,
        "niveau_libelle": reperes.libelle_du_niveau(niveau, niveaux, co2_kg),
        "incertitude": incertitude,
        "part_budget_pct": co2_kg / budget["valeur_kg_par_an"] * 100 if budget else None,
    }


def calculer_raccourcis(segments, attente_min=None):
    """Renvoie {"moins_emetteur": total, "plus_rapide": total, "moins_cher": total}.

    Pour chaque raccourci, on prend la meilleure option de chaque segment : inutile
    d'essayer toutes les combinaisons, puisque les valeurs s'additionnent.
    Renvoie None si un segment n'a aucune option : le voyage ne peut pas être totalisé.
    """
    if any(not segment["options"] for segment in segments):
        return None
    return {
        nom: totaliser([min(segment["options"], key=critere) for segment in segments], attente_min)
        for nom, critere in CRITERES.items()
    }
