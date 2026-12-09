"""Fabrique le fond de la carte : les contours des pays, allégés, dans frontend/donnees/.

Le navigateur ne doit contacter aucun autre site que le nôtre : pas de « tuiles » de
carte chargées ailleurs. Le fond est donc un simple fichier du site, avec les contours
des pays et des côtes.

Source : Natural Earth, « Admin 0 – Countries » à l'échelle 1:50 000 000. Données du
domaine public ; l'attribution n'est pas obligatoire (conditions lues le 2026-12-09 sur
naturalearthdata.com/about/terms-of-use), le site l'affiche quand même.

Pour refaire le fichier :
1. télécharger
   https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson
2. lancer, depuis la racine du projet :
       python scripts/preparer_fond_de_carte.py chemin/vers/ne_50m_admin_0_countries.geojson

Ce que fait le script (réglages dans backend/donnees/carte.json, « fond ») :
- garde pour chaque pays son nom en français et son contour, rien d'autre ;
- retire les îles minuscules (surface inférieure à « surface_min_degres_carres ») ;
- simplifie chaque contour (« tolerance_degres » : 0,05° font environ 5 km) ;
- arrondit les coordonnées (« decimales » : 2 décimales font environ 1 km).

Limites : chaque pays est simplifié à part, donc deux pays voisins n'ont plus tout à
fait la même frontière (écart de quelques kilomètres, invisible à l'échelle d'un
voyage). Les frontières sont celles de Natural Earth (situation « de fait ») : le
site ne prend pas position sur les frontières contestées.
"""

import json
import sys
from datetime import date
from pathlib import Path

RACINE = Path(__file__).parent.parent
sys.path.insert(0, str(RACINE))

from backend import geometrie  # noqa: E402

SORTIE = RACINE / "frontend" / "donnees" / "fond_de_carte.json"


def surface(anneau):
    """Surface d'un contour fermé, en degrés carrés (formule du lacet)."""
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(anneau, anneau[1:]))) / 2


def alleger_pays(pays, reglages):
    """Renvoie le pays réduit à son nom et à ses contours allégés, ou None s'il ne reste rien."""
    geometrie_du_pays = pays["geometry"]
    polygones = geometrie_du_pays["coordinates"] if geometrie_du_pays["type"] == "MultiPolygon" else [geometrie_du_pays["coordinates"]]
    gardes = []
    for polygone in polygones:
        exterieur = polygone[0]  # les « trous » (lacs, enclaves) ne sont pas gardés
        if surface(exterieur) < reglages["surface_min_degres_carres"]:
            continue
        simple = geometrie.simplifier(exterieur, reglages["tolerance_degres"], en_degres=True)
        simple = [[round(point[0], reglages["decimales"]), round(point[1], reglages["decimales"])] for point in simple]
        if len(simple) >= 4:  # un triangle fermé au minimum
            gardes.append([simple])
    if not gardes:
        return None
    proprietes = pays["properties"]
    return {
        "type": "Feature",
        "properties": {"nom": proprietes.get("NAME_FR") or proprietes["NAME"]},
        "geometry": {"type": "MultiPolygon", "coordinates": gardes},
    }


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    reglages = geometrie.charger_reglages()["fond"]
    source = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    pays = [allege for allege in (alleger_pays(pays, reglages) for pays in source["features"]) if allege]
    fond = {
        "type": "FeatureCollection",
        "source": "Natural Earth (naturalearthdata.com), domaine public",
        "prepare_le": date.today().isoformat(),
        "prepare_par": "scripts/preparer_fond_de_carte.py",
        "features": pays,
    }
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    # Sans espaces : le fichier est téléchargé par le navigateur, chaque octet compte.
    SORTIE.write_text(json.dumps(fond, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    points = sum(len(polygone[0]) for un_pays in pays for polygone in un_pays["geometry"]["coordinates"])
    print(f"{len(pays)} pays sur {len(source['features'])}, {points} points, {SORTIE.stat().st_size} octets : {SORTIE.relative_to(RACINE)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
