"""Option « avion », et adaptateur Travel Impact Model (Google).

    from backend.adaptateurs import tim

    option = tim.option_vol("CDG", "BKK", 9450, cle)

Deux estimations du CO2 d'un vol existent, et elles ne donnent pas le même résultat :

- le calcul ADEME du moteur (distance × facteur), comme pour les autres modes ;
- la valeur du Travel Impact Model, méthode « computeTypicalFlightEmissions », qui
  ne demande que les deux aéroports (codes IATA) et renvoie des grammes de CO2e
  par passager.

Laquelle sert à la comparaison est un choix de l'équipe, écrit dans
donnees/methode.json (« co2_avion »). L'autre est jointe à l'option à titre
indicatif (champ « co2_indicatif ») : elle ne sert ni au niveau A-E ni au classement.

Ce que le Travel Impact Model ne dit pas (documentation lue le 2026-11-24) : sa valeur
« typique » couvre les vols directs ET avec escale d'un trajet, et les aéroports voisins
à moins de 150 km. Il répond donc pour Lyon-Bangkok, qui n'a pas de vol direct, et
donne la même valeur pour Orly et Roissy. Une réponse ne prouve pas qu'un vol direct existe.

Quand il répond « No emission estimates were found » pour deux aéroports, cela ne prouve
pas non plus qu'aucun vol ne les relie : le 2026-12-09, il n'avait rien pour Roissy-Brest,
où un vol direct existe. Le comparateur ne s'en sert donc pas pour retirer l'avion, seulement
pour choisir quels aéroports lister (emissions_des_paires) et pour avertir l'utilisateur.

La distance est fournie par l'appelant : le comparateur la calcule à vol d'oiseau
entre les deux aéroports (aeroports.py).
"""

import base64
import urllib.parse

from backend.adaptateurs import aeroports, commun
from backend.modeles import Option
from backend.moteur_co2 import calculer_co2, charger_methode, charger_niveaux, trouver_niveau

URL = "https://travelimpactmodel.googleapis.com/v1/flights:computeTypicalFlightEmissions"

REMARQUE_VOL_DIRECT = (
    "Vol direct non vérifié : le site ne sait pas de quel aéroport partent les vols, ni s'il existe un vol direct "
    "entre ces deux villes. La durée et le prix sont ceux d'un vol direct ; avec une escale, comptez davantage."
)
# Quand, d'un côté, tous les aéroports possibles sont de type « moyen » : peu de lignes, un vol direct est moins probable.
REMARQUE_PEU_DE_LIGNES = (
    "Peu de lignes depuis cet aéroport : vol à vérifier. Le site ne sait pas s'il existe un vol direct "
    "entre ces deux villes. La durée et le prix sont ceux d'un vol direct ; avec une escale, comptez davantage."
)
REMARQUE_ESCALE = (
    "Probablement avec escale : entre les deux aéroports qui servent au calcul, la valeur du Travel Impact Model "
    "est très élevée pour la distance. La durée et le prix affichés, eux, sont ceux d'un vol direct."
)
# Quand le Travel Impact Model n'a aucune estimation. Ce n'est PAS la preuve qu'aucun vol n'existe
# (constat du 2026-12-09 : rien pour Roissy-Brest, alors qu'un vol direct existe).
REMARQUE_SANS_ESTIMATION = (
    "Aucune estimation du Travel Impact Model : vol à vérifier. Le site ne sait pas si un vol relie ces deux villes. "
    "La durée et le prix sont ceux d'un vol direct ; avec une escale, comptez davantage."
)
SANS_ESTIMATION = "Travel Impact Model : aucune estimation pour ces aéroports"
INDISPONIBLE = "Travel Impact Model indisponible"
SOURCE_TIM = "Travel Impact Model (Google), vol typique, classe économique, sans les traînées de condensation"
URL_GOOGLE_FLIGHTS = "https://www.google.com/travel/flights/search"


def lien_google_flights(origines, destinations, date):
    """Adresse d'une recherche Google Flights pré-remplie : aller simple, une personne, classe économique.

    origines, destinations  listes de codes IATA : la recherche porte sur tous ces aéroports à la
                            fois, par exemple ["ORY", "CDG", "BVA"] vers ["JFK", "EWR", "LGA"]

    Le paramètre « tfs » est un petit message binaire (format « protobuf ») écrit en base64 :
    la date, les aéroports de départ, les aéroports d'arrivée, puis trois réglages.
    Ce format n'est PAS documenté par Google : il a été vérifié à la main le 2026-12-09 sur
    trois cas (Paris-New York avec trois aéroports de chaque côté, Paris-Brest, Marseille-Ajaccio :
    la page s'ouvre avec les aéroports et la date remplis) et peut cesser de marcher.
    """

    def champ(numero, contenu):
        if len(contenu) > 127:  # au-delà, la longueur ne tient plus sur un octet
            raise ValueError("Trop d'aéroports pour un lien Google Flights.")
        return bytes([numero << 3 | 2, len(contenu)]) + contenu

    vol = (
        champ(2, date.encode())
        + b"".join(champ(13, champ(2, code.encode())) for code in origines)
        + b"".join(champ(14, champ(2, code.encode())) for code in destinations)
    )
    # 0x40 0x01 : un adulte ; 0x48 0x01 : classe économique ; 0x98 0x01 0x02 : aller simple.
    message = champ(3, vol) + bytes([0x40, 0x01, 0x48, 0x01, 0x98, 0x01, 0x02])
    tfs = base64.urlsafe_b64encode(message).decode().rstrip("=")
    return f"{URL_GOOGLE_FLIGHTS}?tfs={tfs}&hl=fr"


def emissions_des_paires(paires, cle):
    """Interroge le Travel Impact Model pour plusieurs paires d'aéroports, en un seul appel.

    paires  liste de couples de codes IATA : [("ORY", "LYS"), ("CDG", "LYS")]

    Renvoie un dictionnaire {paire: (etat, grammes, source)} où « etat » vaut :
    - "connu"    la source donne une valeur (grammes par passager, classe économique) ;
    - "inconnu"  la source répond qu'elle n'a aucune estimation pour ces deux aéroports ;
    - "panne"    la source ne répond pas, et rien n'est en cache : on ne sait pas.
    Chaque paire a sa propre entrée dans le cache.
    """
    lot = {}  # rempli au premier appel : une seule demande pour toutes les paires absentes du cache

    def interroger_le_lot():
        if "reponse" not in lot and "erreur" not in lot:
            try:
                reponse = commun.appeler_json(
                    f"{URL}?key={urllib.parse.quote(cle)}",
                    corps={"markets": [{"origin": origine, "destination": destination} for origine, destination in paires]},
                )
                vols = reponse["typicalFlightEmissions"]
                if len(vols) != len(paires):
                    raise commun.ErreurSource(f"Réponse inattendue : {str(reponse)[:500]}")
                lot["reponse"] = vols
            except (KeyError, TypeError) as erreur:
                lot["erreur"] = commun.ErreurSource(f"Réponse inattendue : {str(reponse)[:500]}")
                lot["erreur"].__cause__ = erreur
            except commun.ErreurSource as erreur:
                lot["erreur"] = erreur
        if "erreur" in lot:
            raise lot["erreur"]
        return lot["reponse"]

    resultats = {}
    for rang, (origine, destination) in enumerate(paires):

        def appel_direct(rang=rang):
            vol = interroger_le_lot()[rang]
            # Sans estimation, la source répond sans « emissionsGramsPerPax » (et avec une
            # erreur de code 5). Ce n'est pas une panne : mis en cache, mais pour peu de temps.
            return {"grammes": (vol.get("emissionsGramsPerPax") or {}).get("economy")}

        pannes = []
        donnees, date_cache = commun.avec_repli(
            f"tim:{origine}:{destination}", appel_direct, est_absence=lambda donnees: donnees["grammes"] is None,
            pannes=pannes, fraicheur_jours=aeroports.charger_reglages()["cache_tim_jours"],
        )
        if donnees is None:
            resultats[(origine, destination)] = ("panne", None, f"{INDISPONIBLE} : la source {commun.decrire_panne(pannes[0])}")
        elif donnees["grammes"] is None:
            resultats[(origine, destination)] = ("inconnu", None, SANS_ESTIMATION)
        else:
            resultats[(origine, destination)] = ("connu", donnees["grammes"], commun.nommer_source(SOURCE_TIM, date_cache))
    return resultats


def emissions_typiques(origine, destination, cle):
    """Interroge le Travel Impact Model. Renvoie (grammes, source).

    grammes  émissions par passager en classe économique, ou None si la source ne
             répond pas ou ne connaît pas ce trajet
    source   texte de provenance (avec la date du cache, le cas échéant), ou la
             raison de l'absence de valeur
    """

    _, grammes, source = emissions_des_paires([(origine, destination)], cle)[(origine, destination)]
    return grammes, source


def option_vol(origine, destination, distance_km, cle, methode=None, emissions=None, details=None):
    """Renvoie l'Option « avion » entre deux aéroports (codes IATA, par exemple « CDG »).

    methode    « ademe » ou « tim » : l'estimation qui sert à la comparaison. Par
               défaut, celle de methode.json. Si « tim » est demandé mais que la source
               ne donne rien, le calcul ADEME prend le relais, et la source le dit.
    emissions  (grammes, source) si le Travel Impact Model a déjà été interrogé pour
               ces deux aéroports ; sinon la fonction l'interroge.
    details    ce que le comparateur sait de plus, tout est facultatif :
               {"aeroports": aéroports possibles de chaque ville (voir modeles.Option.aeroports),
                "date": jour du voyage, pour le lien de vérification}

    « origine » et « destination » sont la paire de calcul : le site ne sait pas de quel
    aéroport partent les vols, il lui en faut pourtant deux pour mesurer une distance.

    La durée (trajets vers et depuis l'aéroport, temps d'aéroport, vol direct) et le
    prix (fourchette indicative) sont des estimations par barème.
    """
    if distance_km <= 0:
        raise ValueError(f"La distance du vol doit être positive (reçu : {distance_km} km).")
    if methode is None:
        methode = charger_methode()["co2_avion"]["methode"]
    if methode not in ("ademe", "tim"):
        raise ValueError(f"Méthode inconnue pour le CO2 de l'avion : « {methode} » (attendu : ademe ou tim).")
    origine, destination = origine.upper(), destination.upper()

    # Les deux estimations, chacune avec sa source.
    ademe = calculer_co2("avion", distance_km)
    source_ademe = f"{ademe.source} ({ademe.statut})"
    grammes, source_tim = emissions or emissions_typiques(origine, destination, cle)
    details = details or {}
    possibles = details.get("aeroports") or {"depart": [], "arrivee": []}

    selon_tim = None
    if grammes is not None:
        selon_tim = {"co2_kg": grammes / 1000, "intensite_g_pkm": grammes / distance_km, "source": source_tim}
    selon_ademe = {"co2_kg": ademe.co2_kg, "intensite_g_pkm": ademe.intensite_g_pkm, "source": source_ademe}

    if methode == "tim" and selon_tim:
        retenue, indicative = selon_tim, selon_ademe
        incertitude = None  # le Travel Impact Model ne fournit pas de fourchette
        source_co2 = source_tim
    else:
        retenue, indicative = selon_ademe, selon_tim
        incertitude = ademe.incertitude_kg
        source_co2 = source_ademe if methode == "ademe" else f"Repli, {source_tim}. {source_ademe}"

    # Si, d'un côté, tous les aéroports possibles sont « moyens » : le doute sur le vol direct est plus fort.
    que_des_moyens = any(
        cote and all(aeroport["type"] == "moyen" for aeroport in cote)
        for cote in (possibles["depart"], possibles["arrivee"])
    )
    if grammes is None and not source_tim.startswith(INDISPONIBLE):
        remarques = [REMARQUE_SANS_ESTIMATION]  # la source a répondu : elle n'a rien pour ce trajet
    else:
        remarques = [REMARQUE_PEU_DE_LIGNES if que_des_moyens else REMARQUE_VOL_DIRECT]
    # Valeur du Travel Impact Model très élevée pour la distance : sans doute un trajet avec escale.
    if selon_tim:
        sans_trainees = calculer_co2("avion", distance_km, avec_trainees=False).intensite_g_pkm
        if selon_tim["intensite_g_pkm"] > aeroports.charger_reglages()["rapport_escale"] * sans_trainees:
            remarques.append(REMARQUE_ESCALE)
    if grammes is None and source_tim.startswith(INDISPONIBLE):
        if methode == "tim":
            remarques.append(f"Précision dégradée : {source_tim}. Le CO₂ est calculé avec le facteur ADEME à la place.")
        else:
            remarques.append(f"{source_tim}. La seconde estimation du CO₂, donnée à titre indicatif, manque ; le calcul retenu n'en dépend pas.")

    # Trajets ville-aéroport : le temps en voiture jusqu'à l'aéroport de la paire de calcul quand
    # le comparateur l'a trouvé, sinon le forfait. Dans les deux cas, c'est une estimation.
    acces = [
        next((aeroport.get("acces_min") for aeroport in cote if aeroport.get("de_calcul")), None)
        for cote in (possibles["depart"], possibles["arrivee"])
    ]
    if all(duree is not None for duree in acces):
        trajets = f"trajets vers et depuis l'aéroport estimés en voiture jusqu'à {origine} et depuis {destination} (paire de calcul), selon OpenRouteService"
    elif any(duree is not None for duree in acces):
        trajets = (
            f"un trajet estimé en voiture (aéroport {origine if acces[0] is not None else destination} de la paire de calcul, "
            "selon OpenRouteService), l'autre par forfait"
        )
    else:
        trajets = "trajets vers et depuis l'aéroport par forfait"
    source_duree = f"Barème (à valider) : temps d'aéroport et vol direct ; {trajets}"
    paire = f"paire de calcul {origine}-{destination}"

    prix_min, prix_max = commun.estimer_prix("avion", distance_km)
    return Option(
        mode="avion",
        distance_km=distance_km,
        duree_min=commun.estimer_duree_avion_min(distance_km, acces[0], acces[1]),
        prix_min=prix_min,
        prix_max=prix_max,
        type_prix="indicatif",
        co2_kg=retenue["co2_kg"],
        intensite_g_pkm=retenue["intensite_g_pkm"],
        # Le niveau A-E vient toujours de l'estimation retenue, jamais de l'indicative.
        niveau=trouver_niveau(retenue["intensite_g_pkm"], charger_niveaux()),
        incertitude=incertitude,
        source={
            "distance": (
                f"Vol d'oiseau entre les aéroports {origine} et {destination} ({paire} : pour chaque ville, l'aéroport proche "
                "qui a la plus longue piste ; le vol réel peut partir d'un autre aéroport)"
            ),
            "duree": source_duree,
            "prix": commun.SOURCE_PRIX_BAREME,
            "co2": f"{source_co2} ; {paire}",
        },
        co2_indicatif=indicative,
        remarques=remarques,
        aeroports=details.get("aeroports"),
        verification=(
            {
                "nom": "Google Flights",
                # Tous les aéroports possibles des deux villes, pas seulement la paire de calcul.
                "url": lien_google_flights(
                    [aeroport["iata"] for aeroport in possibles["depart"]] or [origine],
                    [aeroport["iata"] for aeroport in possibles["arrivee"]] or [destination],
                    details["date"],
                ),
            }
            if details.get("date") else None
        ),
    )
