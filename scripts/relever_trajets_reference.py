"""Relève les trajets de référence, tous modes, et réécrit trajets_reference.json.

    python scripts/relever_trajets_reference.py            # relève et réécrit le fichier
    python scripts/relever_trajets_reference.py --essai    # relève et affiche, sans écrire
    python scripts/relever_trajets_reference.py --date 2027-01-12

À quoi ça sert : le test backend/tests/test_trajets_reference.py rejoue ces trajets sans
Internet et vérifie que le site redonne les mêmes résultats. Ce script fabrique les
valeurs attendues, en interrogeant les sources en réel (clés du fichier .env).

Pour chaque trajet de la partie « tous_modes » du fichier, il enregistre :
- « releve »  : ce que les sources ont répondu (distance et durée en voiture, durée en
                train et en car ; null si la source dit qu'il n'y a pas de trajet).
                Marche et vélo : distance, durée et kilomètres de ferry ; le mode est absent
                du relevé quand la source n'est pas interrogée (au-delà du plafond du mode) ;
                Pour l'avion : les paires d'aéroports que le Travel Impact Model connaît,
                avec sa valeur en grammes, et le temps de trajet entre chaque ville et
                l'aéroport de la paire de calcul ;
                Pour une date au-delà de l'horizon de Transitous (« jours_avant_le_depart »
                du trajet) : la durée au jour demandé et celle de la date de référence ;
- « attendu » : ce que le site en déduit pour chaque mode proposé (distance, durée,
                prix, CO2, niveau, aéroports de la paire de calcul, début des remarques) ;
- « sans_option » : pour chaque mode non proposé, la raison affichée ;
- « ordre_co2 » : les modes, du moins au plus émetteur.

À relancer quand l'équipe change un facteur, un barème ou un réglage de methode.json :
le test échoue alors, et c'est voulu. Avant d'écrire, comparer avec --essai.

Si une source est en panne, le script s'arrête sans rien écrire : une estimation de
repli ne doit jamais devenir une valeur de référence.
"""

import json
import re
import sys
import time
from datetime import date as Date, timedelta
from pathlib import Path

RACINE = Path(__file__).parent.parent
sys.path.insert(0, str(RACINE))

from backend import modes  # noqa: E402
from backend.adaptateurs import aeroports, commun, ors, tim, transitous  # noqa: E402
from backend.comparateur import comparer  # noqa: E402
from backend.serveur import lire_env  # noqa: E402

# Voyage une semaine après le relevé, sauf si le trajet dit autre chose (« jours_avant_le_depart »).
JOURS_PAR_DEFAUT = 7


def debut_de_remarque(remarque):
    """Le début d'une remarque, jusqu'au premier « : » ou « . » : « Vol direct non vérifié »."""
    return re.split(r"[:.]", remarque)[0].strip()


FICHIER = RACINE / "backend" / "donnees" / "trajets_reference.json"
# Pour chaque mode, la valeur qui vient d'une source en direct.
VALEUR_RELEVEE = {"voiture": "distance", "train": "duree", "bus": "duree"}


def relever_avion(trajet, option, cles):
    """Ce que les sources ont répondu pour l'avion : vols connus et temps vers l'aéroport.

    On interroge le Travel Impact Model sur toutes les paires d'aéroports proches des deux
    villes (le site vient de le faire : presque tout sort du cache).
    """
    a = [trajet["depart"]["lon"], trajet["depart"]["lat"]]
    b = [trajet["arrivee"]["lon"], trajet["arrivee"]["lat"]]
    paires = [
        (origine["iata"], destination["iata"])
        for origine in aeroports.aeroports_proches(a) for destination in aeroports.aeroports_proches(b)
        if origine["iata"] != destination["iata"]
    ]
    connus = {}
    if paires:
        for (origine, destination), (etat, grammes, _) in tim.emissions_des_paires(paires, cles.get("TIM_API_Key", "")).items():
            if etat == "panne":
                raise SystemExit(f"{trajet['nom']} : le Travel Impact Model est en panne. Rien n'est écrit.")
            if etat == "connu":
                connus[f"{origine}-{destination}"] = grammes
    releve = {"vols_connus_g": connus, "acces_min": None}
    if option is not None:
        # Les deux aéroports de la paire de calcul : ce sont eux qui portent le temps d'accès.
        depart, arrivee = (
            next(aeroport for aeroport in option["aeroports"][cote] if aeroport["de_calcul"]) for cote in ("depart", "arrivee")
        )
        # null : OpenRouteService n'a pas trouvé de route jusqu'à cet aéroport, le forfait le remplace.
        releve["acces_min"] = {
            cote: None if aeroport["acces_min"] is None else round(aeroport["acces_min"], 1)
            for cote, aeroport in (("depart", depart), ("arrivee", arrivee))
        }
        for cote, minutes in releve["acces_min"].items():
            if minutes is None:
                print(f"  ATTENTION, {trajet['nom']} : pas de temps de trajet pour l'aéroport côté {cote} (forfait utilisé). "
                      "Vérifier que ce n'est pas une panne d'OpenRouteService.")
    return releve


def relever_marche_et_velo(trajet, a, b, cles):
    """Ce qu'OpenRouteService a répondu à pied et à vélo (le site vient de le demander : c'est en cache).

    Un mode au-delà de son plafond n'est pas interrogé : il n'apparaît pas dans le relevé.
    null : la source dit qu'il n'y a pas d'itinéraire.
    """
    releve = {}
    for mode, reglage in ors.charger_reglages()["marche_et_velo"].items():
        if not isinstance(reglage, dict) or commun.distance_vol_oiseau_km(a, b) > reglage["plafond_vol_oiseau_km"]:
            continue  # une note du fichier, ou un trajet trop long pour ce mode
        donnees, _ = ors._demander_itineraire(
            a, b, cles["ORS_API_Key"], ors.cle_cache_itineraire(mode, a, b), profil=reglage["profil"], prioritaire=False, avec_trace=True
        )
        if donnees is None:
            raise SystemExit(f"{trajet['nom']} : OpenRouteService est en panne ({mode}). Rien n'est écrit.")
        releve[mode] = None
        if donnees.get("route", True):
            releve[mode] = {cle: round(donnees[cle], 1) for cle in ("duree_min", "distance_km", "ferry_km")}
    return releve


def attendre_la_limite_par_minute():
    """Attend, s'il le faut, que le serveur puisse de nouveau demander des itinéraires.

    Un trajet demande jusqu'à 4 itinéraires à OpenRouteService, et le site s'interdit d'en
    envoyer trop par minute (voir ors._prendre_un_tour) : sans cette pause, la marche et le
    vélo des derniers trajets passeraient au barème.
    """
    limite = ors.charger_reglages()["limite"]
    plafond = limite["itineraires_par_minute_max"] - limite["reserve_pour_voiture_et_aeroports"] - 4
    while ors.itineraires_de_la_derniere_minute() > plafond:
        time.sleep(5)


def relever(trajet, date, cles):
    """Interroge les sources pour un trajet. Renvoie (releve, attendu, ordre_co2)."""
    depart, arrivee = trajet["depart"], trajet["arrivee"]
    resultat = comparer(
        depart["nom"], arrivee["nom"], date, cles,
        point_depart=f"{depart['lon']},{depart['lat']}", point_arrivee=f"{arrivee['lon']},{arrivee['lat']}",
    )
    options = {option["mode"]: option for option in resultat["options"]}

    a, b = [depart["lon"], depart["lat"]], [arrivee["lon"], arrivee["lat"]]
    reglages = transitous.charger_reglages()
    date_de_reference = transitous.date_de_reference(date, reglages)

    releve = {}
    for mode, valeur in VALEUR_RELEVEE.items():
        option = options.get(mode)
        if mode != "voiture" and date_de_reference:
            # Date au-delà de l'horizon : on garde ce que Transitous a répondu pour le jour
            # demandé et pour la date de référence (le site vient de le demander : c'est en cache).
            durees = {}
            for nom, jour in (("au_jour_demande", date), ("a_la_date_de_reference", date_de_reference)):
                donnees, _, _ = transitous._interroger(mode, a, b, cles.get("TRANSITOUS_CONTACT"), jour, reglages)
                if donnees is None:
                    raise SystemExit(f"{trajet['nom']} : Transitous est en panne ({mode}, {jour}). Rien n'est écrit.")
                durees[nom] = None if donnees["duree_min"] is None else {
                    "duree_min": round(donnees["duree_min"], 1), "distance_km": donnees.get("distance_mesuree_km"),
                }
            releve[mode] = durees
            continue
        if option is None or any("grille SNCF" in remarque for remarque in option["remarques"]):
            releve[mode] = None  # la source a répondu : pas de trajet (la grille SNCF peut le proposer quand même)
            continue
        if "Barème" in option["source"][valeur]:
            raise SystemExit(f"{trajet['nom']} : la source du mode « {mode} » est en panne. Rien n'est écrit.")
        releve[mode] = {"duree_min": round(option["duree_min"], 1)}
        # Voiture : distance de l'itinéraire. Train et car : longueur du tracé de Transitous,
        # ou None quand il n'a pas donné de tracé utilisable (la distance vient alors du barème).
        mesuree = mode == "voiture" or option["source"]["distance"].startswith("Transitous")
        releve[mode]["distance_km"] = round(option["distance_km"], 1) if mesuree else None

    releve.update(relever_marche_et_velo(trajet, a, b, cles))
    releve["avion"] = relever_avion(trajet, options.get("avion"), cles)

    attendu = {
        mode: {
            "distance_km": round(option["distance_km"], 1),
            "duree_min": round(option["duree_min"]),
            "prix_min": option["prix_min"],
            "prix_max": option["prix_max"],
            "co2_kg": round(option["co2_kg"], 2),
            "niveau": option["niveau"],
            "remarques": [debut_de_remarque(remarque) for remarque in option["remarques"]],
        }
        for mode, option in options.items()
    }
    for mode, option in options.items():
        if option["effort"] and option["effort"]["jours"]:
            attendu[mode]["jours_d_etape"] = option["effort"]["jours"]
    if "avion" in options:
        attendu["avion"]["aeroports"] = "-".join(options["avion"]["aeroports"]["paire_de_calcul"])
    ordre = sorted(options, key=lambda mode: options[mode]["co2_kg"])
    return releve, attendu, ordre, resultat["sans_option"]


def main():
    arguments = sys.argv[1:]
    essai = "--essai" in arguments
    # Par défaut : dans une semaine (Transitous ne connaît que les horaires des semaines à venir).
    depart_du_releve = Date.today()
    if "--date" in arguments:  # jour du voyage pour les trajets « dans une semaine »
        depart_du_releve = Date.fromisoformat(arguments[arguments.index("--date") + 1]) - timedelta(days=JOURS_PAR_DEFAUT)

    cles = lire_env()
    contenu = json.loads(FICHIER.read_text(encoding="utf-8"))
    reference = contenu["tous_modes"]
    for trajet in reference["trajets"]:
        date = (depart_du_releve + timedelta(days=trajet.get("jours_avant_le_depart", JOURS_PAR_DEFAUT))).isoformat()
        trajet["date"] = date
        attendre_la_limite_par_minute()
        trajet["releve"], trajet["attendu"], trajet["ordre_co2"], trajet["sans_option"] = relever(trajet, date, cles)
        print(f"{trajet['nom']} ({trajet['categorie']}, voyage le {date})")
        for mode, valeurs in trajet["attendu"].items():
            print(f"  {mode:8} {valeurs['distance_km']:8.0f} km {valeurs['duree_min']:6d} min "
                  f"{valeurs['co2_kg']:9.1f} kg  niveau {valeurs['niveau']}"
                  + (f"  {valeurs['jours_d_etape']} jours d'étape" if "jours_d_etape" in valeurs else "")
                  + (f"  {valeurs['aeroports']}" if "aeroports" in valeurs else ""))
        absents = [mode for mode in modes.identifiants_actifs() if mode not in trajet["attendu"]]
        for mode in absents:
            print(f"  sans {mode} : {trajet['sans_option'].get(mode)}")
        for mode, valeurs in trajet["attendu"].items():
            if valeurs["remarques"]:
                print(f"  remarques {mode} : {valeurs['remarques']}")

    reference["releve_le"] = Date.today().isoformat()
    reference["date_du_voyage"] = (depart_du_releve + timedelta(days=JOURS_PAR_DEFAUT)).isoformat()
    if essai:
        print("Essai : le fichier n'a pas été modifié.")
        return
    FICHIER.write_text(json.dumps(contenu, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(reference['trajets'])} trajets relevés, fichier réécrit : {FICHIER.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
