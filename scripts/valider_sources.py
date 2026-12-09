"""Vérifie que les sources de données externes répondent avec les clés du .env.

Lancement, depuis la racine du projet :

    python scripts/valider_sources.py

Quatre contrôles :

    1. Travel Impact Model (Google) : la source répond pour les vols de référence
       et ses valeurs sont plausibles (entre deux bornes en g par passager·km).
       On ne compare plus à une valeur attendue : elle change d'un jour à l'autre
       et n'est qu'indicative sur le site.
    2. OpenRouteService : distance et durée de Paris-Lyon en voiture.
    3. Impact CO2 (ADEME) : facteurs d'émission des quatre modes, comparés au
       fichier local à 2 % près. S'ils ont changé : scripts/actualiser_facteurs.py.
    4. Transitous : jusqu'à combien de jours à l'avance les horaires sont publiés
       (mesuré sur Paris-Lyon en train), comparé au réglage « horizon_jours » de
       backend/donnees/disponibilites.json. Environ une minute.

Si un test échoue, le script affiche la réponse brute de la source pour aider
à comprendre (clé refusée, quota dépassé, mauvais format...).
Les clés ne sont jamais affichées.
"""

import json
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import date as Date, timedelta
from pathlib import Path

RACINE = Path(__file__).parent.parent
sys.path.insert(0, str(RACINE))  # pour importer le code du backend
FICHIER_ENV = RACINE / ".env"
FICHIER_REFERENCE = RACINE / "backend" / "donnees" / "trajets_reference.json"
# Écart toléré entre l'API Impact CO2 et le fichier local des facteurs (2 %).
TOLERANCE_IMPACT = 0.02

# Méthode vérifiée le 2026-11-12 dans le document officiel de l'API :
# https://travelimpactmodel.googleapis.com/$discovery/rest?version=v1
URL_TIM = "https://travelimpactmodel.googleapis.com/v1/flights:computeTypicalFlightEmissions"
URL_ORS = "https://api.heigit.org/openrouteservice/v2/directions/driving-car"

# Coordonnées approximatives des centres-villes.
# Attention : OpenRouteService attend l'ordre [longitude, latitude].
PARIS = [2.3522, 48.8566]
LYON = [4.8357, 45.7640]


def lire_env(chemin=FICHIER_ENV):
    """Lit le fichier .env et renvoie un dictionnaire {NOM: valeur}."""
    cles = {}
    if not chemin.exists():
        return cles
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        nom, valeur = ligne.split("=", 1)
        cles[nom.strip()] = valeur.strip().strip("\"'")
    return cles


def envoyer_json(url, corps, entetes=None):
    """Envoie une requête POST en JSON.

    Renvoie (code HTTP, texte brut de la réponse). Ne lève pas d'erreur :
    en cas de problème réseau, le code vaut None et le texte décrit le problème.
    """
    entetes_complets = {"Content-Type": "application/json"}
    entetes_complets.update(entetes or {})
    requete = urllib.request.Request(
        url, data=json.dumps(corps).encode("utf-8"), headers=entetes_complets, method="POST"
    )
    try:
        with urllib.request.urlopen(requete, timeout=30) as reponse:
            return reponse.status, reponse.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as erreur:
        # La source a répondu, mais par un refus (401, 403, 429...). On garde son message.
        return erreur.code, erreur.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError) as erreur:
        return None, f"Pas de réponse : {erreur}"


def afficher_echec(raison, code, texte):
    print(f"  ECHEC : {raison}")
    print(f"  Code HTTP : {code}")
    print("  Réponse brute :")
    print(texte)


def tester_tim(cle):
    """Travel Impact Model : la source répond-elle, et ses valeurs sont-elles plausibles ?"""
    print("Travel Impact Model : vols de référence (réponse et plausibilité)")
    if not cle:
        print("  ECHEC : la clé TIM_API_Key est absente du fichier .env")
        return False

    # Les vols de référence et les bornes de plausibilité sont dans un fichier, pas dans ce script.
    reference = json.loads(FICHIER_REFERENCE.read_text(encoding="utf-8"))
    mini, maxi = reference["tolerances"]["tim_plausible_g_pkm"]
    trajets = reference["trajets"]

    url = URL_TIM + "?key=" + urllib.parse.quote(cle)
    corps = {"markets": [{"origin": t["origine"], "destination": t["destination"]} for t in trajets]}
    code, texte = envoyer_json(url, corps)

    if code != 200:
        afficher_echec("la source a refusé la requête", code, texte)
        return False
    try:
        vols = json.loads(texte)["typicalFlightEmissions"]
        grammes = [vol["emissionsGramsPerPax"]["economy"] for vol in vols]
    except (ValueError, KeyError, IndexError):
        # Sans estimation, la réponse arrive sans émissions. Pour ces trois grands trajets, ce serait anormal.
        afficher_echec("réponse reçue, mais sans émissions pour un des vols de référence", code, texte)
        return False

    # Plausible = la valeur, ramenée au kilomètre, reste entre deux bornes larges. Une valeur
    # hors bornes signale une erreur d'unité, un changement du modèle ou un vol avec escale.
    tout_va_bien = True
    for trajet, valeur in zip(trajets, grammes):
        par_km = valeur / trajet["distance_km"]
        plausible = mini <= par_km <= maxi
        tout_va_bien = tout_va_bien and plausible
        verdict = "OK" if plausible else "PEU PLAUSIBLE"
        print(f"  {verdict} : {trajet['nom']} ({trajet['origine']}-{trajet['destination']}) : {valeur / 1000:.0f} kg, "
              f"soit {par_km:.0f} g par passager·km (plausible entre {mini} et {maxi}) ; "
              f"relevé du {reference['releve_le']} : {trajet['co2_tim_kg']:.0f} kg, pour mémoire")
    if not tout_va_bien:
        print("  Une valeur peu plausible signale un changement du modèle ou une erreur : à examiner.")
        print("  Réponse brute :")
        print(texte)
    print(f"  Version du modèle : {json.loads(texte).get('modelVersion', {})}")
    return tout_va_bien


def tester_transitous(contact):
    """Transitous : jusqu'à combien de jours à l'avance les horaires sont-ils publiés ?

    Le site suppose un horizon (« horizon_jours » dans disponibilites.json). Au-delà, il
    relève la durée à une date plus proche. Si l'horizon réel recule, des recherches dans
    l'horizon supposé tombent sur des horaires vides ou incomplets : il faut le savoir.

    Mesure : Paris-Lyon en train, jour par jour autour de l'horizon supposé. Les horaires
    d'un jour sont dits « complets » si le trajet le plus rapide n'est pas nettement plus
    lent que dans une semaine (même écart que le site : « ecart_des_horaires_partiels »).
    """
    print("Transitous : horizon des horaires, mesuré sur Paris-Lyon en train (environ une minute)")
    if not contact:
        print("  ECHEC : TRANSITOUS_CONTACT est absent du fichier .env (Transitous demande de s'identifier)")
        return False

    from backend.adaptateurs import commun, transitous

    reglages = transitous.charger_reglages()
    horizon = reglages["horizon_jours"]
    # Cache vide, dans un dossier temporaire : on veut ce que la source répond aujourd'hui.
    vrai_cache = commun.FICHIER_CACHE
    commun.FICHIER_CACHE = Path(tempfile.mkdtemp()) / "reponses.json"

    def duree_min(jours):
        """Durée du train le plus rapide dans « jours » jours. None : aucun train. Lève ErreurSource en cas de panne."""
        jour = (Date.today() + timedelta(days=jours)).isoformat()
        donnees, _, pannes = transitous._interroger("train", PARIS, LYON, contact, jour, reglages)
        if donnees is None:
            raise pannes[0] if pannes else commun.ErreurSource("Pas de réponse de Transitous.")
        return donnees["duree_min"]

    try:
        repere = duree_min(7)
        if repere is None:
            print("  ECHEC : aucun train Paris-Lyon dans une semaine, la mesure est impossible.")
            return False
        limite = repere * (1 + reglages["ecart_des_horaires_partiels"])
        mesure, dernier_regarde = None, horizon + 10
        for jours in range(horizon - 7, dernier_regarde + 1):
            duree = duree_min(jours)
            if duree is None or duree > limite:
                etat = "aucun train" if duree is None else f"{duree:.0f} min, horaires incomplets"
                print(f"  Premier jour sans horaires complets : J+{jours} ({etat} ; repère à J+7 : {repere:.0f} min)")
                break
            mesure = jours
    except commun.ErreurSource as erreur:
        print("  ECHEC : Transitous n'a pas répondu")
        print("  Réponse brute :")
        print(f"  {str(erreur)[:500]}")
        return False
    finally:
        commun.FICHIER_CACHE = vrai_cache

    if mesure is None:
        print(f"  ALERTE : horaires déjà incomplets à J+{horizon - 7}. L'horizon réel est bien plus court que "
              f"le réglage ({horizon} jours) : baisser « horizon_jours » dans backend/donnees/disponibilites.json.")
        return False
    plus = " ou plus" if mesure == dernier_regarde else ""
    print(f"  Horizon mesuré : {mesure} jours{plus}. Réglage du site : {horizon} jours.")
    if mesure < horizon:
        print(f"  ALERTE : l'horizon a reculé. Mettre « horizon_jours » à {mesure} dans backend/donnees/disponibilites.json, "
              "puis relancer les tests.")
        return False
    if mesure >= horizon + 7:
        print("  ALERTE : l'horizon s'est allongé d'au moins une semaine. Le site fonctionne, mais « horizon_jours » "
              "pourrait être augmenté pour utiliser les vrais horaires plus loin.")
    else:
        print("  OK : l'horizon réel couvre le réglage.")
    return True


def tester_ors(cle):
    """OpenRouteService : Paris-Lyon en voiture."""
    print("OpenRouteService : Paris-Lyon en voiture")
    if not cle:
        print("  ECHEC : la clé ORS_API_Key est absente du fichier .env")
        return False

    corps = {"coordinates": [PARIS, LYON]}
    code, texte = envoyer_json(URL_ORS, corps, entetes={"Authorization": cle})

    if code != 200:
        afficher_echec("la source a refusé la requête", code, texte)
        return False
    try:
        resume = json.loads(texte)["routes"][0]["summary"]
        distance_km = resume["distance"] / 1000  # la source répond en mètres
        duree_min = resume["duration"] / 60  # la source répond en secondes
    except (ValueError, KeyError, IndexError):
        afficher_echec("réponse reçue, mais sans distance ni durée", code, texte)
        return False

    heures, minutes = divmod(round(duree_min), 60)
    print(f"  OK : {distance_km:.0f} km, {heures} h {minutes:02d} min")
    return True


def tester_impact(cle):
    """Impact CO2 (ADEME) : les facteurs de l'API sont-ils toujours ceux du fichier local ?

    Le site lit le fichier local, pas l'API. Ce contrôle interroge l'API comme le fait
    scripts/actualiser_facteurs.py, sans rien écrire, et compare à une tolérance près.
    """
    print("Impact CO2 (ADEME) : facteurs d'émission des quatre modes")
    if not cle:
        print("  ECHEC : la clé IMPACT_API_Key est absente du fichier .env")
        return False

    # Import fait ici : il charge le code du backend, dont les autres contrôles se passent.
    import actualiser_facteurs as outil

    facteurs = json.loads(outil.FICHIER_FACTEURS.read_text(encoding="utf-8"))
    avec_construction = outil.charger_methode()["options_ademe"]["construction_des_vehicules"]
    identifiants = [infos["id_impact_co2"] for infos in facteurs["modes"].values()]
    try:
        obtenus, _ = outil.actualiser(
            facteurs,
            lambda km, sans_trainees: outil.interroger(km, avec_construction, sans_trainees, identifiants, cle),
            avec_construction,
            facteurs["releve"]["date"],
        )
    except outil.commun.ErreurSource as erreur:
        print("  ECHEC : l'API n'a pas donné tous les facteurs")
        print("  Réponse brute :")
        print(f"  {erreur}")
        return False

    tout_va_bien = True
    for mode, infos in facteurs["modes"].items():
        for tranche, obtenue in zip(infos["tranches"], obtenus["modes"][mode]["tranches"]):
            local, api = tranche["facteur_g_pkm"], obtenue["facteur_g_pkm"]
            dans_la_plage = abs(api - local) <= local * TOLERANCE_IMPACT
            tout_va_bien = tout_va_bien and dans_la_plage
            verdict = "OK" if dans_la_plage else "HORS TOLÉRANCE"
            print(f"  {verdict} : {mode}, {obtenue['libelle']} : {api} g/passager·km (fichier local : {local})")
    print(f"  Fichier local récupéré le {facteurs['releve']['date']}.")
    if not tout_va_bien:
        print("  Les facteurs ont changé à la source : lancer « python scripts/actualiser_facteurs.py ».")
    return tout_va_bien


def main():
    cles = lire_env()
    if not cles:
        print(f"Attention : fichier .env introuvable ou vide ({FICHIER_ENV})")

    resultats = [
        tester_tim(cles.get("TIM_API_Key")),
        tester_ors(cles.get("ORS_API_Key")),
        tester_impact(cles.get("IMPACT_API_Key")),
        tester_transitous(cles.get("TRANSITOUS_CONTACT")),
    ]

    print()
    print(f"Bilan : {sum(resultats)} source(s) sur {len(resultats)} répondent correctement.")
    # Code de sortie 1 si au moins une source échoue : pratique pour l'automatiser plus tard.
    return 0 if all(resultats) else 1


if __name__ == "__main__":
    sys.exit(main())
