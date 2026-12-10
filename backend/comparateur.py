"""Comparaison d'un voyage : pour chaque segment, une option par mode actif (liste dans donnees/modes.json).

    from backend.comparateur import comparer, comparer_voyage

    resultat = comparer("Paris", "Lyon", "2026-12-01", cles)        # un seul segment
    resultat = comparer_voyage([{"cle": "depart", "nom": "Paris"},  # plusieurs segments
                                {"cle": "etape1", "nom": "Barcelone"},
                                {"cle": "arrivee", "nom": "Madrid"}], "2026-12-01", cles)

« cles » est le dictionnaire lu dans le fichier .env (voir serveur.py) :
ORS_API_Key (obligatoire), TIM_API_Key et TRANSITOUS_CONTACT (sinon repli sur le barème).

Ce fichier ne fait aucun calcul : il appelle les adaptateurs dans l'ordre et
range leurs réponses. Le résultat est un dictionnaire prêt à être envoyé en JSON.
"""

import dataclasses
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import date as Date

from backend import geometrie, groupe, modes, reperes, voyage
from backend.adaptateurs import aeroports, commun, ors, sncf, tim, transitous
from backend.moteur_co2 import charger_facteurs, charger_libelle_sans_emission, charger_niveaux, releve_des_facteurs

# Modes dont la durée vient des horaires du jour demandé (Transitous). Pour les autres, la date ne change rien.
MODES_A_HORAIRES = ("train", "bus")


def _enumerer(noms):
    """["la voiture", "l'avion", "le vélo"] -> « la voiture, l'avion et le vélo »."""
    return noms[0] if len(noms) == 1 else f"{', '.join(noms[:-1])} et {noms[-1]}"


def avertissements(voyageurs=1):
    """Mises en garde affichées sous les résultats. La première nomme les modes actifs (modes.json).

    À plusieurs voyageurs, une mise en garde de plus dit comment le groupe est compté.
    """
    actifs = modes.identifiants_actifs()
    a_plusieurs = None
    if voyageurs > 1:
        par_vehicule = {mode: places for mode, places in groupe.charger_reglages()["places_par_vehicule"].items() if mode in actifs}
        a_plusieurs = f"Pour {voyageurs} voyageurs : le prix et le CO2 du groupe sont ceux d'une personne multipliés par {voyageurs}."
        for mode, places in par_vehicule.items():
            vehicules = groupe.nombre_de_vehicules(voyageurs, places)
            a_plusieurs += (f" Exception : {modes.article(mode)}, où l'on compte par véhicule ({places} places, convention à valider), "
                            f"soit {vehicules} véhicule{'s' if vehicules > 1 else ''} ici.")
    avec_horaires = [modes.article(mode) for mode in actifs if mode in MODES_A_HORAIRES]
    sans_horaires = [modes.article(mode) for mode in actifs if mode not in MODES_A_HORAIRES]
    date = "La date ne change aucune valeur."
    if avec_horaires:
        date = f"La date ne sert qu'à la durée pour {_enumerer(avec_horaires)}."
        if sans_horaires:
            date += f" Les prix, le CO2 et les durées des autres modes ({_enumerer(sans_horaires)}) n'en dépendent pas."
    return [
        date,
        "Les prix sont indicatifs : ce sont des fourchettes, pas des tarifs à la date demandée.",
        a_plusieurs,
        "La marche et le vélo sont comptés en temps d'effort : ni les pauses, ni les nuits, ni le dénivelé, "
        "ni l'hébergement ne sont comptés." if {"marche", "velo"} & set(actifs) else None,
        "Facteurs d'émission et barèmes sont provisoires (« à valider »).",
    ]


# Le train est proposé sur la foi de la grille des tarifs SNCF, sans horaire trouvé.
REMARQUE_GRILLE_SNCF = (
    "Liaison existante selon la grille SNCF, horaires non trouvés : la durée est une estimation "
    "par barème, et rien ne dit qu'un train circule ce jour-là."
)


class ErreurDemande(Exception):
    """La demande ne peut pas être traitée. « code » est le code HTTP à renvoyer."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def comparer_voyage(etapes, date, cles, modes_demandes=None, voyageurs=1):
    """Compare les modes de transport sur chaque segment d'un voyage.

    etapes  les lieux du voyage, dans l'ordre : au moins le départ et l'arrivée, au plus
            7 lieux (6 segments). Chaque lieu est un dictionnaire :
            {"cle": "depart", "nom": "Paris", "point": "2.34,48.85" ou None}
            - « cle » est le nom du champ du formulaire (depart, etape1..., arrivee) ;
            - « point » est la position « longitude,latitude » quand l'utilisateur a
              choisi la ville dans une liste : elle évite toute ambiguïté et un géocodage.
    date    jour du voyage, au format « 2026-12-01 »
    modes_demandes  facultatif : le mode voulu pour chaque segment (["train", "bus"]),
            tel qu'un lien partagé le décrit. Il ne change aucun calcul des options :
            il sert au voyage sélectionné (« selection » : total et phrase d'écart).
    voyageurs  nombre de voyageurs, de 1 à 9 (1 par défaut). Aucune source n'est interrogée
            en plus : les valeurs du groupe se déduisent de celles d'une personne (groupe.py).

    Renvoie un dictionnaire avec un élément par segment (ses options, ses modes sans
    option), les totaux des trois raccourcis et les réglages utiles à l'affichage.

    Si un nom désigne plusieurs villes et qu'aucune position n'est fournie, rien n'est
    comparé : la fonction renvoie {"a_preciser": {"depart": [lieux…]}} pour que le site
    pose la question.
    """
    date = (date or "").strip()
    etapes = [{**etape, "nom": (etape.get("nom") or "").strip()} for etape in etapes]
    try:
        voyageurs = groupe.lire_voyageurs(voyageurs)
    except ValueError as erreur:
        raise ErreurDemande(400, str(erreur)) from None
    if len(etapes) < 2 or not date or any(not etape["nom"] for etape in etapes):
        raise ErreurDemande(400, "Il faut les trois paramètres : depart, arrivee et date.")
    if len(etapes) - 1 > voyage.SEGMENTS_MAX:
        raise ErreurDemande(400, f"Un voyage compte au plus {voyage.SEGMENTS_MAX} segments ({voyage.SEGMENTS_MAX - 1} étapes entre le départ et l'arrivée).")
    try:
        jour = Date.fromisoformat(date)
    except ValueError:
        raise ErreurDemande(400, "La date doit être au format AAAA-MM-JJ, par exemple 2026-12-01.") from None
    if jour < transitous.aujourdhui():  # une seule définition d'« aujourd'hui » pour tout le site
        raise ErreurDemande(400, "La date du voyage est déjà passée.")

    cle_ors = cles.get("ORS_API_Key")
    if not cle_ors:
        raise ErreurDemande(503, "La clé ORS_API_Key manque dans le fichier .env : impossible de situer les villes.")

    # 1. Situer chaque lieu. S'il y a des homonymes, on s'arrête là et on demande.
    lieux, a_preciser = [], {}
    for etape in etapes:
        lieu, homonymes = _situer(etape["nom"], cle_ors, etape.get("point"))
        lieux.append(lieu)
        if lieu is None:
            a_preciser[etape["cle"]] = homonymes
    if a_preciser:
        return {"a_preciser": a_preciser, "date": date}

    # 2. Un segment entre chaque paire de lieux qui se suivent.
    paires = list(zip(lieux, lieux[1:]))
    for depart, arrivee in paires:
        if commun.distance_vol_oiseau_km([depart["lon"], depart["lat"]], [arrivee["lon"], arrivee["lat"]]) < 1:
            raise ErreurDemande(400, "Le départ et l'arrivée sont au même endroit." if len(paires) == 1
                                else f"Deux étapes qui se suivent sont au même endroit : {depart['nom']}.")

    # 3. Les segments sont calculés en même temps (3 à la fois) : chacun interroge
    #    plusieurs sources, et les faire l'un après l'autre serait long avec 6 segments.
    with ThreadPoolExecutor(max_workers=3) as fils:
        segments = list(fils.map(lambda paire: _comparer_segment(paire[0], paire[1], date, cles, voyageurs), paires))

    return {
        "etapes": lieux,
        "date": date,
        # Nombre de voyageurs, et réglage qui dit quels modes sont comptés par véhicule.
        "voyageurs": voyageurs,
        "places_par_vehicule": groupe.charger_reglages()["places_par_vehicule"],
        "segments": segments,
        # Totaux des trois raccourcis (meilleure option de chaque segment). None si un
        # segment n'a aucune option.
        "raccourcis": voyage.calculer_raccourcis(segments),
        # Voyage le plus émetteur (l'option la plus émettrice de chaque segment) : point de
        # comparaison du voyage sélectionné. None si un segment n'a aucune option.
        "plus_emetteur": voyage.calculer_plus_emetteur(segments),
        # Voyage sélectionné : les modes demandés (ou, à défaut, les moins émetteurs), leur
        # total, la phrase d'écart, et les modes demandés qui ne sont pas proposés.
        "selection": voyage.decrire_selection(segments, modes_demandes),
        "attente_entre_segments_min": voyage.charger_attente_min(),
        # Échelle A à E (lettre, libellé, seuil) et budget annuel, pour la légende de la page.
        "niveaux": charger_niveaux(),
        # Libellé d'un total de 0 kg (voyage entier à pied ou à vélo), à la place de celui du niveau A.
        "libelle_sans_emission": charger_libelle_sans_emission(),
        "budget_carbone": reperes.charger_budget(),
        # Source et date de récupération des facteurs d'émission ADEME, à afficher avec le CO2.
        "facteurs": releve_des_facteurs(),
        "avertissements": [texte for texte in avertissements(voyageurs) if texte],
        # Liste centrale des modes (nom, article, ordre d'affichage, pictogramme) : la page n'a pas la sienne.
        "modes": modes.modes_actifs(),
    }


def comparer(depart, arrivee, date, cles, point_depart=None, point_arrivee=None):
    """Compare les modes sur un trajet simple, d'une ville à une autre.

    C'est un voyage d'un seul segment : cette fonction appelle comparer_voyage et
    présente le résultat à plat ({"depart", "arrivee", "options", "sans_option"…}).
    """
    resultat = comparer_voyage(
        [{"cle": "depart", "nom": depart, "point": point_depart}, {"cle": "arrivee", "nom": arrivee, "point": point_arrivee}],
        date,
        cles,
    )
    if "a_preciser" in resultat:
        return resultat
    segment = resultat["segments"][0]
    return {
        "depart": segment["depart"],
        "arrivee": segment["arrivee"],
        "date": resultat["date"],
        "options": segment["options"],
        "niveaux": resultat["niveaux"],
        "libelle_sans_emission": resultat["libelle_sans_emission"],
        "budget_carbone": resultat["budget_carbone"],
        "sans_option": segment["sans_option"],
        "facteurs": resultat["facteurs"],
        "avertissements": resultat["avertissements"],
        "modes": resultat["modes"],
    }


def _comparer_segment(lieu_depart, lieu_arrivee, date, cles, voyageurs=1):
    """Renvoie un segment : {"depart", "arrivee", "options", "sans_option"}."""
    a = [lieu_depart["lon"], lieu_depart["lat"]]
    b = [lieu_arrivee["lon"], lieu_arrivee["lat"]]
    contact = cles.get("TRANSITOUS_CONTACT")

    def chercher_train():
        recherche = transitous.chercher("train", a, b, contact, date)
        train = recherche.option
        # La grille SNCF ne se lit que par le nom des villes, et ne contient que des gares
        # françaises : on ne la croit que pour deux villes de France (« Brest » existe aussi
        # en Biélorussie).
        en_france = _est_en_france(lieu_depart) and _est_en_france(lieu_arrivee)
        if train is None and en_france and sncf.liaison_connue(lieu_depart["ville"], lieu_arrivee["ville"]):
            # Second avis : Transitous ne trouve rien, mais la grille des tarifs SNCF
            # contient cette liaison. On propose le train, avec une durée estimée.
            train = transitous.option_par_bareme("train", a, b, "Barème (à valider) : horaires non trouvés par Transitous")
            train.remarques.append(REMARQUE_GRILLE_SNCF)
        return sncf.appliquer_tarif(train, lieu_depart["ville"], lieu_arrivee["ville"]), recherche.message

    def chercher_car():
        recherche = transitous.chercher("bus", a, b, contact, date)
        return recherche.option, recherche.message

    # Pour chaque mode que le site sait chercher : la fonction qui cherche l'option. Elle renvoie
    # l'option (ou None s'il n'y en a pas) et la raison à afficher dans ce cas.
    connues = {
        "avion": lambda: _option_avion(a, b, cles, date),
        "train": chercher_train,
        "bus": chercher_car,
        "voiture": lambda: (
            ors.option_voiture(a, b, cles["ORS_API_Key"]),
            "Pas d'itinéraire routier proposé par OpenRouteService (mer à traverser ou trajet de plus de 6 000 km).",
        ),
        # Marche et vélo : seulement sous le plafond du mode (100 et 1 500 km, disponibilites.json).
        "velo": lambda: ors.option_marche_ou_velo("velo", a, b, cles["ORS_API_Key"]),
        "marche": lambda: ors.option_marche_ou_velo("marche", a, b, cles["ORS_API_Key"]),
    }

    # Seuls les modes actifs de la liste centrale (modes.json) sont cherchés. Un mode actif
    # auquel il manque une recherche, un facteur ou un barème de prix arrête tout, avec un message clair.
    modes.verifier(connues, charger_facteurs(), commun.modes_du_bareme_de_prix())
    actifs = modes.identifiants_actifs()
    recherches = {mode: chercher for mode, chercher in connues.items() if mode in actifs}

    def chercher_sans_planter(chercher):
        try:
            return chercher()
        except Exception:
            # Une erreur imprévue sur un mode ne doit pas faire perdre les autres :
            # le détail va dans la console du serveur, et le site dit que ce mode manque.
            traceback.print_exc()
            return None, "Ce mode n'a pas pu être calculé (erreur interne, détail dans la console du serveur)."

    # Les modes sont cherchés en même temps : chacun attend surtout la réponse
    # d'une source différente, et les interroger l'un après l'autre additionnait les attentes.
    with ThreadPoolExecutor(max_workers=len(recherches)) as fils:
        resultats = list(fils.map(chercher_sans_planter, recherches.values()))
    trouvees = dict(zip(recherches, resultats))  # même ordre que « recherches »
    for option, _ in trouvees.values():
        # Pour la carte : toute option a un tracé. Sans tracé reçu d'une source (repli par
        # barème), c'est une ligne droite entre les deux villes, dite approximative.
        if option is not None and option.trace is None:
            option.trace = commun.trace_ligne_droite(a, b)
    options = [dataclasses.asdict(option) for option, _ in trouvees.values() if option is not None]
    # Nombre de voyageurs : valeurs du groupe, et part de chacun pour les modes comptés par
    # véhicule (voiture). Avant les repères, pour que le classement et les phrases de
    # comparaison portent sur les valeurs par personne du groupe.
    groupe.appliquer(options, voyageurs)
    return {
        "depart": lieu_depart,
        "arrivee": lieu_arrivee,
        # Chaque option reçoit ses repères de lecture : libellé du niveau, classement,
        # phrase de comparaison, part du budget carbone annuel (voir reperes.py).
        "options": reperes.ajouter_reperes(options),
        # Modes sans option, avec la raison : le site doit le dire plutôt que de les cacher.
        "sans_option": {mode: raison for mode, (option, raison) in trouvees.items() if option is None},
    }


def _est_en_france(lieu):
    """Dit si un lieu est en France, pour savoir si la grille des tarifs SNCF le concerne.

    Le pays vient du géocodage. Une ville choisie dans le menu n'a que son nom complet
    (« Lyon, Rhône, France ») : on lit alors la fin du nom. Sans pays connu, la réponse est non.
    """
    pays = lieu.get("pays")
    if pays is None and "," in lieu["nom"]:
        pays = lieu["nom"].split(",")[-1].strip()
    return pays == sncf.PAYS_DE_LA_GRILLE


def _lire_point(texte):
    """Lit « longitude,latitude ». Renvoie [lon, lat], ou None si le texte n'est pas une position valable."""
    try:
        lon, lat = (float(morceau) for morceau in (texte or "").split(","))
    except ValueError:
        return None
    return [lon, lat] if -180 <= lon <= 180 and -90 <= lat <= 90 else None


def _situer(ville, cle_ors, point):
    """Renvoie (lieu, None) si la ville est connue sans ambiguïté, sinon (None, homonymes)."""
    position = _lire_point(point)
    if position:
        # L'utilisateur a choisi cette ville dans une liste : son nom complet est dans « ville ».
        return {
            "nom": ville,
            "ville": ville.split(",")[0].strip(),
            "lon": position[0],
            "lat": position[1],
            "source": "OpenRouteService (ville choisie dans la liste proposée)",
        }, None

    try:
        lieux = ors.chercher_lieux(ville, cle_ors)
    except commun.ErreurSource as erreur:
        # Pas de repli possible : on ne peut pas deviner où est une ville. On dit pourquoi.
        raise ErreurDemande(
            503,
            f"Impossible de situer « {ville} » : le service qui situe les villes (OpenRouteService) "
            f"{commun.decrire_panne(erreur)}. Réessayez plus tard ; les villes déjà cherchées ces 30 derniers jours restent disponibles.",
        ) from None
    if not lieux:
        raise ErreurDemande(404, f"Ville introuvable : « {ville} ». Vérifiez l'orthographe.")
    if len(lieux) == 1:
        return lieux[0], None
    # Plusieurs villes de ce nom et aucun choix : on demande au lieu de garder la première.
    return None, lieux


def _option_avion(a, b, cles, date):
    """Cherche l'option avion entre deux villes. Renvoie (option, raison) : l'option, ou None et pourquoi.

    Le site raisonne de ville à ville : il ne sait pas de quel aéroport partent les vols.
    1. Pas d'avion si les deux villes sont trop proches (« distance_min_km »).
    2. Les aéroports proches de chaque ville (jusqu'à 5 ; les grands seulement pour un long vol).
    3. Le Travel Impact Model est interrogé sur toutes les paires. Il ne sert PAS à décider si
       un vol existe (il lui manque des vols réels), seulement à choisir les aéroports listés :
       ceux qui ont au moins une estimation avec un aéroport de l'autre ville ; tous s'il n'a
       aucune estimation. Seule exception : aucune estimation et rien que des aéroports moyens.
    4. Pour calculer la distance, le CO2 et la durée, il faut bien deux aéroports : la « paire
       de calcul » est, parmi les paires gardées, celle des aéroports principaux probables
       (aeroports.classer_par_importance). C'est une hypothèse de calcul, pas le vol réel.
    5. Pour cette paire seulement, on demande à OpenRouteService le temps de trajet
       entre chaque ville et son aéroport.
    """
    reglages = aeroports.charger_reglages()
    entre_villes_km = commun.distance_vol_oiseau_km(a, b)
    if entre_villes_km < reglages["distance_min_km"]:
        return None, (
            f"Les deux villes sont à {entre_villes_km:.0f} km à vol d'oiseau : le site ne propose pas l'avion "
            f"en dessous de {reglages['distance_min_km']} km (seuil à valider)."
        )
    long_vol = entre_villes_km > reglages["grands_seulement_au_dela_km"]
    departs = aeroports.aeroports_proches(a, grands_seulement=long_vol)
    arrivees = aeroports.aeroports_proches(b, grands_seulement=long_vol)
    sorte = "grand aéroport" if long_vol else "aéroport"
    if not departs or not arrivees:
        return None, f"Pas d'{sorte} à moins de {reglages['rayon_km']} km d'une des deux villes."
    paires = [(origine, destination) for origine in departs for destination in arrivees if origine["iata"] != destination["iata"]]
    if not paires:
        return None, "Les deux villes ont le même aéroport."

    emissions = tim.emissions_des_paires([(origine["iata"], destination["iata"]) for origine, destination in paires], cles.get("TIM_API_Key", ""))
    # Paires que la source estime (ou sur lesquelles elle n'a pas pu répondre, en cas de panne).
    estimees = [paire for paire in paires if emissions[(paire[0]["iata"], paire[1]["iata"])][0] != "inconnu"]
    if estimees:
        # Aéroports possibles : ceux qui ont au moins une estimation avec un aéroport de l'autre ville.
        possibles_depart = [aeroport for aeroport in departs if any(origine is aeroport for origine, _ in estimees)]
        possibles_arrivee = [aeroport for aeroport in arrivees if any(destination is aeroport for _, destination in estimees)]
        candidates = estimees
    else:
        # Aucune estimation. Cela ne prouve pas qu'aucun vol n'existe (Roissy-Brest, 2026-12-09) :
        # l'avion reste proposé, avec une remarque... sauf s'il n'y a en plus que des aéroports
        # moyens des deux côtés, où un vol est trop peu probable pour l'afficher.
        if not any(aeroport["grand"] for aeroport in departs + arrivees):
            codes = lambda liste: ", ".join(aeroport["iata"] for aeroport in liste)  # noqa: E731
            return None, (
                f"Les aéroports proches de ces deux villes sont tous de taille moyenne ({codes(departs)} au départ ; "
                f"{codes(arrivees)} à l'arrivée) et le Travel Impact Model n'a aucune estimation de vol entre eux : "
                "un vol est peu probable, le site ne propose pas l'avion."
            )
        possibles_depart, possibles_arrivee, candidates = departs, arrivees, paires

    # Paire de calcul : l'aéroport principal probable de chaque côté (rang 0), voir aeroports.py.
    importance_depart = aeroports.classer_par_importance(possibles_depart)
    importance_arrivee = aeroports.classer_par_importance(possibles_arrivee)
    origine, destination = min(
        candidates,
        key=lambda paire: (
            importance_depart.index(paire[0]) + importance_arrivee.index(paire[1]),
            paire[0]["eloignement_km"] + paire[1]["eloignement_km"],
        ),
    )
    _, grammes, source_tim = emissions[(origine["iata"], destination["iata"])]

    # Temps de trajet entre chaque ville et l'aéroport de la paire de calcul, en voiture (gardé
    # en cache par couple ville-aéroport). Sans réponse, le forfait du barème le remplace.
    cle_ors = cles.get("ORS_API_Key")
    rayon_ville, rayon_aeroport = reglages["rayon_route_ville_m"], reglages["rayon_route_aeroport_m"]
    acces = {
        origine["iata"]: ors.duree_en_voiture(
            a, origine["point"], cle_ors, f"acces:{commun.cle_coordonnees(a)}>{origine['iata']}", [rayon_ville, rayon_aeroport]
        ),
        destination["iata"]: ors.duree_en_voiture(
            destination["point"], b, cle_ors, f"acces:{destination['iata']}>{commun.cle_coordonnees(b)}", [rayon_aeroport, rayon_ville]
        ),
    }

    def decrire(aeroport, de_calcul):
        fiche = {
            "iata": aeroport["iata"],
            "nom": aeroport["nom"],
            "type": "grand" if aeroport["grand"] else "moyen",
            "distance_ville_km": aeroport["eloignement_km"],
            "de_calcul": de_calcul,
        }
        if de_calcul:
            minutes, source = acces[aeroport["iata"]]
            fiche["acces_min"] = minutes
            fiche["acces_source"] = source or "Forfait du barème (à valider), OpenRouteService indisponible"
        return fiche

    distance_km = commun.distance_vol_oiseau_km(origine["point"], destination["point"])
    option = tim.option_vol(
        origine["iata"], destination["iata"], distance_km, cles.get("TIM_API_Key", ""),
        emissions=(grammes, source_tim),
        details={
            "aeroports": {
                "depart": [decrire(aeroport, aeroport is origine) for aeroport in possibles_depart],
                "arrivee": [decrire(aeroport, aeroport is destination) for aeroport in possibles_arrivee],
                "paire_de_calcul": [origine["iata"], destination["iata"]],
                # False : le Travel Impact Model n'a aucune estimation, tous les aéroports proches sont listés.
                "avec_estimation": bool(estimees),
            },
            "date": date,
        },
    )
    # Pour la carte : un arc entre les deux aéroports de la paire de calcul, et leur position.
    option.trace = {
        "points": geometrie.arc(origine["point"], destination["point"]),
        "nature": "arc",
        "approximatif": False,
        "source": f"Arc entre les deux aéroports de la paire de calcul ({origine['iata']} et {destination['iata']}) : ce n'est pas la route réelle d'un vol",
    }
    option.positions = [
        {"role": role, "sorte": "aéroport", "nom": f"{aeroport['nom']} ({aeroport['iata']})",
         "lon": round(aeroport["point"][0], 5), "lat": round(aeroport["point"][1], 5)}
        for role, aeroport in (("depart", origine), ("arrivee", destination))
    ]
    return option, None
