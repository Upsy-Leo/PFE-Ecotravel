"""Réduit les fichiers d'OurAirports aux aéroports utiles au comparateur.

Le fichier complet (13 Mo, 80 000 lignes) contient aussi les héliports et les
aérodromes privés. On ne garde que les grands et moyens aéroports qui ont des
vols réguliers et un code IATA, et seulement les colonnes dont on se sert.

On y ajoute la longueur de la plus longue piste ouverte de chaque aéroport
(colonne « piste_max_m », en mètres), tirée du fichier runways.csv. Elle sert
d'indice pour reconnaître l'aéroport principal d'une ville (voir aeroports.py) :
OurAirports ne donne pas le nombre de passagers.

Pour mettre à jour backend/donnees/aeroports.csv :
1. télécharger https://davidmegginson.github.io/ourairports-data/airports.csv
           et https://davidmegginson.github.io/ourairports-data/runways.csv
2. lancer, depuis la racine du projet :
       python scripts/preparer_aeroports.py chemin/vers/airports.csv chemin/vers/runways.csv
"""

import csv
import sys
from pathlib import Path

SORTIE = Path(__file__).parent.parent / "backend" / "donnees" / "aeroports.csv"
COLONNES = ["iata_code", "name", "municipality", "iso_country", "type", "latitude_deg", "longitude_deg"]
METRES_PAR_PIED = 0.3048


def lire_pistes(chemin):
    """Renvoie {identifiant de l'aéroport: longueur en mètres de sa plus longue piste ouverte}."""
    pistes = {}
    with open(chemin, encoding="utf-8-sig", newline="") as entree:
        for ligne in csv.DictReader(entree):
            if ligne["closed"] == "1" or not ligne["length_ft"]:
                continue
            longueur_m = round(float(ligne["length_ft"]) * METRES_PAR_PIED)
            pistes[ligne["airport_ident"]] = max(pistes.get(ligne["airport_ident"], 0), longueur_m)
    return pistes


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 1
    pistes = lire_pistes(sys.argv[2])
    with open(sys.argv[1], encoding="utf-8-sig", newline="") as entree:
        gardes = [
            # Piste inconnue : colonne vide.
            {**{colonne: ligne[colonne] for colonne in COLONNES}, "piste_max_m": pistes.get(ligne["ident"], "")}
            for ligne in csv.DictReader(entree)
            if ligne["type"] in ("large_airport", "medium_airport")
            and ligne["scheduled_service"] == "yes"
            and ligne["iata_code"]
        ]
    gardes.sort(key=lambda ligne: ligne["iata_code"])
    with open(SORTIE, "w", encoding="utf-8", newline="") as sortie:
        ecrivain = csv.DictWriter(sortie, fieldnames=COLONNES + ["piste_max_m"])
        ecrivain.writeheader()
        ecrivain.writerows(gardes)
    sans_piste = sum(1 for ligne in gardes if ligne["piste_max_m"] == "")
    print(f"{len(gardes)} aéroports écrits dans {SORTIE} ({sans_piste} sans longueur de piste)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
