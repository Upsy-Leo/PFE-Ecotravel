"""Outils partagés par tous les adaptateurs.

- appeler_json()   : interroge une source et renvoie sa réponse JSON.
- avec_repli()     : applique le repli « source en direct, sinon cache ».
- decrire_panne()  : dit en quelques mots pourquoi une source n'a pas répondu.
- estimer_distance_km(), estimer_duree_min() : troisième niveau du repli (barème),
  quand il n'y a ni source ni cache.
- estimer_duree_avion_min() : durée d'un vol, temps d'aéroport compris.
- estimer_prix()       : fourchette de prix indicative (barème au km).
- construire_option()  : fabrique une Option au format commun.
"""

import copy
import http.client
import json
import math
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.modeles import Option
from backend.moteur_co2 import calculer_co2, trouver_tranche

DOSSIER_BACKEND = Path(__file__).parent.parent
FICHIER_BAREME = DOSSIER_BACKEND / "donnees" / "bareme.json"
FICHIER_BAREME_PRIX = DOSSIER_BACKEND / "donnees" / "bareme_prix.json"

# Le cache est un simple fichier JSON, ignoré par Git. Il ne contient jamais de clé d'API.
FICHIER_CACHE = DOSSIER_BACKEND / "cache" / "reponses.json"
# Tant qu'une réponse en cache est plus récente que ça, on ne réinterroge pas la source
# (cela économise les quotas). Au-delà, on réinterroge, et le cache ne sert que de secours.
FRAICHEUR_CACHE_JOURS = 30
# Une réponse « rien trouvé » (pas de trajet ce jour-là, pas de route, ville inconnue)
# peut devenir fausse vite : horaires publiés entre-temps, faute de frappe corrigée...
# On ne la garde donc que le temps d'éviter de reposer la même question plusieurs
# fois de suite. Choix de conception, à ajuster (0 = ne jamais la garder).
FRAICHEUR_ABSENCE_HEURES = 24


class ErreurSource(Exception):
    """La source n'a pas répondu, a refusé la requête ou a répondu autre chose que prévu.

    « corps » garde le texte brut d'une réponse d'erreur HTTP (vide sinon), pour les
    adaptateurs qui doivent distinguer un refus motivé d'une panne.
    « code » est le code HTTP de la réponse d'erreur (None si la source n'a pas répondu
    du tout) : il sert à dire pourquoi la source est indisponible (voir decrire_panne).
    """

    def __init__(self, message, corps="", code=None):
        super().__init__(message)
        self.corps = corps
        self.code = code


def decrire_panne(erreur):
    """Dit en quelques mots pourquoi une source est indisponible : « ne répond pas »,
    « a atteint son quota de demandes »... Le texte complète le nom de la source dans
    les messages affichés (« Transitous ne répond pas »).

    Codes HTTP habituels. Seul le 410 a été observé en réel (fermeture de l'ancienne
    adresse d'OpenRouteService, fin novembre 2026) ; les autres n'ont pas pu être
    provoqués (il faudrait épuiser un quota). Certains services répondent 403 aussi
    bien pour une clé refusée que pour un quota épuisé : le message cite les deux.
    """
    if erreur is None or erreur.code is None:
        return "ne répond pas"
    if erreur.code == 429:
        return "a atteint son quota de demandes"
    if erreur.code in (401, 403):
        return "refuse la clé d'accès (clé invalide ou quota épuisé)"
    if erreur.code == 410:
        return "a fermé cette adresse (le site doit être mis à jour)"
    return f"répond par une erreur (code {erreur.code})"


# --- Appel d'une source ---


def appeler_json(url, corps=None, entetes=None):
    """Interroge une URL et renvoie la réponse JSON décodée.

    Sans « corps », c'est une requête GET. Avec, c'est un POST en JSON.
    En cas de problème, lève ErreurSource avec la réponse brute (jamais l'URL,
    qui peut contenir une clé).
    """
    entetes = dict(entetes or {})
    donnees = None
    if corps is not None:
        donnees = json.dumps(corps).encode("utf-8")
        entetes["Content-Type"] = "application/json"
    requete = urllib.request.Request(url, data=donnees, headers=entetes)
    try:
        with urllib.request.urlopen(requete, timeout=60) as reponse:
            return json.loads(reponse.read().decode("utf-8"))
    except urllib.error.HTTPError as erreur:
        texte = erreur.read().decode("utf-8", errors="replace")
        raise ErreurSource(f"HTTP {erreur.code} : {texte[:500]}", corps=texte, code=erreur.code) from erreur
    except (OSError, http.client.HTTPException, ValueError) as erreur:
        # OSError : pas de réseau, délai dépassé, connexion coupée. HTTPException : réponse
        # interrompue en route. ValueError : la réponse n'est pas du JSON.
        raise ErreurSource(f"Pas de réponse exploitable : {erreur}") from erreur


# --- Cache ---


# Le cache vit en mémoire : le fichier est lu une fois (au premier besoin après le démarrage),
# puis seulement réécrit quand une réponse s'ajoute. Avant le 9 décembre 2026, il était relu
# et réécrit en entier à chaque appel, ce qui devenait lent avec les tracés de la carte.
#
# Le serveur traite plusieurs demandes en même temps. Ce verrou garantit qu'une seule à la
# fois touche au cache : sans lui, deux écritures simultanées pourraient se marcher dessus.
_VERROU_CACHE = threading.RLock()
# Ce que la mémoire contient : de quel fichier, dans quel état (date et taille), et les entrées.
_MEMOIRE = {"fichier": None, "etat": None, "entrees": {}, "menage": None}

# Une vraie réponse trop vieille pour être réutilisée sert encore de secours quand la source
# est en panne. Au-delà de cette durée, elle est retirée du fichier. Convention du projet.
SECOURS_CACHE_JOURS = 90
# Débuts de clés que le code n'écrit plus (anciens formats) : ces entrées ne seraient jamais
# relues. Les clés actuelles : « ors:v2: », « transitous:v4: ».
CLES_ABANDONNEES = (
    "ors:voiture:", "ors:marche:", "ors:velo:", "ors:geocodage:",
    "transitous:train:", "transitous:bus:", "transitous:v2:", "transitous:v3:",
)


def _etat_du_fichier():
    """Date de modification et taille du fichier de cache (None s'il n'existe pas)."""
    try:
        etat = FICHIER_CACHE.stat()
    except OSError:
        return None
    return etat.st_mtime_ns, etat.st_size


def _faire_le_menage(entrees):
    """Retire les entrées qui ne serviront plus. Renvoie True si quelque chose a été retiré."""
    maintenant = datetime.now(timezone.utc)
    a_retirer = []
    for cle, entree in entrees.items():
        try:
            age = maintenant - datetime.fromisoformat(entree["date"])
        except (KeyError, TypeError, ValueError):
            a_retirer.append(cle)  # entrée illisible
            continue
        if cle.startswith(CLES_ABANDONNEES):
            a_retirer.append(cle)
        elif entree.get("absence") and age > timedelta(hours=FRAICHEUR_ABSENCE_HEURES):
            a_retirer.append(cle)  # « rien trouvé » périmé : ne sert jamais de secours
        elif age > timedelta(days=SECOURS_CACHE_JOURS):
            a_retirer.append(cle)
    for cle in a_retirer:
        del entrees[cle]
    return bool(a_retirer)


def _lire_cache():
    """Renvoie les entrées du cache (le dictionnaire gardé en mémoire).

    Le fichier n'est relu que s'il a changé sans nous : premier appel, autre fichier (tests),
    ou fichier modifié par un autre programme (un script lancé pendant que le serveur tourne).
    Vérifier sa date et sa taille coûte bien moins que de le relire.
    """
    with _VERROU_CACHE:
        etat = _etat_du_fichier()
        if _MEMOIRE["fichier"] == FICHIER_CACHE and _MEMOIRE["etat"] == etat:
            return _MEMOIRE["entrees"]
        entrees = {}
        if etat is not None:
            try:
                entrees = json.loads(FICHIER_CACHE.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                entrees = {}  # fichier abîmé : on repart d'un cache vide
            if not isinstance(entrees, dict):
                entrees = {}
        _MEMOIRE.update(fichier=FICHIER_CACHE, etat=etat, entrees=entrees, menage=datetime.now(timezone.utc))
        if _faire_le_menage(entrees):
            _enregistrer_cache()
        return entrees


def _enregistrer_cache():
    """Écrit le cache sur le disque sans jamais laisser un fichier à moitié écrit.

    On écrit d'abord un fichier provisoire à côté, on s'assure qu'il est bien sur le disque,
    puis on le met à la place de l'ancien d'un seul geste (os.replace). Si le serveur est
    arrêté brutalement pendant l'écriture, l'ancien fichier est encore là, entier ; il ne
    manque que la dernière réponse.
    """
    FICHIER_CACHE.parent.mkdir(parents=True, exist_ok=True)
    provisoire = FICHIER_CACHE.with_name(FICHIER_CACHE.name + ".provisoire")
    # Sans indentation ni espaces : avec les tracés, le fichier serait presque deux fois plus gros.
    texte = json.dumps(_MEMOIRE["entrees"], ensure_ascii=False, separators=(",", ":"))
    try:
        with open(provisoire, "w", encoding="utf-8") as fichier:
            fichier.write(texte)
            fichier.flush()
            os.fsync(fichier.fileno())
        for essai in range(5):
            try:
                os.replace(provisoire, FICHIER_CACHE)
                break
            except PermissionError:
                # Windows refuse le remplacement tant qu'un autre programme lit le fichier
                # (antivirus, éditeur) : on réessaie un court instant.
                if essai == 4:
                    raise
                time.sleep(0.05)
    except OSError as erreur:
        # Le cache reste bon en mémoire : le site continue, l'écriture sera retentée à la prochaine réponse.
        print(f"[cache] écriture impossible : {erreur}", file=sys.stderr)
        return
    _MEMOIRE["etat"] = _etat_du_fichier()


def _ecrire_cache(cle_cache, donnees, absence=False):
    with _VERROU_CACHE:
        entrees = _lire_cache()
        entrees[cle_cache] = {"date": datetime.now(timezone.utc).isoformat(), "donnees": donnees}
        if absence:
            entrees[cle_cache]["absence"] = True  # « rien trouvé » : le ménage pourra la retirer après 24 h
        # Un serveur qui tourne des semaines fait aussi le ménage, une fois par jour.
        if datetime.now(timezone.utc) - _MEMOIRE["menage"] > timedelta(days=1):
            _faire_le_menage(entrees)
            _MEMOIRE["menage"] = datetime.now(timezone.utc)
        _enregistrer_cache()


def avec_repli(cle_cache, appel_direct, est_absence=None, pannes=None, fraicheur_jours=None):
    """Renvoie (donnees, date_du_cache).

    cle_cache     texte qui identifie la requête, par exemple « tim:CDG:BKK »
    appel_direct  fonction sans argument qui interroge la source ; elle renvoie
                  les données utiles ou lève ErreurSource
    est_absence   fonction qui dit si des données signifient « rien trouvé »
                  (pas de trajet, pas de route, ville inconnue). Une absence n'est
                  gardée que FRAICHEUR_ABSENCE_HEURES, et ne sert jamais de secours.
    pannes        liste facultative : si la source échoue, son erreur y est ajoutée,
                  pour que l'adaptateur puisse dire pourquoi (voir decrire_panne).
    fraicheur_jours  nombre de jours pendant lesquels une vraie réponse est réutilisée
                  sans réinterroger la source. Par défaut FRAICHEUR_CACHE_JOURS ; plus
                  court pour une source dont les valeurs bougent (Travel Impact Model).

    Trois résultats possibles :
    - (donnees, None)        la source vient de répondre ;
    - (donnees, "2026-11-12") les données viennent du cache, enregistré à cette date ;
    - (None, None)           ni source ni cache : à l'adaptateur d'utiliser le barème.
    """
    with _VERROU_CACHE:
        # Une copie : l'adaptateur peut la modifier sans abîmer ce que le cache garde en mémoire.
        entree = copy.deepcopy(_lire_cache().get(cle_cache))
    absence_en_cache = bool(entree) and est_absence is not None and est_absence(entree["donnees"])
    if entree:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(entree["date"])
        if absence_en_cache:
            fraicheur = timedelta(hours=FRAICHEUR_ABSENCE_HEURES)
        else:
            fraicheur = timedelta(days=fraicheur_jours or FRAICHEUR_CACHE_JOURS)
        if age < fraicheur:
            return entree["donnees"], entree["date"][:10]
    try:
        donnees = appel_direct()
    except ErreurSource as erreur:
        # La panne est écrite dans la console du serveur : sans cela, une source fermée
        # pour de bon passe inaperçue, puisque le site continue de répondre (constaté le
        # 2026-12-08). Ni la clé de cache ni le message ne contiennent de clé d'API.
        print(f"[source en panne] {cle_cache} : {str(erreur)[:300]}", file=sys.stderr)
        if pannes is not None:
            pannes.append(erreur)
        # Un cache ancien vaut mieux qu'une estimation... sauf si c'est une vieille
        # absence : « pas de train » a pu devenir faux depuis.
        if entree and not absence_en_cache:
            return entree["donnees"], entree["date"][:10]
        return None, None
    _ecrire_cache(cle_cache, donnees, absence=est_absence is not None and est_absence(donnees))
    return donnees, None


def nommer_source(nom, date_cache):
    """Texte de provenance : « Transitous » ou « Transitous (cache du 2026-11-12) »."""
    return f"{nom} (cache du {date_cache})" if date_cache else nom


def cle_coordonnees(point):
    """Écrit un point [longitude, latitude] de façon stable pour une clé de cache."""
    return f"{point[0]:.4f},{point[1]:.4f}"


# --- Barème ---


def distance_vol_oiseau_km(depart, arrivee):
    """Distance en ligne droite entre deux points [longitude, latitude] (formule de haversine)."""
    lon1, lat1, lon2, lat2 = map(math.radians, [depart[0], depart[1], arrivee[0], arrivee[1]])
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(a))  # 6371 km : rayon moyen de la Terre


def charger_bareme(chemin=FICHIER_BAREME):
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)["modes"]


def charger_reglages_voyage(chemin=FICHIER_BAREME):
    """Réglages d'un voyage en plusieurs segments (temps d'attente entre deux segments)."""
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)["voyage"]


def estimer_distance_km(mode, depart, arrivee):
    """Distance estimée : vol d'oiseau × coefficient de détour du barème."""
    return distance_vol_oiseau_km(depart, arrivee) * charger_bareme()[mode]["coefficient_detour"]


def estimer_duree_min(mode, distance_km):
    """Durée estimée : distance ÷ vitesse moyenne du barème."""
    return distance_km / charger_bareme()[mode]["vitesse_km_h"] * 60


def estimer_duree_avion_min(distance_km, acces_depart_min=None, acces_arrivee_min=None):
    """Durée estimée d'un vol direct, temps d'aéroport compris.

    acces_depart_min, acces_arrivee_min  temps de trajet réel entre la ville et l'aéroport,
    s'il est connu. Sinon, le forfait du barème (« temps_acces_aeroport_min ») le remplace.

    durée = trajet ville → aéroport + temps d'aéroport
            + part fixe du vol (roulage, montée, descente) + distance ÷ vitesse de croisière
            + trajet aéroport → ville
    Le trajet vers et depuis l'aéroport rend l'avion comparable au train et au car,
    comptés de centre à centre. Les hypothèses sont détaillées dans bareme.json
    (« duree_avion »), toutes des conventions du projet.
    """
    avion = charger_bareme()["avion"]
    temps_de_vol = avion["temps_decollage_atterrissage_min"] + distance_km / avion["vitesse_km_h"] * 60
    acces = sum(avion["temps_acces_aeroport_min"] if duree is None else duree for duree in (acces_depart_min, acces_arrivee_min))
    return acces + avion["temps_aeroport_min"] + temps_de_vol


def modes_du_bareme_de_prix(chemin=FICHIER_BAREME_PRIX):
    """Identifiants des modes qui ont un barème de prix (bareme_prix.json)."""
    with open(chemin, encoding="utf-8") as fichier:
        return list(json.load(fichier)["modes"])


def estimer_prix(mode, distance_km, chemin=FICHIER_BAREME_PRIX):
    """Fourchette de prix indicative : renvoie (prix_min, prix_max) en euros, arrondis à l'euro.

    prix = distance × prix au km du barème (bareme_prix.json, convention du projet).
    """
    with open(chemin, encoding="utf-8") as fichier:
        tranches = json.load(fichier)["modes"][mode]["tranches"]
    tranche = trouver_tranche(tranches, distance_km)
    return round(distance_km * tranche["prix_min_eur_km"]), round(distance_km * tranche["prix_max_eur_km"])


SOURCE_PRIX_BAREME = "Barème de prix au km (estimation)"


def source_du_prix(mode, chemin=FICHIER_BAREME_PRIX):
    """Texte de provenance du prix d'un mode : celui du barème, sauf si le mode a le sien (marche, vélo : gratuit)."""
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)["modes"][mode].get("source", SOURCE_PRIX_BAREME)


# --- Tracés pour la carte ---


def trace_itineraire(points, source):
    """Tracé reçu d'une source (déjà simplifié), au format du champ « trace » d'une option."""
    return {"points": points, "nature": "itineraire", "approximatif": False, "source": source}


def trace_ligne_droite(depart, arrivee):
    """Faute de tracé (repli par barème, ancienne réponse en cache) : une ligne droite, dite approximative."""
    return {
        "points": [[round(depart[0], 4), round(depart[1], 4)], [round(arrivee[0], 4), round(arrivee[1], 4)]],
        "nature": "ligne_droite",
        "approximatif": True,
        "source": "Ligne droite entre les deux villes : aucun tracé disponible",
    }


# --- Format commun ---


def construire_option(mode, distance_km, duree_min, source_distance, source_duree):
    """Fabrique une Option : le CO2 est calculé par le moteur (distance × facteur ADEME),
    le prix est une fourchette indicative tirée du barème de prix.
    """
    co2 = calculer_co2(mode, distance_km)
    prix_min, prix_max = estimer_prix(mode, distance_km)
    return Option(
        mode=mode,
        distance_km=distance_km,
        duree_min=duree_min,
        prix_min=prix_min,
        prix_max=prix_max,
        type_prix="indicatif",
        co2_kg=co2.co2_kg,
        intensite_g_pkm=co2.intensite_g_pkm,
        niveau=co2.niveau,
        incertitude=co2.incertitude_kg,
        source={
            "distance": source_distance,
            "duree": source_duree,
            "prix": source_du_prix(mode),
            "co2": co2.source,
        },
    )
