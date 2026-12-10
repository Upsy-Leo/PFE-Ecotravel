"""Voyage en plusieurs segments : totaux et raccourcis.

Vocabulaire :
- une étape est un lieu (Paris, Barcelone, Madrid) ;
- un segment est le trajet entre deux étapes qui se suivent (Paris → Barcelone) ;
- un voyage est la suite des segments ; l'utilisateur choisit un mode par segment.

    from backend.voyage import totaliser, calculer_raccourcis

    total = totaliser([option_du_segment_1, option_du_segment_2])
    raccourcis = calculer_raccourcis(segments)
    selection = decrire_selection(segments, ["train", "bus"])   # total, phrase d'écart

Règle du format commun : le prix, la durée et le CO2 s'additionnent d'un segment à
l'autre. Seule la durée ajoute un terme : un temps d'attente entre deux segments,
lu dans donnees/bareme.json (convention du projet).

Les options sont des dictionnaires au format commun (voir modeles.py).
"""

from backend import groupe, modes, reperes
from backend.adaptateurs import commun
from backend.moteur_co2 import charger_niveaux, trouver_niveau

# Plafond du premier produit : 6 segments, donc 7 lieux (départ, 5 étapes, arrivée).
SEGMENTS_MAX = 6

# Les trois raccourcis : pour chacun, la valeur à rendre la plus petite possible.
# Le prix étant une fourchette, « le moins cher » compare le milieu des fourchettes.
CRITERES = {
    "moins_emetteur": lambda option: option["co2_kg"],
    "plus_rapide": lambda option: option["duree_min"],
    "moins_cher": lambda option: (option["prix_min"] + option["prix_max"]) / 2,
}


def charger_attente_min():
    """Temps d'attente compté entre deux segments, en minutes (bareme.json, convention du projet)."""
    return commun.charger_reglages_voyage()["attente_entre_segments_min"]


def totaliser(options, attente_min=None, niveaux=None, budget=reperes.BUDGET_DU_FICHIER):
    """Additionne les options choisies, une par segment. Renvoie le total du voyage.

    options      une option par segment, dans l'ordre du voyage
    attente_min  temps d'attente entre deux segments ; par défaut, celui du barème
    """
    if not options:
        raise ValueError("Il faut au moins une option pour calculer un total.")
    if attente_min is None:
        attente_min = charger_attente_min()
    niveaux = niveaux or charger_niveaux()
    if budget == reperes.BUDGET_DU_FICHIER:
        budget = reperes.charger_budget()

    distance_km = sum(option["distance_km"] for option in options)
    co2_kg = sum(option["co2_kg"] for option in options)
    # Une attente entre chaque paire de segments : aucune pour un seul segment.
    attente_totale_min = attente_min * (len(options) - 1)
    # La fourchette du total n'existe que si chaque segment a la sienne.
    incertitude = None
    if all(option["incertitude"] for option in options):
        incertitude = [sum(option["incertitude"][0] for option in options), sum(option["incertitude"][1] for option in options)]
    # Niveau du voyage entier : l'intensité moyenne, pas la moyenne des lettres.
    # Sans distance (départ et arrivée au même endroit), il n'y a pas d'intensité à calculer : 0.
    intensite_g_pkm = co2_kg / distance_km * 1000 if distance_km > 0 else 0.0
    niveau = trouver_niveau(intensite_g_pkm, niveaux)
    # Marche et vélo : jours d'étape des segments qui durent plus d'une journée d'effort.
    jours_d_etape = sum((option.get("effort") or {}).get("jours") or 0 for option in options)
    return {
        "modes": [option["mode"] for option in options],
        "distance_km": distance_km,
        "duree_min": sum(option["duree_min"] for option in options) + attente_totale_min,
        "attente_totale_min": attente_totale_min,
        # La durée ci-dessus additionne des temps d'effort (marche, vélo) : elle ne compte pas les
        # nuits. Ce nombre de jours d'étape le rappelle à l'affichage (0 s'il n'y en a pas).
        "jours_d_etape": jours_d_etape,
        "prix_min": sum(option["prix_min"] for option in options),
        "prix_max": sum(option["prix_max"] for option in options),
        "co2_kg": co2_kg,
        "intensite_g_pkm": intensite_g_pkm,
        "niveau": niveau,
        "niveau_libelle": reperes.libelle_du_niveau(niveau, niveaux, co2_kg),
        "incertitude": incertitude,
        "part_budget_pct": co2_kg / budget["valeur_kg_par_an"] * 100 if budget else None,
        # Les mêmes sommes pour tout le groupe de voyageurs (prix, CO2, fourchette). Tout ce
        # qui précède est par personne : le niveau et la part du budget le restent.
        "groupe": groupe.additionner(options),
    }


def calculer_raccourcis(segments, attente_min=None):
    """Renvoie {"moins_emetteur": total, "plus_rapide": total, "moins_cher": total}.

    Pour chaque raccourci, on prend la meilleure option de chaque segment : inutile
    d'essayer toutes les combinaisons, puisque les valeurs s'additionnent.
    Renvoie None si un segment n'a aucune option : le voyage ne peut pas être totalisé.
    """
    if any(not segment["options"] for segment in segments):
        return None
    return {
        nom: totaliser([min(segment["options"], key=critere) for segment in segments], attente_min)
        for nom, critere in CRITERES.items()
    }


# --- Voyage sélectionné : modes demandés, écart avec le voyage le plus émetteur ---


def calculer_plus_emetteur(segments, attente_min=None):
    """Total du voyage le plus émetteur : l'option la plus émettrice de chaque segment.

    Même principe que les raccourcis (les valeurs s'additionnent, inutile d'essayer toutes
    les combinaisons). Ce n'est pas un raccourci proposé à l'écran : il sert de point de
    comparaison. Renvoie None si un segment n'a aucune option.
    """
    if any(not segment["options"] for segment in segments):
        return None
    return totaliser([max(segment["options"], key=CRITERES["moins_emetteur"]) for segment in segments], attente_min)


def decrire_modes(identifiants):
    """["avion", "voiture"] -> « l'avion, puis la voiture » (noms lus dans modes.json)."""
    return ", puis ".join(modes.article(identifiant) for identifiant in identifiants)


def phrase_d_ecart(total, plus_emetteur, moins_emetteur):
    """Compare le voyage sélectionné au voyage le plus émetteur, en une phrase factuelle.

    Mêmes règles que les phrases des options (reperes.py) : « N fois moins » à partir du
    double, un pourcentage en dessous, « à peu près autant » sous 5 % d'écart.
    - Un voyage à 0 kg (marche ou vélo partout) a la phrase des émissions nulles : on ne
      calcule pas de rapport avec zéro.
    - Le voyage le plus émetteur, lui, est comparé au moins émetteur.
    Renvoie None s'il n'y a rien à comparer (une seule combinaison possible).
    La phrase constate un écart : elle ne recommande rien.
    """
    co2 = total["co2_kg"]
    if co2 <= 0:
        return reperes.PHRASE_SANS_EMISSION
    # Un seul segment : on compare des options, pas des voyages.
    if len(total["modes"]) > 1:
        le_plus, le_moins, titre = "le voyage le plus émetteur", "le voyage le moins émetteur", "Voyage le plus émetteur"
    else:
        le_plus, le_moins, titre = "l'option la plus émettrice", "l'option la moins émettrice", "Option la plus émettrice"
    presque = 1 - 1e-9  # deux additions des mêmes valeurs peuvent différer d'un cheveu
    if co2 >= plus_emetteur["co2_kg"] * presque:
        # Le voyage sélectionné est le plus émetteur : on le compare au moins émetteur.
        if moins_emetteur["co2_kg"] >= co2 * presque:
            return None  # tous les voyages possibles émettent autant
        reference = f"{le_moins} ({decrire_modes(moins_emetteur['modes'])})"
        if moins_emetteur["co2_kg"] <= 0:
            return f"{titre} parmi les modes proposés ; {reference} n'émet pas de CO₂ à l'usage."
        rapport = co2 / moins_emetteur["co2_kg"]
        if rapport < reperes.ECART_NEGLIGEABLE:
            return f"Émet à peu près autant de CO₂ que {reference}."
        if rapport < reperes.SEUIL_EN_FOIS:
            return f"{titre} parmi les modes proposés : {reperes.ecrire_nombre((rapport - 1) * 100)} % de CO₂ en plus que {reference}."
        return f"{titre} parmi les modes proposés : {reperes.ecrire_nombre(rapport)} fois plus de CO₂ que {reference}."

    reference = f"{le_plus} ({decrire_modes(plus_emetteur['modes'])})"
    rapport = plus_emetteur["co2_kg"] / co2
    if rapport < reperes.ECART_NEGLIGEABLE:
        return f"Émet à peu près autant de CO₂ que {reference}."
    if rapport < reperes.SEUIL_EN_FOIS:
        return f"Émet {reperes.ecrire_nombre((1 - 1 / rapport) * 100)} % de CO₂ en moins que {reference}."
    return f"Émet {reperes.ecrire_nombre(rapport)} fois moins de CO₂ que {reference}."


def decrire_selection(segments, modes_demandes=None, attente_min=None):
    """Le voyage sélectionné : un mode par segment, son total et sa phrase d'écart.

    modes_demandes  un identifiant de mode par segment (ceux d'un lien partagé), ou None
                    pour un segment sans demande. Une liste trop courte est complétée.

    Choix par défaut, celui de la page :
    - voyage à étapes : le mode le moins émetteur de chaque segment ;
    - trajet simple (un seul segment) : aucun mode. La page montre toutes les options,
      et l'utilisateur en retient une s'il le veut.
    Si un mode demandé n'est pas proposé pour un segment, le choix par défaut est gardé
    et « modes_refuses » le dit en une phrase par segment.

    Sans mode sur un trajet simple, « modes » vaut [None], « total » et « ecart » None.
    Renvoie None si un segment n'a aucune option (pas de total possible).
    """
    if any(not segment["options"] for segment in segments):
        return None
    modes_demandes = list(modes_demandes or [])
    modes_demandes += [None] * (len(segments) - len(modes_demandes))
    connus = {mode["id"] for mode in modes.charger_modes()}
    trajet_simple = len(segments) == 1

    options, refuses = [], []
    for segment, demande in zip(segments, modes_demandes):
        par_defaut = None if trajet_simple else min(segment["options"], key=CRITERES["moins_emetteur"])
        choisie = next((option for option in segment["options"] if option["mode"] == demande), None)
        if demande and choisie is None:
            trajet = ""
            if segment.get("depart") and segment.get("arrivee"):
                trajet = f" pour {segment['depart']['ville']} → {segment['arrivee']['ville']}"
            # Un identifiant qui n'est pas dans modes.json n'est pas recopié dans la phrase.
            quoi = modes.article(demande) if demande in connus else "un mode inconnu"
            suite = "Aucun mode n'est retenu." if par_defaut is None else f"Le choix par défaut ({modes.article(par_defaut['mode'])}) est gardé."
            refuses.append(
                f"Le lien demandait {quoi}{trajet} : ce mode n'est pas proposé pour ce {'trajet' if trajet_simple else 'segment'}. {suite}"
            )
        options.append(choisie or par_defaut)

    if any(option is None for option in options):
        return {"modes": [None], "modes_refuses": refuses, "total": None, "ecart": None}
    total = totaliser(options, attente_min)
    plus_emetteur = calculer_plus_emetteur(segments, attente_min)
    moins_emetteur = totaliser([min(segment["options"], key=CRITERES["moins_emetteur"]) for segment in segments], attente_min)
    return {
        "modes": total["modes"],
        "modes_refuses": refuses,
        "total": total,
        "ecart": phrase_d_ecart(total, plus_emetteur, moins_emetteur),
    }
