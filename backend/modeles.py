"""Modèles de données : format commun d'une option de transport.

Toutes les sources (OpenRouteService, Travel Impact Model, Transitous, barème)
sont ramenées à ce même format : voir le tableau « Format commun » de CLAUDE.md.

Le voyage et ses segments ne sont pas des classes : ce sont les dictionnaires renvoyés
par comparateur.comparer_voyage, prêts à partir en JSON.

    voyage  = {"etapes": [lieux], "segments": [segment, ...], "raccourcis": {...},
               "plus_emetteur": total, "selection": {"modes", "modes_refuses", "total", "ecart"}, ...}
    segment = {"depart": lieu, "arrivee": lieu, "options": [option, ...], "sans_option": {...}}

Les totaux d'un voyage (une option par segment, 6 segments au plus) sont calculés
dans voyage.py.
"""

from dataclasses import dataclass, field


@dataclass
class Option:
    """Une façon de parcourir un segment (un mode de transport).

    Une valeur à None signifie « pas encore connue ». Zéro est une vraie valeur : un prix de 0 à 0
    veut dire « gratuit », 0 kg veut dire « aucune émission à l'usage » (l'interface l'écrit ainsi).
    """

    mode: str  # identifiant d'un mode de modes.json : « avion », « train », « bus », « voiture », « velo », « marche »
    distance_km: float
    duree_min: float | None  # durée estimée, en minutes (marche et vélo : temps d'effort seul)
    prix_min: float | None  # fourchette en euros
    prix_max: float | None
    type_prix: str | None  # « reel » ou « indicatif »
    co2_kg: float  # émissions totales par passager (pour tout le groupe : voir « groupe »)
    intensite_g_pkm: float  # g CO2e par passager·km
    niveau: str  # lettre A à E
    incertitude: tuple[float, float] | None  # (CO2 minimum, CO2 maximum) en kg
    source: dict  # origine de chaque valeur : {"distance": ..., "duree": ..., "prix": ..., "co2": ...}
    # Seconde estimation du CO2 par une autre méthode, affichée pour information :
    # {"co2_kg": ..., "intensite_g_pkm": ..., "source": ...}. Elle ne sert ni au niveau
    # A-E, ni au classement, ni aux totaux. None s'il n'y en a pas.
    co2_indicatif: dict | None = None
    # Mises en garde à afficher sur l'option (par exemple : vol direct non vérifié).
    remarques: list = field(default_factory=list)
    # Trajet retenu, quand la source le décrit (train et car, d'après Transitous) :
    # {"depart": gare de départ, "arrivee": gare d'arrivée, "correspondances": nombre de
    #  changements, "heure_depart": heure du trajet retenu (temps universel),
    #  "autres_transports_min": minutes passées dans d'autres véhicules (métro, bus, RER),
    #  "date_des_horaires": jour dont les horaires ont servi, "arret": « gare » ou « arrêt »}.
    # None s'il n'y en a pas.
    trajet: dict | None = None
    # Avion : le site raisonne de ville à ville, il ne sait pas de quel aéroport partent les vols.
    # {"depart": [aéroports possibles de la ville de départ], "arrivee": [ceux de la ville d'arrivée],
    #  "paire_de_calcul": [code du départ, code de l'arrivée],
    #  "avec_estimation": False si le Travel Impact Model n'a d'estimation pour aucune paire}
    # Un aéroport : {"iata", "nom", "type": « grand » ou « moyen », "distance_ville_km",
    #  "de_calcul": True s'il fait partie de la paire qui sert à calculer distance, CO2 et durée}.
    # Les deux aéroports de la paire de calcul ont en plus "acces_min" (temps de trajet
    # ville-aéroport, None si inconnu) et "acces_source".
    aeroports: dict | None = None
    # Lien pour vérifier l'option chez un tiers : {"nom": "Google Flights", "url": ...}. None s'il n'y en a pas.
    verification: dict | None = None
    # Marche et vélo : le temps d'effort traduit en jours d'étape.
    # {"jours": 16, "heures_par_jour": 6, "texte": "98 h de marche, soit environ 16 jours à 6 h par jour"}.
    # « jours » et « texte » valent None si le trajet tient dans une journée d'effort.
    # Ni les pauses, ni les nuits, ni le dénivelé ne sont comptés. None pour les autres modes.
    effort: dict | None = None
    # Tracé à dessiner sur la carte :
    # {"points": [[longitude, latitude], …], "nature": « itineraire », « arc » ou « ligne_droite »,
    #  "approximatif": True si ce n'est qu'une ligne droite faute de tracé, "source": d'où il vient}.
    # « itineraire » : tracé reçu d'une source, simplifié. « arc » : arc entre les deux aéroports
    # de la paire de calcul (avion). « ligne_droite » : aucun tracé (repli par barème).
    trace: dict | None = None
    # Lieux utiles à placer sur la carte : gares de départ et d'arrivée (train, car), aéroports de la
    # paire de calcul (avion). [{"role": « depart » ou « arrivee », "sorte": « gare », « arrêt » ou
    # « aéroport », "nom", "lon", "lat"}]. Liste vide s'il n'y en a pas.
    positions: list = field(default_factory=list)
    # Valeurs pour tout le groupe de voyageurs (voir groupe.py) : {"voyageurs", "vehicules" (nombre
    # de véhicules pour un mode compté par véhicule, None sinon), "places_par_vehicule", "prix_min",
    # "prix_max", "co2_kg", "incertitude", "co2_indicatif_kg"}. Les autres champs de l'option restent
    # des valeurs par personne. Rempli par groupe.appliquer quand les options d'un segment sont réunies.
    groupe: dict | None = None
