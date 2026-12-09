"""Adaptateur OpenRouteService : géocodage ; distance et durée en voiture, à pied et à vélo.

    from backend.adaptateurs import ors

    lieux = ors.chercher_lieux("Brest", cle)    # Brest (Finistère), Brest (Biélorussie)…
    paris = ors.chercher_lieux("Paris", cle)[0] # {"lon": ..., "lat": ..., "nom": ..., …}
    lyon = ors.chercher_lieux("Lyon", cle)[0]
    option = ors.option_voiture([paris["lon"], paris["lat"]], [lyon["lon"], lyon["lat"]], cle)
    option, raison = ors.option_marche_ou_velo("velo", [paris["lon"], paris["lat"]], [lyon["lon"], lyon["lat"]], cle)

Rappels : OpenRouteService attend les points dans l'ordre [longitude, latitude].
Plan gratuit : 2 000 itinéraires et 3 000 géocodages par jour (en-têtes de quota
relevés le 2026-12-08), d'où le cache. Il existe aussi une limite par minute, non
documentée : le serveur compte ses demandes d'itinéraire (voir _prendre_un_tour).
"""

import collections
import json
import threading
import time
import urllib.parse

from backend import geometrie, modes
from backend.adaptateurs import commun

# Adresses du service. L'ancienne adresse, api.openrouteservice.org, a été fermée fin
# novembre 2026 (réponse « 410 Gone ») au profit de api.heigit.org. Correspondance lue
# dans l'annonce officielle et vérifiée sur des réponses réelles le 2026-12-08 :
#   /geocode        -> /pelias/v1
#   /v2/directions  -> /openrouteservice/v2/directions
# La clé, le format des demandes et celui des réponses n'ont pas changé.
URL_GEOCODAGE = "https://api.heigit.org/pelias/v1/search"
URL_SUGGESTIONS = "https://api.heigit.org/pelias/v1/autocomplete"
URL_ITINERAIRES = "https://api.heigit.org/openrouteservice/v2/directions/"
# Un « profil » est la façon de se déplacer : driving-car (voiture), foot-walking (marche),
# cycling-regular (vélo). Ceux de la marche et du vélo sont dans disponibilites.json.
PROFIL_VOITURE = "driving-car"
URL_ITINERAIRE = URL_ITINERAIRES + PROFIL_VOITURE
FICHIER_REGLAGES = commun.DOSSIER_BACKEND / "donnees" / "disponibilites.json"
# Dans la réponse, « waytype » décrit la nature de chaque portion ; 9 = ferry ou navette
# ferroviaire (table lue dans la documentation du service le 2026-12-09).
TYPE_DE_VOIE_FERRY = 9
# Codes d'erreur relevés le 2026-11-13 : 2004 = trajet de plus de 6 000 km (Paris-Bangkok),
# 2009 = aucune route entre les deux points (Paris-New York), 2010 = point loin de toute route.
CODES_SANS_ROUTE = (2004, 2009, 2010)
# Nombre de villes demandées au géocodage (10 est la valeur par défaut de la source).
NOMBRE_DE_RESULTATS = 10
BAREME = "Barème (à valider), OpenRouteService indisponible"


def _garder_les_homonymes(lieux):
    """Garde les villes qui portent le même nom que le premier résultat, sans doublon.

    La source renvoie aussi des noms seulement voisins (« Lion » pour « Lyon »,
    « Saint-Etienne-des-Landes » pour « Saint-Étienne ») : on les écarte.
    """
    gardes, deja_vus = [], set()
    for lieu in lieux:
        if lieu["ville"].casefold() != lieux[0]["ville"].casefold():
            continue
        signature = (lieu["region"], lieu["pays"])  # deux fiches identiques pour la même ville
        if signature not in deja_vus:
            deja_vus.add(signature)
            gardes.append(lieu)
    return gardes


def _nom_complet(lieu):
    """« Brest, Finistère, France ». La région est omise si elle manque ou répète la ville."""
    morceaux = [lieu["ville"]]
    if lieu["region"] and lieu["region"].casefold() != lieu["ville"].casefold():
        morceaux.append(lieu["region"])
    if lieu["pays"]:
        morceaux.append(lieu["pays"])
    return ", ".join(morceaux)


def chercher_lieux(texte, cle):
    """Cherche les villes qui portent ce nom. Plusieurs réponses = des homonymes.

    Renvoie une liste de lieux {"ville", "region", "pays", "nom", "lon", "lat", "source"} :
    - un seul lieu : pas d'ambiguïté ;
    - plusieurs : c'est à l'utilisateur de choisir (Brest en France ou en Biélorussie ?) ;
    - liste vide : aucune ville de ce nom.

    Si la source ne répond pas et que rien n'est en cache, lève ErreurSource : il
    n'existe pas de barème pour deviner des coordonnées. L'erreur dit pourquoi
    (commun.decrire_panne), par exemple un quota dépassé.

    Paramètres vérifiés dans la documentation de Pelias, le moteur de ce service
    (search.md et response.md, lus le 2026-11-24), et sur des réponses réelles.
    """

    def appel_direct():
        parametres = urllib.parse.urlencode({
            "text": texte,
            "size": NOMBRE_DE_RESULTATS,
            "layers": "locality",  # on cherche une ville, pas une rue ni un arrondissement
            "lang": "fr",  # noms de villes, de régions et de pays en français
        })
        reponse = commun.appeler_json(f"{URL_GEOCODAGE}?{parametres}", entetes={"Authorization": cle})
        return {"lieux": _garder_les_homonymes(_lire_lieux(reponse))}

    pannes = []
    donnees, date_cache = commun.avec_repli(
        f"ors:lieux:{texte.strip().casefold()}", appel_direct, est_absence=lambda donnees: not donnees["lieux"],
        pannes=pannes,
    )
    if donnees is None:
        raise pannes[0]
    source = commun.nommer_source("OpenRouteService", date_cache)
    return [{**lieu, "nom": _nom_complet(lieu), "source": source} for lieu in donnees["lieux"]]


def suggerer_lieux(debut, cle):
    """Propose des villes dont le nom commence par « debut » (menu affiché pendant la frappe).

    Renvoie une liste de lieux {"nom", "ville", "region", "pays", "lon", "lat"}, vide si
    rien ne correspond. Renvoie None si la source ne répond pas et que rien n'est en
    cache : sans propositions, l'utilisateur peut toujours taper le nom en entier, et
    le site le lui dit.

    Méthode « autocomplete » du même service. Paramètres « text », « layers » et « size »
    lus dans la documentation de Pelias (autocomplete.md, 2026-11-24) ; « lang » n'y
    figure pas pour cette méthode, mais il fonctionne (vérifié sur des réponses réelles).
    """

    def appel_direct():
        parametres = urllib.parse.urlencode({
            "text": debut,
            "size": NOMBRE_DE_RESULTATS,
            "layers": "locality",
            "lang": "fr",
        })
        reponse = commun.appeler_json(f"{URL_SUGGESTIONS}?{parametres}", entetes={"Authorization": cle})
        return {"lieux": _lire_lieux(reponse)}

    # Le cache évite de redemander « Par », « Pari », « Paris » à chaque utilisateur.
    donnees, _ = commun.avec_repli(
        f"ors:suggestions:{debut.strip().casefold()}", appel_direct, est_absence=lambda donnees: not donnees["lieux"]
    )
    if donnees is None:
        return None
    suggestions, deja_vus = [], set()
    for lieu in donnees["lieux"]:
        nom = _nom_complet(lieu)
        if lieu["pays"] and nom not in deja_vus:  # on écarte les fiches sans pays et les doublons
            deja_vus.add(nom)
            suggestions.append({**lieu, "nom": nom})
    return suggestions


def _lire_lieux(reponse):
    """Extrait les villes d'une réponse de géocodage (recherche ou autocomplétion)."""
    try:
        lieux = []
        for resultat in reponse["features"]:
            proprietes = resultat["properties"]
            if proprietes.get("layer", "locality") != "locality":
                continue  # l'autocomplétion renvoie parfois des arrondissements ou des cantons
            lon, lat = resultat["geometry"]["coordinates"]
            lieux.append({
                "ville": proprietes["name"],
                "region": proprietes.get("region"),
                "pays": proprietes.get("country"),
                "lon": lon,
                "lat": lat,
            })
        return lieux
    except (KeyError, TypeError, ValueError) as erreur:
        raise commun.ErreurSource(f"Réponse de géocodage inattendue : {reponse}") from erreur


def _est_un_refus_sans_route(erreur):
    """Vrai si OpenRouteService a répondu « pas d'itinéraire » (ce n'est pas une panne)."""
    try:
        return json.loads(erreur.corps)["error"]["code"] in CODES_SANS_ROUTE
    except (ValueError, KeyError, TypeError):
        return False


def charger_reglages(chemin=FICHIER_REGLAGES):
    """Réglages de disponibilites.json : limite par minute (« openrouteservice ») et marche et vélo."""
    with open(chemin, encoding="utf-8") as fichier:
        reglages = json.load(fichier)
    return {"limite": reglages["openrouteservice"], "marche_et_velo": reglages["marche_et_velo"]}


# --- Limite par minute ---
#
# OpenRouteService refuse les demandes d'itinéraire trop nombreuses dans la même minute
# (« 429 » constaté après environ 45 demandes). Le serveur garde donc l'heure de ses
# dernières demandes et s'arrête avant : mieux vaut un barème annoncé qu'un refus pour
# tous les modes. La voiture et les trajets vers les aéroports passent avant la marche et le vélo.
_HEURES_DES_DEMANDES = collections.deque()
# Les tests mettent cet interrupteur à False (backend/tests/conftest.py) : ils rejouent des
# dizaines d'itinéraires simulés en une seconde, ce qui n'a rien d'une vraie rafale.
LIMITE_ACTIVE = True
_VERROU_DES_DEMANDES = threading.Lock()


def itineraires_de_la_derniere_minute():
    """Nombre de demandes d'itinéraire envoyées par ce serveur depuis 60 secondes."""
    with _VERROU_DES_DEMANDES:
        limite = time.monotonic() - 60
        while _HEURES_DES_DEMANDES and _HEURES_DES_DEMANDES[0] < limite:
            _HEURES_DES_DEMANDES.popleft()
        return len(_HEURES_DES_DEMANDES)


def _prendre_un_tour(prioritaire):
    """Compte une demande d'itinéraire, ou lève ErreurSource s'il y en a déjà trop cette minute.

    prioritaire  True pour la voiture et les trajets vers les aéroports ; False pour la
                 marche et le vélo, qui laissent une réserve aux premiers.
    L'erreur porte le code 429 : la suite la traite comme un quota atteint chez la source
    (cache plus ancien s'il existe, sinon barème, et l'option dit pourquoi).
    """
    if not LIMITE_ACTIVE:
        return
    limite = charger_reglages()["limite"]
    maximum = limite["itineraires_par_minute_max"]
    if not prioritaire:
        maximum -= limite["reserve_pour_voiture_et_aeroports"]
    with _VERROU_DES_DEMANDES:  # compter et inscrire d'un seul tenant : plusieurs modes demandent en même temps
        il_y_a_une_minute = time.monotonic() - 60
        while _HEURES_DES_DEMANDES and _HEURES_DES_DEMANDES[0] < il_y_a_une_minute:
            _HEURES_DES_DEMANDES.popleft()
        deja = len(_HEURES_DES_DEMANDES)
        if deja >= maximum:
            raise commun.ErreurSource(
                f"Demande non envoyée : déjà {deja} itinéraires demandés depuis une minute (maximum {maximum}).", code=429
            )
        _HEURES_DES_DEMANDES.append(time.monotonic())


def _distance_en_ferry_km(route):
    """Kilomètres de ferry (ou de navette ferroviaire) d'un itinéraire, d'après « waytype »."""
    portions = route.get("extras", {}).get("waytype", {}).get("summary", [])
    return sum(portion["distance"] for portion in portions if portion["value"] == TYPE_DE_VOIE_FERRY) / 1000


def cle_cache_itineraire(mode, depart, arrivee):
    """Clé de cache de l'itinéraire d'un mode (voiture, marche, velo) entre deux points.

    « v2 » : depuis le chantier de la carte, la réponse gardée contient aussi le tracé.
    Les réponses gardées avant, sans tracé, ne sont plus relues.
    """
    return f"ors:v2:{mode}:{commun.cle_coordonnees(depart)}:{commun.cle_coordonnees(arrivee)}"


def _lire_trace(route):
    """Tracé d'un itinéraire, allégé pour la carte. None si la réponse n'en contient pas de lisible.

    OpenRouteService l'envoie sous forme de « polyligne encodée », précision 5 (constaté sur
    les réponses réelles ; 3 162 points pour Paris-Lyon en voiture).
    """
    texte = route.get("geometry")
    if not isinstance(texte, str) or not texte:
        return None
    try:
        points = geometrie.decoder_polyligne(texte)
    except ValueError:
        return None
    return geometrie.alleger(points) if len(points) >= 2 else None


def _demander_itineraire(depart, arrivee, cle, cle_cache, pannes=None, rayons=None, profil=PROFIL_VOITURE, prioritaire=True,
                         avec_trace=False):
    """Demande un itinéraire (en voiture par défaut). Renvoie (donnees, date_du_cache), comme commun.avec_repli.

    rayons  facultatif : pour chacun des deux points, la distance maximale (en mètres) à
            laquelle chercher une route. Par défaut, OpenRouteService s'arrête à 350 m.
    profil  façon de se déplacer : driving-car, foot-walking ou cycling-regular.
    prioritaire  voir _prendre_un_tour (limite par minute).

    donnees  {"route": True, "distance_km", "duree_min"}, ou {"route": False} si
             OpenRouteService répond qu'il n'y a pas d'itinéraire, ou None en cas de panne.
             À pied et à vélo, s'y ajoute "ferry_km" : la distance faite en ferry.
             Avec « avec_trace », s'y ajoute "trace" : les points du tracé, simplifiés
             (None si la réponse n'en contient pas).
    """

    def appel_direct():
        _prendre_un_tour(prioritaire)
        try:
            corps = {"coordinates": [depart, arrivee]}
            if rayons:
                corps["radiuses"] = rayons
            if profil != PROFIL_VOITURE:
                corps["extra_info"] = ["waytype"]  # pour savoir si l'itinéraire prend un ferry
            reponse = commun.appeler_json(URL_ITINERAIRES + profil, corps=corps, entetes={"Authorization": cle})
        except commun.ErreurSource as erreur:
            if _est_un_refus_sans_route(erreur):
                return {"route": False}  # mis en cache, mais pour peu de temps (voir commun.avec_repli)
            raise
        try:
            route = reponse["routes"][0]
            resume = route["summary"]
            # La source répond en mètres et en secondes.
            donnees = {"route": True, "distance_km": resume["distance"] / 1000, "duree_min": resume["duration"] / 60}
            if profil != PROFIL_VOITURE:
                donnees["ferry_km"] = _distance_en_ferry_km(route)
            if avec_trace:
                donnees["trace"] = _lire_trace(route)
            return donnees
        except (KeyError, IndexError, TypeError) as erreur:
            raise commun.ErreurSource(f"Réponse d'itinéraire inattendue : {str(reponse)[:500]}") from erreur

    # « get » : les réponses mises en cache avant l'ajout de « route » n'ont pas ce champ.
    return commun.avec_repli(
        cle_cache, appel_direct, est_absence=lambda donnees: not donnees.get("route", True), pannes=pannes
    )


def duree_en_voiture(depart, arrivee, cle, nom_cache, rayons=None):
    """Temps de trajet en voiture entre deux points, par exemple d'une ville à son aéroport.

    nom_cache  texte qui identifie ce trajet dans le cache (« acces:2.34,48.86>ORY »)
    rayons     voir _demander_itineraire. Utile pour un aéroport : sa position dans le
               fichier est souvent au milieu des pistes, à plus de 350 m de toute route
               (constaté le 2026-12-10 pour Lyon, Marseille, Nice, Barcelone, LaGuardia).

    Renvoie (minutes, source), ou (None, None) si OpenRouteService ne répond pas ou ne
    trouve pas de route : à l'appelant d'utiliser son forfait.
    """
    if not cle:
        return None, None
    donnees, date_cache = _demander_itineraire(depart, arrivee, cle, f"ors:{nom_cache}", rayons=rayons)
    if donnees is None or not donnees.get("route", True):
        return None, None
    return donnees["duree_min"], commun.nommer_source("OpenRouteService", date_cache)


def option_voiture(depart, arrivee, cle):
    """Renvoie l'Option « voiture » entre deux points [longitude, latitude].

    Renvoie None si OpenRouteService répond qu'il n'y a pas d'itinéraire routier
    (océan à traverser, ou trajet de plus de 6 000 km). En cas de panne, en
    revanche, la distance et la durée sont estimées avec le barème.
    """
    pannes = []
    cle_cache = cle_cache_itineraire("voiture", depart, arrivee)
    donnees, date_cache = _demander_itineraire(depart, arrivee, cle, cle_cache, pannes, avec_trace=True)

    if donnees is not None and not donnees.get("route", True):
        return None

    if donnees is None:
        # Ni source ni cache : on estime avec le barème, et on le dit.
        distance_km = commun.estimer_distance_km("voiture", depart, arrivee)
        duree_min = commun.estimer_duree_min("voiture", distance_km)
        option = commun.construire_option("voiture", distance_km, duree_min, BAREME, BAREME)
        # Le barème ne sait pas si une route existe (mer à traverser) : on le dit sur l'option.
        option.remarques.append(
            f"Précision dégradée : OpenRouteService {commun.decrire_panne(pannes[0])}. La distance et la durée "
            "sont des estimations par barème, et l'existence d'une route n'est pas vérifiée."
        )
        return option

    source = commun.nommer_source("OpenRouteService", date_cache)
    option = commun.construire_option("voiture", donnees["distance_km"], donnees["duree_min"], source, source)
    if donnees.get("trace"):
        option.trace = commun.trace_itineraire(donnees["trace"], source)
    return option


# --- Marche et vélo ---

# Texte affiché quand OpenRouteService ne trouve pas d'itinéraire à pied ou à vélo.
SANS_ITINERAIRE = "Pas d'itinéraire {comment} proposé par OpenRouteService (mer à traverser, ou point loin de tout chemin)."
REMARQUE_PLUSIEURS_JOURS = "Trajet de plusieurs jours : prix hors hébergement et repas."


def decrire_effort(duree_min, reglage):
    """Traduit un temps d'effort en jours d'étape. Renvoie le dictionnaire « effort » d'une option.

    reglage  réglages du mode dans disponibilites.json (« heures_par_jour », « activite »)

    98 h 36 de marche à 6 h par jour -> {"jours": 16, "heures_par_jour": 6,
    "texte": "98 h de marche, soit environ 16 jours à 6 h par jour"}.
    Si le trajet tient dans une journée d'effort, « jours » et « texte » valent None.
    C'est une conversion, pas une mesure : ni les pauses, ni les nuits, ni le dénivelé ne sont comptés.
    """
    heures_par_jour = reglage["heures_par_jour"]
    heures = duree_min / 60
    if heures <= heures_par_jour:
        return {"jours": None, "heures_par_jour": heures_par_jour, "texte": None}
    jours = round(heures / heures_par_jour)  # 6 h 20 à 5 h par jour : « environ 1 jour »
    return {
        "jours": jours,
        "heures_par_jour": heures_par_jour,
        "texte": f"{int(heures)} h {reglage['activite']}, soit environ {jours} jour{'s' if jours > 1 else ''} à {heures_par_jour} h par jour",
    }


def option_marche_ou_velo(mode, depart, arrivee, cle):
    """Cherche l'option « marche » ou « velo » entre deux points [longitude, latitude].

    Renvoie (option, raison) : l'option, ou None et la raison à afficher.
    Même traitement que la voiture (cache, repli sur le barème en cas de panne, « pas de
    route »), avec trois différences :
    - au-delà du plafond du mode (distance à vol d'oiseau), la source n'est pas interrogée ;
    - un itinéraire fait surtout de ferry n'est pas proposé ;
    - la durée est un temps d'effort, traduit aussi en jours d'étape (champ « effort »).
    Tous les réglages sont dans disponibilites.json (« marche_et_velo »), à valider.
    """
    reglages = charger_reglages()["marche_et_velo"]
    reglage = reglages[mode]
    nom, comment = modes.article(mode), reglage["comment"]  # « la marche », « à pied »
    vol_oiseau_km = commun.distance_vol_oiseau_km(depart, arrivee)
    plafond = reglage["plafond_vol_oiseau_km"]
    if vol_oiseau_km > plafond:
        return None, (
            f"Les deux villes sont à {vol_oiseau_km:.0f} km à vol d'oiseau : le site ne propose pas {nom} "
            f"au-delà de {plafond} km (plafond à valider)."
        )

    pannes = []
    cle_cache = cle_cache_itineraire(mode, depart, arrivee)
    donnees, date_cache = _demander_itineraire(
        depart, arrivee, cle, cle_cache, pannes, profil=reglage["profil"], prioritaire=False, avec_trace=True
    )
    if donnees is not None and not donnees.get("route", True):
        return None, SANS_ITINERAIRE.format(comment=comment)

    remarques, trace = [], None
    if donnees is None:
        # Ni source ni cache : on estime avec le barème, et on le dit.
        distance_km = commun.estimer_distance_km(mode, depart, arrivee)
        duree_min = commun.estimer_duree_min(mode, distance_km)
        source = BAREME
        remarques.append(
            f"Précision dégradée : OpenRouteService {commun.decrire_panne(pannes[0])}. La distance et la durée "
            f"sont des estimations par barème, et l'existence d'un itinéraire {comment} n'est pas vérifiée."
        )
    else:
        distance_km, duree_min = donnees["distance_km"], donnees["duree_min"]
        source = commun.nommer_source("OpenRouteService", date_cache)
        if donnees.get("trace"):
            trace = commun.trace_itineraire(donnees["trace"], source)
        ferry_km = donnees.get("ferry_km", 0)
        part_ferry = ferry_km / distance_km if distance_km else 0
        if part_ferry > reglages["part_ferry_max"]:
            return None, (
                f"L'itinéraire {comment} d'OpenRouteService passe par un ferry sur {ferry_km:.0f} km "
                f"({part_ferry * 100:.0f} % du trajet) : le site ne propose pas {nom} dans ce cas, "
                "car il ne compte ni le CO₂ ni le prix du ferry."
            )
        if ferry_km >= 1:
            remarques.append(
                f"Comprend environ {ferry_km:.0f} km de ferry : sa durée est comptée dans le temps d'effort, "
                "son CO₂ et son prix ne le sont pas."
            )

    option = commun.construire_option(mode, distance_km, duree_min, source, source)
    option.effort = decrire_effort(duree_min, reglage)
    option.trace = trace
    if reglage.get("remarque_prix"):
        option.remarques.append(reglage["remarque_prix"])
    if (option.effort["jours"] or 0) > 1:
        option.remarques.append(REMARQUE_PLUSIEURS_JOURS)
    option.remarques.extend(remarques)
    return option, None
