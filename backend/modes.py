"""Liste centrale des modes de transport (donnees/modes.json).

    from backend import modes

    modes.modes_actifs()        # les modes proposés par le site, dans l'ordre d'affichage
    modes.article("bus")        # « le car »
    modes.nom("bus")            # « Car »

Un mode est déclaré une seule fois, dans modes.json. Le serveur envoie cette liste aux
pages (routes /comparer et /reference) : ni le front ni les scripts n'ont de liste à eux.

Pour ajouter un mode, il faut : une entrée dans modes.json, un facteur d'émission
(facteurs_emission.json), un barème de prix (bareme_prix.json) et une fonction de
recherche dans comparateur.py. « verifier » dit clairement ce qui manque.
"""

import functools
import json
import re

from backend.moteur_co2 import DOSSIER_DONNEES

FICHIER_MODES = DOSSIER_DONNEES / "modes.json"
CHAMPS = ("id", "nom", "article", "ordre", "actif", "note_duree", "pictogramme", "trait")
# Un pictogramme est inséré tel quel dans la page : on n'y accepte que des formes simples
# (pas de script, pas de lien, pas d'image), pour qu'un fichier mal rempli ne puisse rien casser.
PICTOGRAMME_ACCEPTE = re.compile(r'^(<(path|rect|circle|ellipse|line|polyline|polygon)( [a-z-]+="[^"<>]*")*/>)+$')
# Dessin du tracé d'un mode sur la carte : une couleur « #RRGGBB » et des longueurs en pixels.
COULEUR_ACCEPTEE = re.compile(r"^#[0-9A-Fa-f]{6}$")
TIRETS_ACCEPTES = re.compile(r"^(\d+( \d+)*)?$")


def _trait_correct(trait):
    return (
        isinstance(trait, dict) and set(trait) == {"couleur", "tirets", "nom"}
        and all(isinstance(valeur, str) for valeur in trait.values())
        and bool(COULEUR_ACCEPTEE.match(trait["couleur"])) and bool(TIRETS_ACCEPTES.match(trait["tirets"])) and bool(trait["nom"])
    )


# functools.cache : le fichier n'est lu qu'une fois, puis gardé en mémoire.
@functools.cache
def charger_modes(chemin=FICHIER_MODES):
    """Renvoie tous les modes du fichier, actifs ou non, dans l'ordre d'affichage."""
    with open(chemin, encoding="utf-8") as fichier:
        liste = json.load(fichier)["modes"]
    identifiants = [mode.get("id") for mode in liste]
    for mode in liste:
        manquants = [champ for champ in CHAMPS if champ not in mode]
        if manquants:
            raise ValueError(f"modes.json : le mode « {mode.get('id')} » n'a pas de champ {', '.join(manquants)}.")
        if identifiants.count(mode["id"]) > 1:
            raise ValueError(f"modes.json : l'identifiant « {mode['id']} » est écrit deux fois.")
        if not PICTOGRAMME_ACCEPTE.match(mode["pictogramme"]):
            raise ValueError(f"modes.json : le pictogramme du mode « {mode['id']} » contient autre chose que des formes simples.")
        if not _trait_correct(mode["trait"]):
            raise ValueError(f"modes.json : le trait du mode « {mode['id']} » doit avoir une couleur « #RRGGBB », des tirets en pixels et un nom.")
    # Sur la carte, la couleur ne doit jamais être seule à distinguer deux modes.
    tirets = [mode["trait"]["tirets"] for mode in liste]
    if len(set(tirets)) < len(tirets):
        raise ValueError("modes.json : deux modes ont le même dessin de trait (« tirets »).")
    return sorted(liste, key=lambda mode: mode["ordre"])


def modes_actifs():
    """Les modes proposés par le site, dans l'ordre d'affichage (une copie : on peut la modifier)."""
    return [dict(mode) for mode in charger_modes() if mode["actif"]]


def identifiants_actifs():
    """Les identifiants des modes actifs, dans l'ordre d'affichage : ["train", "bus", "voiture", "avion"]."""
    return [mode["id"] for mode in charger_modes() if mode["actif"]]


def _trouver(identifiant):
    for mode in charger_modes():
        if mode["id"] == identifiant:
            return mode
    raise ValueError(f"Mode inconnu : « {identifiant} » (il n'est pas dans modes.json).")


def nom(identifiant):
    """Nom affiché : « bus » -> « Car »."""
    return _trouver(identifiant)["nom"]


def article(identifiant):
    """Nom dans une phrase, avec son article : « bus » -> « le car »."""
    return _trouver(identifiant)["article"]


def verifier(modes_avec_recherche, modes_avec_facteur, modes_avec_prix):
    """Lève ValueError si un mode actif n'a pas tout ce qu'il lui faut pour être comparé.

    modes_avec_recherche  identifiants des modes que comparateur.py sait chercher
    modes_avec_facteur    identifiants présents dans facteurs_emission.json
    modes_avec_prix       identifiants présents dans bareme_prix.json
    """
    for identifiant in identifiants_actifs():
        manques = []
        if identifiant not in modes_avec_recherche:
            manques.append("une fonction de recherche dans comparateur.py")
        if identifiant not in modes_avec_facteur:
            manques.append("un facteur d'émission dans facteurs_emission.json")
        if identifiant not in modes_avec_prix:
            manques.append("un barème de prix dans bareme_prix.json")
        if manques:
            raise ValueError(f"Le mode « {identifiant} » est actif dans modes.json, mais il lui manque : {' ; '.join(manques)}.")
