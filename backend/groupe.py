"""Nombre de voyageurs : valeurs d'un groupe à partir des valeurs d'une personne.

    from backend import groupe

    voyageurs = groupe.lire_voyageurs("3")        # 3 ; ValueError si ce n'est pas 1 à 9
    groupe.appliquer(options, voyageurs)          # chaque option gagne une clé « groupe »

Les sources ne sont jamais réinterrogées : la distance et la durée ne dépendent pas du
nombre de voyageurs. Ce fichier part des options déjà calculées pour une personne.

Deux façons de compter, selon le mode (réglage « groupe » de donnees/bareme.json) :

- par personne (avion, train, car, vélo, marche) : chacun a son billet et sa part des
  émissions. Groupe = valeur d'une personne × nombre de voyageurs ; la valeur par
  personne ne change pas ;
- par véhicule (voiture) : le facteur d'émission et le prix (carburant, péages) sont ceux
  d'un véhicule, que le site attribuait jusqu'ici à une seule personne à bord.
  Nombre de véhicules = voyageurs ÷ places par véhicule, arrondi au supérieur.
  Groupe = valeur d'un véhicule × nombre de véhicules ; par personne = groupe ÷ voyageurs.

Le niveau A à E reste celui d'une personne (g CO2e par passager·km) : en voiture, il
peut donc changer de lettre quand on voyage à plusieurs.

Avec un seul voyageur, rien ne change : « groupe » répète les valeurs de l'option.
"""

import json
import math

from backend import modes
from backend.adaptateurs import commun
from backend.moteur_co2 import charger_niveaux, trouver_niveau


def charger_reglages(chemin=None):
    """Renvoie {"voyageurs_max": 9, "places_par_vehicule": {"voiture": 5}} (bareme.json, « à valider »)."""
    with open(chemin or commun.FICHIER_BAREME, encoding="utf-8") as fichier:
        reglages = json.load(fichier)["groupe"]
    return {"voyageurs_max": reglages["voyageurs_max"], "places_par_vehicule": reglages["places_par_vehicule"]}


def lire_voyageurs(texte, maximum=None):
    """« 3 » -> 3. Un texte vide ou absent vaut 1. Lève ValueError, avec un message à afficher, sinon."""
    maximum = maximum or charger_reglages()["voyageurs_max"]
    texte = "" if texte is None else str(texte).strip()
    if not texte:
        return 1
    # isdecimal : seulement des chiffres (ni « 2,5 », ni « -1 », ni « deux »).
    if not (texte.isascii() and texte.isdecimal()) or not 1 <= int(texte) <= maximum:
        raise ValueError(f"Le nombre de voyageurs doit être un nombre entier de 1 à {maximum}.")
    return int(texte)


def nombre_de_vehicules(voyageurs, places):
    """Voyageurs ÷ places par véhicule, arrondi au supérieur : 5 voyageurs et 5 places -> 1 ; 6 -> 2."""
    return math.ceil(voyageurs / places)


def _fois(valeur, coefficient):
    return None if valeur is None else valeur * coefficient


def _fourchette(incertitude, coefficient):
    return None if not incertitude else [incertitude[0] * coefficient, incertitude[1] * coefficient]


def appliquer(options, voyageurs, places_par_vehicule=None, niveaux=None):
    """Ajoute à chaque option (dictionnaire au format commun) ses valeurs de groupe. Renvoie la liste.

    options              options d'un segment, calculées pour une personne
    voyageurs            nombre de voyageurs (1 à 9)
    places_par_vehicule  {"voiture": 5} : modes comptés par véhicule, avec leurs places ;
                         par défaut, le réglage de bareme.json
    niveaux              niveaux à utiliser à la place du fichier (utile pour les tests)

    Chaque option reçoit « groupe » : {"voyageurs", "vehicules" (None si le mode se compte
    par personne), "places_par_vehicule", "prix_min", "prix_max", "co2_kg", "incertitude",
    "co2_indicatif_kg"}.
    Pour un mode compté par véhicule et plusieurs voyageurs, les valeurs par personne de
    l'option (prix, CO2, intensité, niveau, fourchette) sont recalculées, ses sources le
    disent et une remarque l'explique.
    """
    if places_par_vehicule is None:
        places_par_vehicule = charger_reglages()["places_par_vehicule"]
    for option in options:
        places = places_par_vehicule.get(option["mode"])
        vehicules = nombre_de_vehicules(voyageurs, places) if places else None
        if vehicules is not None and voyageurs > 1:
            # Les valeurs actuelles sont celles d'un véhicule. La part d'une personne :
            # (un véhicule × nombre de véhicules) ÷ nombre de voyageurs.
            part = vehicules / voyageurs
            niveaux = niveaux or charger_niveaux()
            option["prix_min"] = _fois(option["prix_min"], part)
            option["prix_max"] = _fois(option["prix_max"], part)
            option["co2_kg"] *= part
            option["intensite_g_pkm"] *= part
            option["niveau"] = trouver_niveau(option["intensite_g_pkm"], niveaux)
            option["incertitude"] = _fourchette(option["incertitude"], part)
            if option.get("co2_indicatif"):
                option["co2_indicatif"] = {**option["co2_indicatif"], "co2_kg": option["co2_indicatif"]["co2_kg"] * part,
                                           "intensite_g_pkm": _fois(option["co2_indicatif"].get("intensite_g_pkm"), part)}
            s = "s" if vehicules > 1 else ""
            partage = f"{vehicules} véhicule{s} pour {voyageurs} voyageurs ({places} places par véhicule, convention à valider)"
            option["source"] = {**option["source"], "co2": f"{option['source']['co2']} ; {partage}",
                                "prix": f"{option['source']['prix']} ; {partage}"}
            option["remarques"] = [*option["remarques"],
                                   f"{voyageurs} voyageurs dans {vehicules} véhicule{s} ({modes.nom(option['mode']).lower()}, {places} places "
                                   f"par véhicule) : le CO₂ et le prix (carburant, péages) sont ceux de{'s' if vehicules > 1 else ' ce'} "
                                   f"véhicule{s}, partagés entre les voyageurs."]
        # Le groupe : la valeur d'une personne × le nombre de voyageurs. Pour un mode compté par
        # véhicule, c'est aussi la valeur d'un véhicule × le nombre de véhicules.
        indicatif = option.get("co2_indicatif")
        option["groupe"] = {
            "voyageurs": voyageurs,
            "vehicules": vehicules,
            "places_par_vehicule": places if vehicules is not None else None,
            "prix_min": _fois(option["prix_min"], voyageurs),
            "prix_max": _fois(option["prix_max"], voyageurs),
            "co2_kg": option["co2_kg"] * voyageurs,
            "incertitude": _fourchette(option["incertitude"], voyageurs),
            "co2_indicatif_kg": indicatif["co2_kg"] * voyageurs if indicatif else None,
        }
    return options


def additionner(options):
    """Valeurs de groupe d'un voyage : la somme de celles des options choisies (une par segment).

    Une option sans clé « groupe » compte pour une personne.
    """
    groupes = [option.get("groupe") or {**option, "voyageurs": 1} for option in options]
    incertitude = None
    if all(groupe["incertitude"] for groupe in groupes):
        incertitude = [sum(groupe["incertitude"][0] for groupe in groupes), sum(groupe["incertitude"][1] for groupe in groupes)]
    return {
        "voyageurs": groupes[0]["voyageurs"],
        "prix_min": sum(groupe["prix_min"] for groupe in groupes),
        "prix_max": sum(groupe["prix_max"] for groupe in groupes),
        "co2_kg": sum(groupe["co2_kg"] for groupe in groupes),
        "incertitude": incertitude,
    }
