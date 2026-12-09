"""Repères de lecture du CO2 : ce qui aide à comprendre un chiffre en kg.

Pour chaque option d'un trajet, ce fichier calcule :

- le libellé en mots de son niveau A à E (« très faible », « élevé »...) ;
- son classement parmi les options, de la moins à la plus émettrice ;
- une phrase de comparaison (« Émet 88 fois moins de CO₂ que l'avion sur ce trajet. ») ;
- la part d'un budget carbone annuel, si l'équipe a fourni ce budget.

    from backend.reperes import ajouter_reperes

    options = ajouter_reperes(options)     # chaque option gagne une clé « reperes »

Tout est calculé à partir des valeurs de CO2 : aucune phrase n'est écrite à la main
pour un trajet donné. Les seuils, les libellés et le budget sont dans des fichiers
de configuration (donnees/niveaux_co2.json et donnees/budget_carbone.json).
"""

import json

from backend import modes
from backend.moteur_co2 import DOSSIER_DONNEES, charger_libelle_sans_emission, charger_niveaux

FICHIER_BUDGET = DOSSIER_DONNEES / "budget_carbone.json"

# Phrase d'une option qui n'émet rien (0 kg) : on ne peut pas dire « N fois moins » que zéro.
PHRASE_SANS_EMISSION = "N'émet pas de CO₂ à l'usage."
# En dessous de cet écart (5 %), deux options sont dites « à peu près » aussi émettrices :
# la précision des facteurs ne permet pas de les départager.
ECART_NEGLIGEABLE = 1.05
# À partir du double, on parle en « fois » ; en dessous, en pourcentage, plus parlant.
SEUIL_EN_FOIS = 2
# Valeur par défaut de « budget » dans ajouter_reperes : lire le fichier de configuration.
BUDGET_DU_FICHIER = "fichier"


def charger_budget(chemin=FICHIER_BUDGET):
    """Renvoie {"valeur_kg_par_an": ..., "source": ...}, ou None si l'équipe ne l'a pas fourni.

    Il faut la valeur ET sa source : un budget sans source n'est pas affiché.
    """
    with open(chemin, encoding="utf-8") as fichier:
        budget = json.load(fichier)
    valeur, source = budget.get("valeur_kg_par_an"), budget.get("source")
    if not isinstance(valeur, (int, float)) or isinstance(valeur, bool) or valeur <= 0 or not source:
        return None
    return {"valeur_kg_par_an": valeur, "source": source}


def libelle_du_niveau(lettre, niveaux=None, co2_kg=None):
    """« A » -> « très faible » (libellés lus dans niveaux_co2.json).

    Si « co2_kg » vaut exactement 0 (marche, vélo), le libellé est « aucune émission à
    l'usage » : « très faible » serait inexact. La lettre, elle, ne change pas.
    """
    if co2_kg == 0:
        return charger_libelle_sans_emission()
    for niveau in niveaux or charger_niveaux():
        if niveau["lettre"] == lettre:
            return niveau["libelle"]
    raise ValueError(f"Niveau inconnu : « {lettre} ».")


def _ecrire_nombre(valeur):
    """Écrit un nombre à la française : 5.6 -> « 5,6 », 88.3 -> « 88 », 3.0 -> « 3 »."""
    arrondi = round(valeur) if valeur >= 10 else round(valeur, 1)
    if arrondi == int(arrondi):
        return str(int(arrondi))
    return str(arrondi).replace(".", ",")


def _ordinal(rang):
    return "1re" if rang == 1 else f"{rang}e"


def phrase_de_comparaison(option, options):
    """Compare une option aux autres, en une phrase simple. Renvoie None s'il n'y a rien à comparer.

    Chaque option est comparée à la plus émettrice du trajet ; la plus émettrice,
    elle, est comparée à la moins émettrice.
    Une option à 0 kg a sa propre phrase, et ne sert pas de point de comparaison aux
    autres (on ne divise pas par zéro) : celles-ci se comparent entre elles.
    Le nom des modes dans la phrase (« le car ») vient de la liste centrale, modes.json.
    """
    if option["co2_kg"] <= 0:
        return PHRASE_SANS_EMISSION
    emettrices = [autre for autre in options if autre["co2_kg"] > 0]
    if len(emettrices) < 2:
        return None  # aucune autre option qui émette : rien à comparer
    plus_emettrice = max(emettrices, key=lambda o: o["co2_kg"])
    moins_emettrice = min(emettrices, key=lambda o: o["co2_kg"])

    if option is plus_emettrice:
        reference = modes.article(moins_emettrice["mode"])
        rapport = option["co2_kg"] / moins_emettrice["co2_kg"]
        if rapport < ECART_NEGLIGEABLE:
            return f"Émet à peu près autant de CO₂ que {reference} sur ce trajet."
        if rapport < SEUIL_EN_FOIS:
            return f"Option la plus émettrice : {_ecrire_nombre((rapport - 1) * 100)} % de CO₂ en plus que {reference} sur ce trajet."
        return f"Option la plus émettrice : {_ecrire_nombre(rapport)} fois plus de CO₂ que {reference} sur ce trajet."

    reference = modes.article(plus_emettrice["mode"])
    rapport = plus_emettrice["co2_kg"] / option["co2_kg"]
    if rapport < ECART_NEGLIGEABLE:
        return f"Émet à peu près autant de CO₂ que {reference} sur ce trajet."
    if rapport < SEUIL_EN_FOIS:
        return f"Émet {_ecrire_nombre((1 - 1 / rapport) * 100)} % de CO₂ en moins que {reference} sur ce trajet."
    return f"Émet {_ecrire_nombre(rapport)} fois moins de CO₂ que {reference} sur ce trajet."


def phrase_de_classement(rang, nombre):
    """« 2e option sur 4, de la moins à la plus émettrice. »"""
    if nombre == 1:
        return "Seule option proposée pour ce trajet."
    if rang == 1:
        return f"1re option sur {nombre} : la moins émettrice."
    if rang == nombre:
        return f"{_ordinal(rang)} option sur {nombre} : la plus émettrice."
    return f"{_ordinal(rang)} option sur {nombre}, de la moins à la plus émettrice."


def ajouter_reperes(options, budget=BUDGET_DU_FICHIER, niveaux=None):
    """Ajoute à chaque option (dictionnaire) une clé « reperes ». Renvoie la même liste.

    options  options d'un même trajet, au format commun
    budget   budget carbone annuel {"valeur_kg_par_an", "source"}, ou None pour ne pas
             afficher ce repère ; par défaut, ce que dit le fichier budget_carbone.json
    niveaux  niveaux à utiliser à la place du fichier (utile pour les tests)
    """
    niveaux = niveaux or charger_niveaux()
    if budget == BUDGET_DU_FICHIER:
        budget = charger_budget()
    # Classement du moins au plus émetteur. Deux options à égalité ont le même rang.
    valeurs_triees = sorted(option["co2_kg"] for option in options)
    for option in options:
        rang = valeurs_triees.index(option["co2_kg"]) + 1
        option["reperes"] = {
            "niveau_libelle": libelle_du_niveau(option["niveau"], niveaux, option["co2_kg"]),
            "rang_co2": rang,
            "classement": phrase_de_classement(rang, len(options)),
            "comparaison": phrase_de_comparaison(option, options),
            # Part du budget carbone annuel, en pourcentage. None tant que le budget n'est pas fourni.
            "part_budget_pct": option["co2_kg"] / budget["valeur_kg_par_an"] * 100 if budget else None,
        }
    return options
