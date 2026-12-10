"""Tests du serveur web lui-même : on le lance pour de bon, sur un port libre de cet ordinateur.

Aucune source extérieure n'est appelée : seules les routes locales sont demandées.
"""

import io
import json
import re
import socket
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from backend import serveur
from backend.adaptateurs import commun
from backend.tests.outils import TestAdaptateur


class TestServeur(unittest.TestCase):
    def setUp(self):
        # Port 0 : le système choisit un port libre.
        self.serveur = serveur.Serveur(("127.0.0.1", 0), serveur.Gestionnaire)
        self.port = self.serveur.server_address[1]
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()
        self.addCleanup(self.serveur.server_close)
        self.addCleanup(self.serveur.shutdown)

    def demander(self, chemin):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{chemin}", timeout=5) as reponse:
            return reponse.status, reponse.read()

    def test_page_d_accueil_et_reference(self):
        code, corps = self.demander("/")
        self.assertEqual(code, 200)
        self.assertIn(b"<form", corps)
        code, corps = self.demander("/reference")
        self.assertEqual(code, 200)
        self.assertIn("niveaux_co2", json.loads(corps))

    def test_fond_de_carte_servi_par_notre_site(self):
        # La carte (chantier 2) ne doit rien demander à un autre site : le fond est un fichier du site.
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/donnees/fond_de_carte.json", timeout=5) as reponse:
            self.assertEqual(reponse.status, 200)
            self.assertIn("json", reponse.headers["Content-Type"])
            self.assertEqual(reponse.headers["Content-Security-Policy"], "default-src 'self'")
            self.assertEqual(json.loads(reponse.read())["type"], "FeatureCollection")

    def test_carte_et_leaflet_servis_par_notre_site(self):
        for chemin, type_attendu in (("/carte.js", "javascript"), ("/leaflet/leaflet.js", "javascript"), ("/leaflet/leaflet.css", "css")):
            with self.subTest(chemin=chemin):
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{chemin}", timeout=5) as reponse:
                    self.assertEqual(reponse.status, 200)
                    self.assertIn(type_attendu, reponse.headers["Content-Type"])
        # La licence de Leaflet (BSD 2 clauses) demande de garder sa notice avec le fichier.
        self.assertIn("BSD 2-Clause", (serveur.DOSSIER_FRONTEND / "leaflet" / "LICENSE").read_text(encoding="utf-8"))
        self.assertIn("Leaflet 1.9.4", (serveur.DOSSIER_FRONTEND / "leaflet" / "leaflet.js").read_text(encoding="utf-8")[:300])

    def test_la_carte_ne_demande_rien_a_un_autre_site(self):
        # carte.js ne charge que trois fichiers, tous du site : pas de tuiles, pas de script extérieur.
        script = (serveur.DOSSIER_FRONTEND / "carte.js").read_text(encoding="utf-8")
        self.assertNotRegex(script, r"https?://(?!www\.w3\.org/2000/svg)")  # seule adresse : le nom du format SVG, jamais chargé
        self.assertEqual(set(re.findall(r'(?:href|src) = "([^"]+)"|fetch\("([^"]+)"\)', script)),
                         {("leaflet/leaflet.css", ""), ("leaflet/leaflet.js", ""), ("", "donnees/fond_de_carte.json")})
        self.assertNotIn("tileLayer", script)
        # La page charge carte.js avant app.js, qui l'appelle dès la première réponse.
        html = (serveur.DOSSIER_FRONTEND / "index.html").read_text(encoding="utf-8")
        self.assertLess(html.index('src="carte.js"'), html.index('src="app.js"'))

    def test_le_navigateur_ne_garde_pas_une_vieille_copie(self):
        # Fichiers du site comme réponses JSON : le navigateur doit revérifier à chaque fois.
        for chemin in ("/app.js", "/index.html", "/reference"):
            with self.subTest(chemin=chemin):
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{chemin}", timeout=5) as reponse:
                    self.assertEqual(reponse.headers["Cache-Control"], "no-cache")

    def test_une_connexion_muette_ne_bloque_pas_les_autres(self):
        # Les navigateurs ouvrent des connexions d'avance, sans rien y envoyer. Avec un
        # serveur qui traite une connexion à la fois, la page chargeait à l'infini
        # (constaté le 2026-11-24 dans un navigateur, pas dans celui de VS Code).
        muette = socket.create_connection(("127.0.0.1", self.port))
        self.addCleanup(muette.close)
        code, _ = self.demander("/reference")  # lèverait une erreur après 5 s si le serveur était bloqué
        self.assertEqual(code, 200)

    def test_en_tetes_de_securite(self):
        for chemin in ("/index.html", "/reference"):
            with self.subTest(chemin=chemin):
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{chemin}", timeout=5) as reponse:
                    self.assertEqual(reponse.headers["Content-Security-Policy"], "default-src 'self'")
                    self.assertEqual(reponse.headers["X-Content-Type-Options"], "nosniff")
                    self.assertEqual(reponse.headers["Referrer-Policy"], "no-referrer")

    def test_le_site_ne_charge_rien_d_un_autre_site(self):
        # Condition pour que l'en-tête « default-src 'self' » ne casse rien, et garantie de
        # vie privée : ni script ni style écrit dans la page, ni adresse extérieure chargée.
        for page in ("index.html", "methode.html", "pro.html", "accessibilite.html"):
            with self.subTest(page=page):
                html = (serveur.DOSSIER_FRONTEND / page).read_text(encoding="utf-8")
                self.assertNotRegex(html, r"<script(?![^>]*\bsrc=)")  # pas de script écrit dans la page
                self.assertNotRegex(html, r"<style|\sstyle=")
                self.assertNotRegex(html, r"(src|href)=\"(https?:)?//")

    def test_fiche_de_voyage_lien_et_impression(self):
        # Étape A : boutons « Copier le lien » et « Imprimer », confirmation lue par les lecteurs
        # d'écran, fiche réservée à l'impression, et aucune phrase d'écart écrite dans la page.
        html = (serveur.DOSSIER_FRONTEND / "index.html").read_text(encoding="utf-8")
        for morceau in ('id="copier-lien"', 'id="imprimer"', 'id="etat-lien" class="meta" role="status"', 'id="fiche"', 'for="lien-voyage"'):
            self.assertIn(morceau, html)
        style = (serveur.DOSSIER_FRONTEND / "style.css").read_text(encoding="utf-8")
        self.assertIn("@media print", style)
        script = (serveur.DOSSIER_FRONTEND / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("fois moins", script)  # la phrase d'écart vient du serveur (voyage.py)

    def test_le_journal_n_ecrit_pas_l_adresse_du_visiteur(self):
        with mock.patch("sys.stderr", new=io.StringIO()) as journal:
            self.demander("/reference")
            self.serveur.shutdown()  # la demande est entièrement traitée
        self.assertIn("GET /reference", journal.getvalue())
        self.assertNotIn("127.0.0.1", journal.getvalue())

    def test_refuse_un_port_deja_pris(self):
        with self.assertRaises(OSError):
            serveur.Serveur(("127.0.0.1", self.port), serveur.Gestionnaire)


class TestReglagesDeMiseEnLigne(unittest.TestCase):
    def ecrire_env(self, contenu):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        chemin = Path(dossier.name) / ".env"
        chemin.write_text(contenu, encoding="utf-8")
        return chemin

    def test_cles_lues_dans_le_fichier_env(self):
        chemin = self.ecrire_env("# commentaire\nORS_API_Key = 'abc'\nTIM_API_Key=def\n")
        self.assertEqual(serveur.lire_env(chemin, environnement={}), {"ORS_API_Key": "abc", "TIM_API_Key": "def"})

    def test_chez_l_hebergeur_les_variables_d_environnement_suffisent(self):
        absent = Path("fichier-qui-n-existe-pas.env")
        environnement = {"ORS_API_Key": "abc", "TRANSITOUS_CONTACT": "contact@exemple.fr", "PATH": "sans rapport"}
        self.assertEqual(
            serveur.lire_env(absent, environnement), {"ORS_API_Key": "abc", "TRANSITOUS_CONTACT": "contact@exemple.fr"}
        )

    def test_l_environnement_l_emporte_sur_le_fichier(self):
        chemin = self.ecrire_env("ORS_API_Key=du-fichier\n")
        self.assertEqual(serveur.lire_env(chemin, {"ORS_API_Key": "de-l-hebergeur"})["ORS_API_Key"], "de-l-hebergeur")

    def test_adresse_d_ecoute(self):
        self.assertEqual(serveur.lire_adresse({}), ("127.0.0.1", 8000))  # en local : fermé à Internet
        self.assertEqual(serveur.lire_adresse({"HOTE": "0.0.0.0", "PORT": "10000"}), ("0.0.0.0", 10000))

    def test_nom_de_ville_trop_long_refuse_sans_interroger_les_sources(self):
        with mock.patch.object(commun, "appeler_json") as faux_appel:
            code, reponse = serveur.repondre_a_comparer(
                {"depart": "x" * 101, "arrivee": "Lyon", "date": "2099-01-15"}, {"ORS_API_Key": "fausse-cle"}
            )
            self.assertEqual(code, 400)
            self.assertIn("100 caractères", reponse["erreur"])
            self.assertEqual(serveur.repondre_a_lieux({"texte": "x" * 101}, {"ORS_API_Key": "fausse-cle"}), (200, {"lieux": []}))
        faux_appel.assert_not_called()


class TestCachePartage(TestAdaptateur):
    def test_ecritures_simultanees_aucune_reponse_perdue(self):
        # Vingt demandes écrivent en même temps dans le cache : les vingt doivent y être.
        fils = [
            threading.Thread(target=commun.avec_repli, args=(f"essai:{numero}", lambda numero=numero: {"n": numero}))
            for numero in range(20)
        ]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join()
        cache = json.loads(commun.FICHIER_CACHE.read_text(encoding="utf-8"))
        self.assertEqual(len(cache), 20)


if __name__ == "__main__":
    unittest.main()
