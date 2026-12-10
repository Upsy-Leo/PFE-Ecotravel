"""Tests des textes servis au visiteur (nettoyage du 10 décembre 2026).

Le site ne parle plus de l'avancement du projet : ni « à valider », ni « provisoire », ni nom
de site en attente. Il ne dit pas non plus qu'une valeur est « validée », « certifiée »,
« officielle » ou « conforme » : une convention du projet n'est pas une valeur vérifiée.

Sont contrôlés : les pages et les scripts du site, tout ce que /reference envoie (les fichiers
de configuration), et une vraie réponse de /comparer (sources simulées).
"""

import json
import re

import pytest

from backend import serveur
from backend.comparateur import comparer_voyage
from backend.tests.outils import LYON, PARIS, TestAdaptateur
from backend.tests.test_comparateur import CLES, DATE, fausses_sources

NOM_DU_SITE = "Ecotravel"

# Mentions de statut retirées du site.
STATUTS = ["à valider", "provisoire", "non vérifié", "à trancher", "à fournir", "à décider",
           "a_verifier", "a_decider", "piste_non_verifiee", "version de travail"]
# Mots qui feraient passer une convention pour une valeur vérifiée.
GARANTIES = ["validé", "certifi", "officiel", "conforme"]
# Seule exception : la mise en garde de l'option avion, qui informe le voyageur.
EXCEPTION = "vol direct non vérifié"

FRONT = serveur.DOSSIER_FRONTEND
FICHIERS = sorted([*FRONT.glob("*.html"), *FRONT.glob("*.js"), FRONT / "style.css"])


def expressions_trouvees(texte):
    # « [NOM] » est cherché tel quel : en minuscules, « [nom] » est du JavaScript ordinaire.
    ancien_nom = ["[NOM]"] if "[NOM]" in texte else []
    texte = texte.lower().replace("’", "'").replace(EXCEPTION, "")
    return ancien_nom + [mot for mot in STATUTS + GARANTIES if mot in texte]


def test_le_controle_voit_bien_les_expressions():
    # Le contrôle lui-même : il trouve ce qu'il doit trouver, et laisse passer l'exception.
    assert expressions_trouvees("Seuil À VALIDER") == ["à valider"]
    assert expressions_trouvees("Sur [NOM], valeur certifiée") == ["[NOM]", "certifi"]
    assert expressions_trouvees("Vol direct non vérifié : voir Google Flights.") == []


@pytest.mark.parametrize("fichier", FICHIERS, ids=lambda fichier: fichier.name)
def test_aucune_mention_de_statut_dans_les_fichiers_du_site(fichier):
    assert expressions_trouvees(fichier.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("page", sorted(FRONT.glob("*.html")), ids=lambda page: page.name)
def test_chaque_page_porte_le_nom_du_site(page):
    html = page.read_text(encoding="utf-8")
    titre = re.search(r"<title>(.*?)</title>", html).group(1)
    assert titre.endswith(f"· {NOM_DU_SITE}")
    pied = html[html.index("<footer"):]
    assert NOM_DU_SITE in pied


def test_le_nom_du_site_dans_la_fiche_et_le_titre_des_resultats():
    script = (FRONT / "app.js").read_text(encoding="utf-8")
    assert f"sur {NOM_DU_SITE}." in script          # fiche imprimable
    assert f"· {NOM_DU_SITE}`" in script            # titre de l'onglet après une recherche


def test_aucune_mention_de_statut_dans_reference():
    # /reference envoie les fichiers de configuration au navigateur : leurs textes sont donc servis.
    reference = serveur.lire_reference()
    for nom, contenu in reference.items():
        assert expressions_trouvees(json.dumps(contenu, ensure_ascii=False)) == [], nom


def test_les_statuts_de_la_configuration():
    reference = serveur.lire_reference()
    for nom in ("facteurs_emission", "niveaux_co2", "bareme", "bareme_prix"):
        assert reference[nom]["statut"] == "convention du projet", nom
        assert reference[nom]["decision"] == "2026-12-10", nom
    # Le facteur lui-même vient de l'ADEME : c'est une donnée de source.
    for mode, donnees in reference["facteurs_emission"]["modes"].items():
        assert donnees["statut"] == "donnée de source", mode


def test_le_budget_carbone_reste_desactive():
    budget = serveur.lire_reference()["budget_carbone"]
    assert budget["valeur_kg_par_an"] is None and budget["source"] is None
    # La page Méthode n'en parle que si la configuration donne une valeur : la ligne est cachée.
    methode = (FRONT / "methode.html").read_text(encoding="utf-8")
    assert '<li id="ligne-budget" hidden>' in methode


class TestReponseDeComparer(TestAdaptateur):
    def test_aucune_mention_de_statut_dans_une_reponse(self):
        self.simuler_sources(fausses_sources)
        reponse = comparer_voyage([{"cle": "depart", "nom": "Paris", "point": f"{PARIS[0]},{PARIS[1]}"},
                                   {"cle": "arrivee", "nom": "Lyon", "point": f"{LYON[0]},{LYON[1]}"}], DATE, CLES)
        self.assertEqual(expressions_trouvees(json.dumps(reponse, ensure_ascii=False)), [])
        # L'avertissement « Facteurs d'émission et barèmes sont provisoires » a été retiré.
        self.assertFalse(any("barèmes" in texte for texte in reponse["avertissements"]))

    def test_aucune_mention_de_statut_quand_les_sources_sont_en_panne(self):
        # Sans aucune source, tout vient du barème : ce sont les textes de repli qui sont contrôlés.
        self.simuler_sources(lambda url, donnees=None, en_tetes=None: (_ for _ in ()).throw(OSError("coupé")))
        reponse = comparer_voyage([{"cle": "depart", "nom": "Paris", "point": f"{PARIS[0]},{PARIS[1]}"},
                                   {"cle": "arrivee", "nom": "Lyon", "point": f"{LYON[0]},{LYON[1]}"}], DATE, CLES)
        self.assertEqual(expressions_trouvees(json.dumps(reponse, ensure_ascii=False)), [])
