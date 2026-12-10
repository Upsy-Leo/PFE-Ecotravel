"""Tests de la page « Pour les professionnels » (frontend/pro.html).

La page décrit la route /comparer. Ces tests vérifient que la description suit le code :
si une clé est ajoutée à la réponse ou un paramètre à la route, le test échoue tant que
la page n'en parle pas.
"""

import re

import pytest

from backend import groupe, serveur, voyage
from backend.comparateur import comparer_voyage
from backend.tests.outils import LYON, PARIS, TestAdaptateur, couper_marche_et_velo
from backend.tests.test_comparateur import CLES, DATE, fausses_sources

PAGE = (serveur.DOSSIER_FRONTEND / "pro.html").read_text(encoding="utf-8")
# Tout ce que la page écrit comme un nom de paramètre ou de clé : <code>…</code>.
NOMS_DOCUMENTES = set(re.findall(r"<code>([a-z0-9_]+)</code>", PAGE))


@pytest.fixture(autouse=True)
def quatre_premiers_modes(monkeypatch):
    couper_marche_et_velo(monkeypatch)


class TestDescriptionDeComparer(TestAdaptateur):
    def reponse(self):
        self.simuler_sources(fausses_sources)
        return comparer_voyage([{"cle": "depart", "nom": "Paris", "point": f"{PARIS[0]},{PARIS[1]}"},
                                {"cle": "arrivee", "nom": "Lyon", "point": f"{LYON[0]},{LYON[1]}"}], DATE, CLES)

    def test_chaque_cle_de_la_reponse_est_decrite(self):
        reponse = self.reponse()
        self.assertEqual(set(reponse) - NOMS_DOCUMENTES, set())
        segment = reponse["segments"][0]
        self.assertEqual(set(segment) - NOMS_DOCUMENTES, set())
        self.assertEqual(set(reponse["selection"]) - NOMS_DOCUMENTES, set())

    def test_chaque_champ_d_une_option_est_decrit(self):
        for option in self.reponse()["segments"][0]["options"]:
            with self.subTest(mode=option["mode"]):
                self.assertEqual(set(option) - NOMS_DOCUMENTES, set())
                self.assertEqual(set(option["source"]) - NOMS_DOCUMENTES, set())

    def test_parametres_et_limites_sont_ceux_du_code(self):
        # Les bornes écrites dans la page sont celles du code et de la configuration.
        for nom in ("depart", "arrivee", "date", "voyageurs", "etape1", f"etape{voyage.SEGMENTS_MAX - 1}",
                    "mode1", f"mode{voyage.SEGMENTS_MAX}", "depart_point", "etape1_point", "arrivee_point", "a_preciser"):
            self.assertIn(nom, NOMS_DOCUMENTES)
        self.assertIn(f"au plus {voyage.SEGMENTS_MAX} segments", PAGE)
        self.assertIn(f"{serveur.LONGUEUR_MAXIMUM} caractères au plus", PAGE)
        # Valeur écrite en attendant /reference : la même que dans bareme.json.
        maximum = groupe.charger_reglages()["voyageurs_max"]
        self.assertIn(f'<span id="voyageurs-max">{maximum}</span>', PAGE)
        self.assertIn(f'<span id="voyageurs-max-parametre">{maximum}</span>', PAGE)

    def test_les_codes_d_erreur_cites_existent(self):
        code, reponse = serveur.repondre_a_comparer({"depart": "Paris"}, CLES)
        self.assertEqual((code, list(reponse)), (400, ["erreur"]))
        code, _ = serveur.repondre_a_comparer({"depart": "Paris", "arrivee": "Lyon", "date": DATE, "voyageurs": "12"}, CLES)
        self.assertEqual(code, 400)


class TestMentions(TestAdaptateur):
    def test_mentions_demandees(self):
        for phrase in (
            "Démonstrateur réalisé dans le cadre d'un projet de fin d'études. Les prix sont indicatifs. "
            "Le site n'est pas destiné à un usage commercial en l'état.",
            "Ceci est une documentation, pas une API ouverte.",
            "Rien ne protège les quotas",
            "réservé aux usages non lucratifs",
            'href="methode.html#sources"',
        ):
            self.assertIn(phrase, PAGE)

    def test_ni_formulaire_ni_collecte_ni_site_exterieur(self):
        self.assertNotRegex(PAGE, r"<form|<input|<textarea|mailto:")
        self.assertNotRegex(PAGE, r"<script(?![^>]*\bsrc=)")
        self.assertNotRegex(PAGE, r"<style|\sstyle=")
        self.assertNotRegex(PAGE, r"(src|href)=\"(https?:)?//")
        script = (serveur.DOSSIER_FRONTEND / "pro.js").read_text(encoding="utf-8")
        self.assertNotRegex(script, r"https?://")

    def test_la_page_est_dans_le_menu_des_autres(self):
        for page in ("index.html", "methode.html"):
            html = (serveur.DOSSIER_FRONTEND / page).read_text(encoding="utf-8")
            self.assertIn('<li><a href="pro.html">Pour les professionnels</a></li>', html)
