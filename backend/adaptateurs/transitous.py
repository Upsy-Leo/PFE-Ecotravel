"""Adaptateur Transitous (API MOTIS) : durée en train et en bus longue distance.

    from backend.adaptateurs import transitous

    recherche = transitous.chercher("train", [2.3522, 48.8566], [4.8357, 45.7640], contact, "2026-12-16")
    recherche.option       # l'Option, ou None s'il n'y en a pas
    recherche.situation    # ce qui s'est passé (voir ci-dessous)
    recherche.message      # la raison à afficher quand il n'y a pas d'option

Transitous est gratuit pour un usage non commercial, à condition de s'identifier :
« contact » (une adresse de l'équipe) est envoyé dans l'en-tête User-Agent.
Sans contact, l'adaptateur n'interroge pas Transitous.

Quatre situations, que le site ne doit pas confondre :

- TROUVE                un trajet existe le jour demandé ;
- HORAIRES_NON_PUBLIES  le jour demandé est trop lointain : Transitous ne connaît pas
                        encore ses horaires, ou seulement une partie (constaté le
                        2026-12-09 : à J+30, Paris-Lyon ressort en 2 h 51 au lieu de 2 h 21,
                        les TGV manquent). On regarde alors aussi le même jour de la
                        semaine, à une date plus proche, et on garde sa durée si le jour
                        demandé ne donne rien ou donne nettement plus lent ;
- AUCUN_TRAJET          les horaires du jour sont connus et aucun trajet n'existe ;
- PANNE                 Transitous ne répond pas : durée estimée par barème, et on le dit.

Durée retenue : le trajet le plus rapide, de porte à porte, parmi les départs de la
journée. C'est une durée typique, pas un horaire.

Les réglages (horizon, fenêtre de recherche, trajet d'approche, part du mode) sont dans
donnees/disponibilites.json : ce sont des conventions du projet. Paramètres de l'API vérifiés le
2026-12-09 dans sa description officielle (openapi.yaml du projet MOTIS, version v6).

Transitous ne donne pas la distance des trajets : elle est estimée avec le
barème (vol d'oiseau × coefficient de détour).
"""

import json
import threading
import time
import urllib.parse
from dataclasses import dataclass
from datetime import date as Date
from datetime import datetime, timedelta

from backend import geometrie, modes
from backend.adaptateurs import commun
from backend.modeles import Option

URL = "https://api.transitous.org/api/v6/plan"
FICHIER_REGLAGES = commun.DOSSIER_BACKEND / "donnees" / "disponibilites.json"

# « demandes » : modes envoyés à Transitous. Pour rejoindre la gare, on autorise le
# métro (SUBWAY), le RER (SUBURBAN), le tram et le bus de ville.
# « principaux » : les modes qui font qu'un itinéraire est « un train » ou « un car ».
MODES = {
    "train": {
        "demandes": "RAIL,SUBWAY,SUBURBAN,TRAM,BUS",
        "principaux": {"HIGHSPEED_RAIL", "LONG_DISTANCE", "NIGHT_RAIL", "REGIONAL_RAIL", "REGIONAL_FAST_RAIL"},
    },
    "bus": {
        "demandes": "COACH,BUS,TRAM,SUBWAY,SUBURBAN",
        "principaux": {"COACH"},
    },
}


def _nom(mode):
    """Nom du mode dans les messages, lu dans la liste centrale : « bus » -> « car »."""
    return modes.nom(mode).lower()


ARRETS = {"train": "gare", "bus": "arrêt"}

# Les situations possibles d'une recherche.
TROUVE = "trouve"
HORAIRES_NON_PUBLIES = "horaires_non_publies"
AUCUN_TRAJET = "aucun_trajet"
PANNE = "panne"

SOURCE_DISTANCE = "Barème (estimation) : vol d'oiseau × coefficient de détour"
# Depuis le 9 décembre 2026 (décision de l'équipe) : quand Transitous donne le tracé du train
# ou du car, sa longueur sert de distance à la place du barème.
SOURCE_DISTANCE_MESUREE = "Transitous, longueur du tracé"
# Au-delà de cet écart entre le centre de la ville et le bout du tracé, on ajoute un trait droit.
TROU_MAX_KM = 0.05
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


@dataclass
class Recherche:
    """Résultat d'une recherche : l'option (ou None), la situation, et la raison s'il n'y a pas d'option."""

    option: Option | None
    situation: str
    message: str | None = None


def charger_reglages(chemin=FICHIER_REGLAGES):
    """Lit les réglages de Transitous (donnees/disponibilites.json, conventions du projet)."""
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)["transitous"]


# Transitous refuse les demandes trop nombreuses en même temps (constaté le 2026-12-10 :
# la quatrième demande simultanée reçoit « 429 Too Many Requests »). Tout le serveur
# passe donc par ce guichet, qui n'en laisse partir que quelques-unes à la fois.
_GUICHET = threading.BoundedSemaphore(charger_reglages()["appels_simultanes_max"])
CODE_TROP_DE_DEMANDES = 429


def _appeler(url, entetes, attente_s):
    """Appelle Transitous en passant par le guichet. Après un refus 429, attend et réessaie une fois."""
    with _GUICHET:
        try:
            return commun.appeler_json(url, entetes=entetes)
        except commun.ErreurSource as erreur:
            if erreur.code != CODE_TROP_DE_DEMANDES:
                raise
            time.sleep(attente_s)
            return commun.appeler_json(url, entetes=entetes)


def aujourdhui():
    """Date du jour. Dans une fonction à part pour que les tests puissent la fixer."""
    return Date.today()


def ecrire_jour(date):
    """« 2027-01-01 » -> « 1er janvier 2027 »."""
    jour = Date.fromisoformat(date)
    return f"{'1er' if jour.day == 1 else jour.day} {MOIS[jour.month - 1]} {jour.year}"


def date_de_reference(date, reglages=None, jour_actuel=None):
    """Si « date » est au-delà de l'horizon de Transitous, renvoie la date à regarder à sa place.

    C'est le même jour de la semaine (un vendredi pour un vendredi), le plus lointain
    possible tout en restant à « marge_jours » de la fin de l'horizon.
    Un jour férié a des horaires réduits : s'il tombe sur cette date, on recule encore
    d'une semaine, tant qu'il reste une date à venir (liste « jours_feries » des réglages).
    Renvoie None si « date » est dans l'horizon : il n'y a rien à remplacer.
    """
    reglages = reglages or charger_reglages()
    jour_actuel = jour_actuel or aujourdhui()
    jour = Date.fromisoformat(date)
    if (jour - jour_actuel).days <= reglages["horizon_jours"]:
        return None
    limite = jour_actuel + timedelta(days=reglages["horizon_jours"] - reglages["marge_jours"])
    # On recule de semaine en semaine : (écart en jours) arrondi à la semaine supérieure.
    semaines = -(-(jour - limite).days // 7)
    premiere = jour - timedelta(weeks=semaines)
    feries = set(reglages.get("jours_feries", []))
    candidate = premiere
    while candidate > jour_actuel:
        if candidate.isoformat() not in feries:
            return candidate.isoformat()
        candidate -= timedelta(weeks=1)
    # Toutes les dates possibles sont fériées : on garde la première, faute de mieux.
    return premiere.isoformat()


def option_train(depart, arrivee, contact, date=None):
    """Option « train » entre deux points [longitude, latitude]. None s'il n'y a pas de train.

    « date » est le jour du voyage, au format « 2026-12-01 ». Sans date : demain.
    """
    return chercher("train", depart, arrivee, contact, date).option


def option_bus(depart, arrivee, contact, date=None):
    """Option « bus » (car longue distance) entre deux points. None s'il n'y a pas de car."""
    return chercher("bus", depart, arrivee, contact, date).option


def option_par_bareme(mode, depart, arrivee, source_duree):
    """Option dont la distance ET la durée viennent du barème (aucun horaire disponible)."""
    distance_km = commun.estimer_distance_km(mode, depart, arrivee)
    duree_min = commun.estimer_duree_min(mode, distance_km)
    return commun.construire_option(mode, distance_km, duree_min, SOURCE_DISTANCE, source_duree)


def _part_du_mode(itineraire, principaux):
    """Part du temps passé dans des véhicules qui l'est dans le mode cherché (entre 0 et 1).

    La marche et les attentes ne comptent pas. Renvoie None si les durées des étapes
    ne sont pas connues.
    """
    etapes = [etape for etape in itineraire["legs"] if etape["mode"] != "WALK"]
    total = sum(etape.get("duration") or 0 for etape in etapes)
    if not total:
        return None
    return sum(etape.get("duration") or 0 for etape in etapes if etape["mode"] in principaux) / total


def _fenetre(date, reglages):
    """Début et fin de la journée de recherche, en temps universel."""
    debut = datetime.fromisoformat(f"{date}T{reglages['debut_de_journee_utc']}:00+00:00")
    return debut, debut + timedelta(hours=reglages["fenetre_heures"])


def _part_le_bon_jour(etape, debut, fin):
    """Dit si une étape part bien dans la journée demandée. Sans heure connue, on l'accepte."""
    heure = etape.get("startTime")
    if not heure:
        return True
    return debut <= datetime.fromisoformat(heure.replace("Z", "+00:00")) < fin


def _points_d_une_etape(etape):
    """Points du tracé d'une étape d'un itinéraire ([] si la réponse n'en donne pas de lisibles).

    Transitous envoie une « polyligne encodée » et dit lui-même sa précision (champ
    « precision » : 6 pour l'API v2 à v6, 7 pour la v1), différente de celle d'OpenRouteService (5).
    """
    geometrie_de_l_etape = etape.get("legGeometry") or {}
    try:
        return geometrie.decoder_polyligne(geometrie_de_l_etape.get("points") or "", geometrie_de_l_etape["precision"])
    except (KeyError, TypeError, ValueError):
        return []


def _trace_plausible(etape, longueur_km):
    """Dit si le tracé d'une étape en train (ou en car) peut servir à mesurer sa distance.

    Il faut des points, et une longueur au moins égale à la ligne droite entre les deux
    arrêts (à 2 % près) : un tracé plus court que la ligne droite est forcément incomplet.
    """
    if longueur_km <= 0:
        return False
    depart, arrivee = _lire_position(etape.get("from")), _lire_position(etape.get("to"))
    if not depart or not arrivee:
        return True  # rien pour contrôler : on fait confiance au tracé
    ligne_droite = commun.distance_vol_oiseau_km([depart["lon"], depart["lat"]], [arrivee["lon"], arrivee["lat"]])
    return longueur_km >= ligne_droite * 0.98


def _lire_position(lieu):
    """{"nom", "lon", "lat"} d'un arrêt de la réponse, ou None si sa position manque."""
    if not lieu or lieu.get("lon") is None or lieu.get("lat") is None:
        return None
    return {"nom": lieu.get("name"), "lon": round(lieu["lon"], 5), "lat": round(lieu["lat"], 5)}


def _lire_trajet(reponse, mode, date, reglages):
    """Garde, dans la réponse de Transitous, le trajet le plus rapide qui est bien « un train » (ou « un car »).

    Renvoie ce que le site retient de ce trajet, ou {"duree_min": None} s'il n'y en a pas.
    """
    principaux = MODES[mode]["principaux"]
    debut, fin = _fenetre(date, reglages)
    retenus = []
    for itineraire in reponse["itineraries"]:
        etapes_principales = [etape for etape in itineraire["legs"] if etape["mode"] in principaux]
        if not etapes_principales:
            continue
        # Quand il trouve peu de trajets, Transitous en ajoute des jours suivants
        # (constaté le 2026-12-09 : un car parti trois jours après la date demandée).
        if not _part_le_bon_jour(etapes_principales[0], debut, fin):
            continue
        part = _part_du_mode(itineraire, principaux)
        # Un trajet fait surtout en bus avec un petit bout de train n'est pas « un train ».
        if part is not None and part <= reglages["part_minimale_du_mode"]:
            continue
        retenus.append((itineraire["duration"], etapes_principales, itineraire))
    if not retenus:
        return {"duree_min": None}
    duree_s, etapes, itineraire = min(retenus, key=lambda retenu: retenu[0])
    # Temps passé dans d'autres véhicules (métro, bus, RER) avant, entre ou après.
    autres_s = sum(
        etape.get("duration") or 0 for etape in itineraire["legs"] if etape["mode"] != "WALK" and etape["mode"] not in principaux
    )
    # Tracé de tout l'itinéraire, de centre à centre (marche et métro compris), pour la carte.
    points, longueur_mode_km, trace_complet = [], 0.0, True
    for etape in itineraire["legs"]:
        points_de_l_etape = _points_d_une_etape(etape)
        points.extend(points_de_l_etape)
        if etape["mode"] in principaux:
            longueur = geometrie.longueur_km(points_de_l_etape)
            longueur_mode_km += longueur
            trace_complet = trace_complet and _trace_plausible(etape, longueur)
    return {
        "duree_min": duree_s / 60,
        # Tracé simplifié (None si la source n'en donne pas), et deux longueurs mesurées sur
        # le tracé complet, avant simplification : tout l'itinéraire, et la seule partie en
        # train (ou en car). « distance_mesuree_km » est cette seconde longueur quand le tracé
        # de chaque train (ou car) est là et plausible : c'est elle qui sert de distance à
        # l'option. Sinon None, et la distance vient du barème.
        "distance_mesuree_km": round(longueur_mode_km, 1) if trace_complet and longueur_mode_km else None,
        "trace": geometrie.alleger(points) if len(points) >= 2 else None,
        "longueur_trace_km": round(geometrie.longueur_km(points), 1) if points else None,
        "longueur_mode_km": round(longueur_mode_km, 1) if longueur_mode_km else None,
        "position_depart": _lire_position(etapes[0].get("from")),
        "position_arrivee": _lire_position(etapes[-1].get("to")),
        # Première gare où l'on monte dans un train, dernière gare où l'on en descend.
        "depart": (etapes[0].get("from") or {}).get("name"),
        "arrivee": (etapes[-1].get("to") or {}).get("name"),
        # Changements de train (ou de car). Le métro pour rejoindre la gare n'en est pas un.
        "correspondances": len(etapes) - 1,
        "heure_depart": etapes[0].get("startTime"),
        "autres_transports_min": autres_s / 60,
    }


def _interroger(mode, depart, arrivee, contact, date, reglages):
    """Demande à Transitous les trajets d'un jour. Renvoie (donnees, date_du_cache, pannes).

    « donnees » vaut None si ni la source ni le cache ne répondent.
    """

    def appel_direct():
        if not contact:
            raise commun.ErreurSource("Contact manquant : Transitous demande de s'identifier.")
        approche_s = reglages["approche_max_min"] * 60
        parametres = urllib.parse.urlencode({
            # Attention : Transitous attend « latitude,longitude », l'inverse d'OpenRouteService.
            "fromPlace": f"{depart[1]},{depart[0]}",
            "toPlace": f"{arrivee[1]},{arrivee[0]}",
            "time": f"{date}T{reglages['debut_de_journee_utc']}:00Z",
            "searchWindow": reglages["fenetre_heures"] * 3600,
            "transitModes": MODES[mode]["demandes"],
            # Temps maximum pour rejoindre le premier arrêt et quitter le dernier
            # (15 min par défaut : trop peu dans une grande ville).
            "maxPreTransitTime": approche_s,
            "maxPostTransitTime": approche_s,
        })
        reponse = _appeler(
            f"{URL}?{parametres}", {"User-Agent": f"Ecotravel ({contact})"},
            reglages["attente_apres_refus_s"],
        )
        try:
            return _lire_trajet(reponse, mode, date, reglages)
        except (KeyError, TypeError) as erreur:
            raise commun.ErreurSource(f"Réponse inattendue : {str(reponse)[:500]}") from erreur

    # La clé contient la date (les horaires changent d'un jour à l'autre) et les réglages
    # qui changent la réponse : si l'équipe les modifie, l'ancien cache ne sert plus.
    cle_cache = (
        f"transitous:v4:{mode}:{commun.cle_coordonnees(depart)}:{commun.cle_coordonnees(arrivee)}:{date}"
        f":{reglages['debut_de_journee_utc']}+{reglages['fenetre_heures']}h:{reglages['approche_max_min']}min"
        f":{reglages['part_minimale_du_mode']}"  # « v4 » : format des données gardées (tracé et distance mesurée)
    )
    pannes = []
    # Une réponse « rien trouvé » n'est gardée que 24 heures (voir commun.avec_repli) :
    # c'est ce qu'il faut aussi pour une date trop lointaine, dont les horaires peuvent
    # être publiés le lendemain.
    donnees, date_cache = commun.avec_repli(
        cle_cache, appel_direct, est_absence=lambda donnees: donnees["duree_min"] is None, pannes=pannes
    )
    return donnees, date_cache, pannes


def _preferer_la_reference(du_jour, proche, reglages):
    """Faut-il garder la durée de la date de référence plutôt que celle du jour demandé (trop lointain) ?

    Oui si le jour demandé ne donne rien, ou s'il donne un trajet nettement plus lent :
    c'est le signe que ses horaires ne sont publiés qu'en partie.
    """
    if du_jour["duree_min"] is None:
        return True  # rien le jour demandé : la référence, même en panne ou vide, dira pourquoi
    if proche is None or proche["duree_min"] is None:
        return False
    return du_jour["duree_min"] > proche["duree_min"] * (1 + reglages["ecart_des_horaires_partiels"])


def chercher(mode, depart, arrivee, contact, date=None):
    """Cherche l'option « train » ou « bus » entre deux points [longitude, latitude]. Renvoie une Recherche."""
    reglages = charger_reglages()
    if date is None:
        date = (aujourdhui() + timedelta(days=1)).isoformat()

    donnees, date_cache, pannes = _interroger(mode, depart, arrivee, contact, date, reglages)
    date_des_horaires = date
    # Si le jour est trop lointain, les horaires ne sont pas publiés, ou pas tous : on
    # regarde aussi le même jour de la semaine, à une date plus proche.
    reference = date_de_reference(date, reglages) if donnees is not None else None
    if reference:
        proche, date_cache_proche, pannes_proche = _interroger(mode, depart, arrivee, contact, reference, reglages)
        if _preferer_la_reference(donnees, proche, reglages):
            donnees, date_cache, pannes = proche, date_cache_proche, pannes_proche
            date_des_horaires = reference
        else:
            reference = None  # les horaires du jour demandé sont là : rien à signaler

    if donnees is None:
        # Ni source ni cache : la durée aussi vient du barème, et on le dit.
        option = option_par_bareme(mode, depart, arrivee, "Barème (estimation), Transitous indisponible")
        # Le barème ne sait pas si un trajet existe : on le dit sur l'option.
        raison = "n'est pas interrogé (contact manquant dans .env)" if not contact else commun.decrire_panne(pannes[0])
        option.remarques.append(
            f"Précision dégradée : Transitous {raison}. La durée est une estimation par barème, "
            f"et l'existence d'un trajet en {_nom(mode)} n'est pas vérifiée."
        )
        return Recherche(option, PANNE)

    if donnees["duree_min"] is None:
        if reference:
            return Recherche(None, HORAIRES_NON_PUBLIES, (
                f"Horaires pas encore publiés pour le {ecrire_jour(date)}, et aucun trajet en {_nom(mode)} "
                f"trouvé par Transitous le {ecrire_jour(reference)} (même jour de la semaine)."
            ))
        return Recherche(None, AUCUN_TRAJET, f"Aucun trajet en {_nom(mode)} trouvé par Transitous ce jour-là.")

    source_duree = commun.nommer_source("Transitous", date_cache)
    if reference:
        source_duree += f", horaires du {reference} (même jour de la semaine que le {date})"
    # Distance : la longueur du tracé du train (ou du car) quand Transitous la donne, sinon
    # le barème. Le CO2 et, hors grille SNCF, le prix en découlent.
    distance_km = donnees.get("distance_mesuree_km")
    if distance_km:
        source_distance = commun.nommer_source(SOURCE_DISTANCE_MESUREE, date_cache)
    else:
        distance_km, source_distance = commun.estimer_distance_km(mode, depart, arrivee), SOURCE_DISTANCE
    option = commun.construire_option(mode, distance_km, donnees["duree_min"], source_distance, source_duree)
    # Ce que Transitous dit du trajet retenu. Les anciennes entrées du cache n'ont que la durée.
    option.trajet = {
        "depart": donnees.get("depart"),
        "arrivee": donnees.get("arrivee"),
        "correspondances": donnees.get("correspondances"),
        "heure_depart": donnees.get("heure_depart"),
        "autres_transports_min": donnees.get("autres_transports_min"),
        "date_des_horaires": date_des_horaires,
        "arret": ARRETS[mode],
        # Longueur du tracé de Transitous (voir _lire_trajet) : tout
        # l'itinéraire, puis la seule partie en train ou en car.
        "longueur_trace_km": donnees.get("longueur_trace_km"),
        "longueur_mode_km": donnees.get("longueur_mode_km"),
    }
    if donnees.get("trace"):
        # Transitous renvoie parfois la marche vers la gare sans aucun point (constaté le
        # 9 décembre 2026) : le tracé commencerait à la gare. On le rattache alors au centre
        # de la ville par un trait droit, pour qu'il rejoigne l'étape dessinée sur la carte.
        points = list(donnees["trace"])
        for bout, rang in ((depart, 0), (arrivee, len(points))):
            voisin = points[0] if rang == 0 else points[-1]
            if commun.distance_vol_oiseau_km(bout, voisin) > TROU_MAX_KM:
                points.insert(rang, [round(bout[0], 4), round(bout[1], 4)])
        option.trace = commun.trace_itineraire(points, commun.nommer_source("Transitous", date_cache))
    option.positions = [
        {"role": role, "sorte": ARRETS[mode], **position}
        for role, position in (("depart", donnees.get("position_depart")), ("arrivee", donnees.get("position_arrivee")))
        if position
    ]
    if reference:
        option.remarques.append(
            f"Horaires pas encore publiés pour le {ecrire_jour(date)}. "
            f"Durée relevée le {ecrire_jour(reference)}, même jour de la semaine."
        )
        return Recherche(option, HORAIRES_NON_PUBLIES)
    return Recherche(option, TROUVE)
