"""Relève les trajets de référence, tous modes, et réécrit trajets_reference.json.

    python scripts/relever_trajets_reference.py            # relève et réécrit le fichier
    python scripts/relever_trajets_reference.py --essai    # relève et affiche, sans écrire
    python scripts/relever_trajets_reference.py --date 2027-01-12

À quoi ça sert : le test backend/tests/test_trajets_reference.py rejoue ces trajets sans
Internet et vérifie que le site redonne les mêmes résultats. Ce script fabrique les
valeurs attendues, en interrogeant les sources en réel (clés du fichier .env).

Pour chaque trajet de la partie « tous_modes » du fichier, il enregistre :
- « releve »  : ce que les sources ont répondu (distance et durée en voiture, durée en
                train et en car ; null si la source dit qu'il n'y a pas de trajet) ;
- « attendu » : ce que le site en déduit pour chaque mode proposé (distance, durée,
                prix, CO2, niveau) ;
- « ordre_co2 » : les modes, du moins au plus émetteur.

À relancer quand l'équipe change un facteur, un barème ou un réglage de methode.json :
le test échoue alors, et c'est voulu. Avant d'écrire, comparer avec --essai.

Si une source est en panne, le script s'arrête sans rien écrire : une estimation de
repli ne doit jamais devenir une valeur de référence.
"""

import json
import sys
from datetime import date as Date, timedelta
from pathlib import Path

RACINE = Path(__file__).parent.parent
sys.path.insert(0, str(RACINE))

from backend.comparateur import comparer  # noqa: E402
from backend.serveur import lire_env  # noqa: E402

FICHIER = RACINE / "backend" / "donnees" / "trajets_reference.json"
# Pour chaque mode, la valeur qui vient d'une source en direct.
VALEUR_RELEVEE = {"voiture": "distance", "train": "duree", "bus": "duree"}


def relever(trajet, date, cles):
    """Interroge les sources pour un trajet. Renvoie (releve, attendu, ordre_co2)."""
    depart, arrivee = trajet["depart"], trajet["arrivee"]
    resultat = comparer(
        depart["nom"], arrivee["nom"], date, cles,
        point_depart=f"{depart['lon']},{depart['lat']}", point_arrivee=f"{arrivee['lon']},{arrivee['lat']}",
    )
    options = {option["mode"]: option for option in resultat["options"]}

    releve = {}
    for mode, valeur in VALEUR_RELEVEE.items():
        option = options.get(mode)
        if option is None:
            releve[mode] = None  # la source a répondu : pas de trajet
            continue
        if "Barème" in option["source"][valeur]:
            raise SystemExit(f"{trajet['nom']} : la source du mode « {mode} » est en panne. Rien n'est écrit.")
        releve[mode] = {"duree_min": round(option["duree_min"], 1)}
        if mode == "voiture":
            releve[mode]["distance_km"] = round(option["distance_km"], 1)

    attendu = {
        mode: {
            "distance_km": round(option["distance_km"], 1),
            "duree_min": round(option["duree_min"]),
            "prix_min": option["prix_min"],
            "prix_max": option["prix_max"],
            "co2_kg": round(option["co2_kg"], 2),
            "niveau": option["niveau"],
        }
        for mode, option in options.items()
    }
    ordre = sorted(options, key=lambda mode: options[mode]["co2_kg"])
    return releve, attendu, ordre


def main():
    arguments = sys.argv[1:]
    essai = "--essai" in arguments
    # Par défaut : dans une semaine (Transitous ne connaît que les horaires des semaines à venir).
    date = (Date.today() + timedelta(days=7)).isoformat()
    if "--date" in arguments:
        date = arguments[arguments.index("--date") + 1]

    cles = lire_env()
    contenu = json.loads(FICHIER.read_text(encoding="utf-8"))
    reference = contenu["tous_modes"]
    for trajet in reference["trajets"]:
        trajet["releve"], trajet["attendu"], trajet["ordre_co2"] = relever(trajet, date, cles)
        print(f"{trajet['nom']} ({trajet['categorie']})")
        for mode, valeurs in trajet["attendu"].items():
            print(f"  {mode:8} {valeurs['distance_km']:8.0f} km {valeurs['duree_min']:6d} min "
                  f"{valeurs['co2_kg']:9.1f} kg  niveau {valeurs['niveau']}")
        absents = [mode for mode in ("avion", "train", "bus", "voiture") if mode not in trajet["attendu"]]
        if absents:
            print(f"  sans option : {', '.join(absents)}")

    reference["releve_le"] = Date.today().isoformat()
    reference["date_du_voyage"] = date
    if essai:
        print("Essai : le fichier n'a pas été modifié.")
        return
    FICHIER.write_text(json.dumps(contenu, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(reference['trajets'])} trajets relevés, fichier réécrit : {FICHIER.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
