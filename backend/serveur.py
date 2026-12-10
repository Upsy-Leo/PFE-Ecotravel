"""Serveur web local du comparateur.

Lancement, depuis la racine du projet :

    python -m backend.serveur

Puis, dans un navigateur :

    http://localhost:8000/index.html?depart=Paris&arrivee=Lyon&date=2026-12-01

- /comparer renvoie, pour chaque segment du voyage, les options en JSON ; ou la liste
  des villes homonymes à départager (la position choisie revient alors dans
  depart_point, etape1_point... ou arrivee_point). Un voyage avec étapes s'écrit
  ?depart=Paris&etape1=Barcelone&arrivee=Madrid&date=2026-12-01 ; mode1=train&mode2=bus
  (facultatif) dit quel mode est choisi pour chaque segment, comme dans un lien partagé ;
  voyageurs=3 (facultatif, de 1 à 9) calcule pour un groupe ;
- /lieux?texte=Bre renvoie les villes proposées pendant la frappe ;
- /reference renvoie les facteurs, seuils et barèmes (pour la page « Méthode et limites ») ;
- toute autre adresse sert les fichiers du dossier frontend/ (index.html, style.css, app.js).

Par défaut, le serveur n'écoute que sur cet ordinateur (127.0.0.1, port 8000).
Chez un hébergeur, deux variables d'environnement changent cela :

    HOTE=0.0.0.0    écouter les demandes venues d'Internet
    PORT=10000      le port imposé par l'hébergeur (beaucoup le fournissent eux-mêmes)

Les clés d'API se lisent dans le fichier .env (en local) ou dans les variables
d'environnement (chez l'hébergeur). Elles restent ici, côté serveur : elles ne sont
jamais envoyées au navigateur.

Le serveur web est celui fourni avec Python : suffisant pour développer, pour des
tests utilisateurs et pour une soutenance, pas pour un site très fréquenté.
"""

import json
import os
import sys
import traceback
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from backend import modes
from backend.adaptateurs import ors
from backend.comparateur import ErreurDemande, comparer_voyage
from backend.voyage import SEGMENTS_MAX

RACINE = Path(__file__).parent.parent
FICHIER_ENV = RACINE / ".env"
DOSSIER_FRONTEND = RACINE / "frontend"
ADRESSE_LOCALE = "127.0.0.1"
PORT_LOCAL = 8000
LETTRES_MINIMUM = 3  # nombre de lettres à partir duquel des villes sont proposées
LONGUEUR_MAXIMUM = 100  # nombre de caractères acceptés pour un nom de ville
# Les variables attendues, dans .env ou dans l'environnement de l'hébergeur.
# Attention : chez un hébergeur (Linux), majuscules et minuscules comptent.
VARIABLES = ("TIM_API_Key", "ORS_API_Key", "IMPACT_API_Key", "TRANSITOUS_CONTACT")
# En-têtes de sécurité envoyés avec chaque réponse.
ENTETES_DE_SECURITE = {
    # Le navigateur ne charge que ce qui vient du site lui-même : ni script, ni police,
    # ni image d'un autre site. C'est aussi une garantie de vie privée (aucun traceur).
    "Content-Security-Policy": "default-src 'self'",
    "X-Content-Type-Options": "nosniff",  # ne pas deviner le type d'un fichier
    "Referrer-Policy": "no-referrer",  # les autres sites ne savent pas d'où vient le visiteur
}


def lire_env(chemin=FICHIER_ENV, environnement=None):
    """Renvoie les clés et réglages sous la forme {NOM: valeur}. Ne jamais l'afficher.

    Deux endroits sont lus : le fichier .env (en local), puis les variables
    d'environnement (chez l'hébergeur), qui l'emportent si les deux existent.
    """
    environnement = os.environ if environnement is None else environnement
    cles = {}
    if chemin.exists():
        for ligne in chemin.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if not ligne or ligne.startswith("#") or "=" not in ligne:
                continue
            nom, valeur = ligne.split("=", 1)
            cles[nom.strip()] = valeur.strip().strip("\"'")
    for nom in VARIABLES:
        if environnement.get(nom):
            cles[nom] = environnement[nom]
    return cles


def repondre_a_comparer(parametres, cles):
    """Traite une demande /comparer. Renvoie (code HTTP, dictionnaire à envoyer en JSON)."""
    # Les lieux du voyage, dans l'ordre : départ, étapes facultatives (etape1 à etape5),
    # arrivée. Une étape laissée vide est ignorée.
    champs = ["depart"] + [f"etape{numero}" for numero in range(1, SEGMENTS_MAX)] + ["arrivee"]
    etapes = [
        {"cle": champ, "nom": parametres.get(champ), "point": parametres.get(f"{champ}_point")}
        for champ in champs
        if champ in ("depart", "arrivee") or (parametres.get(champ) or "").strip()
    ]
    if any(len(etape["nom"] or "") > LONGUEUR_MAXIMUM for etape in etapes):
        return 400, {"erreur": f"Un nom de ville ne peut pas dépasser {LONGUEUR_MAXIMUM} caractères."}
    # Mode voulu pour chaque segment (mode1 à mode6), tel que l'écrit un lien partagé.
    # Facultatif : sans lui, le voyage sélectionné est le moins émetteur.
    modes_demandes = [(parametres.get(f"mode{numero}") or "").strip() or None for numero in range(1, len(etapes))]
    try:
        # « voyageurs » (1 à 9, 1 par défaut) : une valeur fausse est refusée avec un message clair.
        return 200, comparer_voyage(etapes, parametres.get("date"), cles, modes_demandes, parametres.get("voyageurs"))
    except ErreurDemande as erreur:
        return erreur.code, {"erreur": str(erreur)}
    except Exception:
        # Erreur imprévue : le détail va dans la console du serveur, pas au navigateur.
        traceback.print_exc()
        return 500, {"erreur": "Erreur interne du serveur. Le détail est dans la console du serveur."}


def repondre_a_lieux(parametres, cles):
    """Traite une demande /lieux?texte=Bre : villes proposées pendant la frappe."""
    texte = (parametres.get("texte") or "").strip()
    # Moins de 3 lettres : trop de villes possibles, on n'interroge pas la source (quota).
    if not LETTRES_MINIMUM <= len(texte) <= LONGUEUR_MAXIMUM or not cles.get("ORS_API_Key"):
        return 200, {"lieux": []}
    try:
        lieux = ors.suggerer_lieux(texte, cles["ORS_API_Key"])
    except Exception:
        traceback.print_exc()
        lieux = None
    if lieux is None:
        # Pas de propositions, mais la saisie reste possible : la page le dit à l'utilisateur.
        return 200, {"lieux": [], "indisponible": True}
    return 200, {"lieux": lieux}


def lire_reference():
    """Fichiers de configuration affichés par la page « Méthode et limites ».

    La page lit les facteurs, les seuils et les barèmes ici plutôt que de les
    recopier : si l'équipe change une valeur dans un fichier JSON, la page suit.
    """
    donnees = RACINE / "backend" / "donnees"
    reference = {
        nom: json.loads((donnees / f"{nom}.json").read_text(encoding="utf-8"))
        for nom in ("facteurs_emission", "niveaux_co2", "bareme", "bareme_prix", "methode", "trajets_reference", "budget_carbone", "disponibilites")
    }
    # Liste centrale des modes actifs, dans l'ordre d'affichage : la page n'a pas la sienne.
    reference["modes"] = modes.modes_actifs()
    return reference


class Gestionnaire(SimpleHTTPRequestHandler):
    # Une connexion qui n'envoie rien est fermée au bout de 30 secondes : sur Internet,
    # elles s'accumuleraient sinon.
    timeout = 30

    def __init__(self, *arguments, **options):
        super().__init__(*arguments, directory=str(DOSSIER_FRONTEND), **options)

    def log_message(self, format, *arguments):
        # Journal du serveur : l'heure et la demande, **sans l'adresse IP du visiteur**
        # (le serveur fourni avec Python l'écrit par défaut). Le site n'enregistre ainsi
        # aucune donnée personnelle ; voir « Vie privée » dans README.md.
        print(f"[{self.log_date_time_string()}] {format % arguments}", file=sys.stderr)

    def end_headers(self):
        # « no-cache » : le navigateur doit vérifier à chaque fois que sa copie est à jour.
        # Sans cela, il peut garder un vieil app.js pendant des heures et l'utiliser avec
        # un serveur plus récent (constaté le 2026-11-24 : menu absent, comparaison en erreur).
        self.send_header("Cache-Control", "no-cache")
        for nom, valeur in ENTETES_DE_SECURITE.items():
            self.send_header(nom, valeur)
        super().end_headers()

    def do_GET(self):
        adresse = urllib.parse.urlsplit(self.path)
        if adresse.path == "/comparer":
            # parse_qsl décode « depart=Paris&arrivee=Lyon » en {"depart": "Paris", "arrivee": "Lyon"}.
            parametres = dict(urllib.parse.parse_qsl(adresse.query))
            code, reponse = repondre_a_comparer(parametres, lire_env())
        elif adresse.path == "/lieux":
            code, reponse = repondre_a_lieux(dict(urllib.parse.parse_qsl(adresse.query)), lire_env())
        elif adresse.path == "/reference":
            code, reponse = 200, lire_reference()
        else:
            return super().do_GET()  # fichiers du site

        # Sans retours à la ligne ni espaces : avec les tracés de la carte, une réponse mise en
        # forme pèserait presque le double (un point par ligne). Les outils du navigateur
        # (F12, onglet Réseau) la remettent en forme pour la lire.
        corps = json.dumps(reponse, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)


class Serveur(ThreadingHTTPServer):
    """Serveur qui traite chaque connexion à part.

    Un navigateur ouvre souvent des connexions d'avance, sans rien y envoyer tout de
    suite. Un serveur qui traite une connexion à la fois reste bloqué sur l'une d'elles
    et ne répond plus à personne : la page « charge à l'infini ». Ici, chaque connexion
    a son propre fil d'exécution (les écritures du cache sont protégées par un verrou,
    voir adaptateurs/commun.py).
    """

    daemon_threads = True  # les connexions en attente ne retiennent pas l'arrêt du serveur
    # Refuser de démarrer si le port est déjà pris : sous Windows, deux serveurs pouvaient
    # sinon écouter sur le même port, et on ne savait plus lequel répondait.
    allow_reuse_address = False


def lire_adresse(environnement=None):
    """Renvoie (hôte, port) : ceux de l'hébergeur s'il les fournit, sinon ceux du travail en local."""
    environnement = os.environ if environnement is None else environnement
    return environnement.get("HOTE") or ADRESSE_LOCALE, int(environnement.get("PORT") or PORT_LOCAL)


def main():
    hote, port = lire_adresse()
    try:
        serveur = Serveur((hote, port), Gestionnaire)
    except OSError:
        print(f"Le port {port} est déjà utilisé : un autre serveur tourne sans doute déjà. Arrêtez-le (Ctrl+C) puis relancez.")
        return
    if hote == ADRESSE_LOCALE:
        print(f"Serveur lancé : http://localhost:{port}/")
    else:
        print(f"Serveur lancé sur {hote}, port {port} (ouvert à Internet).")
    manquantes = [nom for nom in ("ORS_API_Key", "TRANSITOUS_CONTACT", "TIM_API_Key") if not lire_env().get(nom)]
    if manquantes:  # on écrit les noms, jamais les valeurs
        print(f"Attention, variables absentes : {', '.join(manquantes)}. Voir README.md.")
    print("Ctrl+C pour l'arrêter.")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("Serveur arrêté.")


if __name__ == "__main__":
    main()
