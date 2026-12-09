"""Tests des tracés de la carte (chantier 2a) : décodage, simplification, arc, et ce que chaque option emporte."""

import json
import unittest
from unittest import mock

from backend import geometrie
from backend.adaptateurs import commun, ors, transitous
from backend.comparateur import comparer
from backend.moteur_co2 import DOSSIER_DONNEES
from backend.tests.outils import LYON, PARIS, TestAdaptateur
from backend.tests.test_comparateur import CLES, DATE, fausses_sources

# Exemple de la documentation du format (Google, « Encoded Polyline Algorithm Format »).
POLYLIGNE = "_p~iF~ps|U_ulLnnqC_mqNvxq`@"
POINTS = [[-120.2, 38.5], [-120.95, 40.7], [-126.453, 43.252]]


def encoder(points, precision=5):
    """L'inverse de geometrie.decoder_polyligne, pour fabriquer des réponses de test."""
    texte, precedent = "", (0, 0)
    for lon, lat in points:
        actuel = (round(lat * 10 ** precision), round(lon * 10 ** precision))
        for ecart in (actuel[0] - precedent[0], actuel[1] - precedent[1]):
            valeur = ~(ecart << 1) if ecart < 0 else ecart << 1
            while valeur >= 0x20:
                texte += chr((0x20 | (valeur & 0x1F)) + 63)
                valeur >>= 5
            texte += chr(valeur + 63)
        precedent = actuel
    return texte


class TestPolyligne(unittest.TestCase):
    def test_exemple_de_la_documentation(self):
        self.assertEqual(geometrie.decoder_polyligne(POLYLIGNE), POINTS)

    def test_precision_6_de_transitous(self):
        points = [[2.342868, 48.858704], [4.859421, 45.760597]]
        self.assertEqual(geometrie.decoder_polyligne(encoder(points, 6), 6), points)
        # Lue avec la mauvaise précision, la même polyligne part dix fois trop loin.
        self.assertAlmostEqual(geometrie.decoder_polyligne(encoder(points, 6), 5)[0][0], 23.42868)

    def test_polyligne_tronquee(self):
        with self.assertRaises(ValueError):
            geometrie.decoder_polyligne(POLYLIGNE[:-1] + "\x7f")
        self.assertEqual(geometrie.decoder_polyligne(""), [])


class TestSimplifier(unittest.TestCase):
    def test_les_points_alignes_sont_retires_les_coudes_gardes(self):
        points = [[0, 0], [0.5, 0.0001], [1, 0], [1, 0.5], [1, 1]]
        self.assertEqual(geometrie.simplifier(points, 1), [[0, 0], [1, 0], [1, 1]])  # tolérance : 1 km

    def test_premier_et_dernier_point_toujours_gardes(self):
        self.assertEqual(geometrie.simplifier([[0, 0], [0.001, 0.001], [0.002, 0]], 50), [[0, 0], [0.002, 0]])
        self.assertEqual(geometrie.simplifier([[0, 0], [1, 1]], 50), [[0, 0], [1, 1]])

    def test_un_long_trace_ne_fait_pas_deborder_la_pile(self):
        zigzag = [[rang * 0.001, (rang % 2) * 0.01] for rang in range(20000)]
        self.assertEqual(len(geometrie.simplifier(zigzag, 0.0001)), 20000)

    def test_alleger_suit_les_reglages(self):
        # Paris-Lyon avec 500 points en zigzag de quelques mètres autour de la ligne droite.
        points = [[PARIS[0] + (LYON[0] - PARIS[0]) * rang / 499, PARIS[1] + (LYON[1] - PARIS[1]) * rang / 499 + (rang % 2) * 0.00005] for rang in range(500)]
        allege = geometrie.alleger(points)
        self.assertEqual(len(allege), 2)
        self.assertEqual(allege[0], [round(PARIS[0], 4), round(PARIS[1], 4)])
        # Avec une tolérance nulle, tout est gardé.
        self.assertEqual(len(geometrie.alleger(points, {"tolerance_relative": 0, "tolerance_min_m": 0, "decimales": 6})), 500)

    def test_longueur(self):
        self.assertAlmostEqual(geometrie.longueur_km([PARIS, LYON, PARIS]), 2 * commun.distance_vol_oiseau_km(PARIS, LYON), places=6)


class TestArc(unittest.TestCase):
    def test_extremites_et_longueur(self):
        new_york = [-73.7789, 40.6398]
        points = geometrie.arc(PARIS, new_york)
        self.assertEqual(len(points), geometrie.charger_reglages()["traces"]["points_d_un_arc"])
        self.assertEqual(points[0], [round(PARIS[0], 4), round(PARIS[1], 4)])
        self.assertEqual(points[-1], [round(new_york[0], 4), round(new_york[1], 4)])
        self.assertAlmostEqual(geometrie.longueur_km(points), commun.distance_vol_oiseau_km(PARIS, new_york), delta=2)
        # Le plus court chemin Paris-New York passe plus au nord que les deux villes.
        self.assertGreater(max(point[1] for point in points), 50)

    def test_traversee_du_meridien_180_sans_saut(self):
        tokyo, los_angeles = [139.78, 35.55], [-118.41, 33.94]
        points = geometrie.arc(tokyo, los_angeles)
        self.assertTrue(all(abs(b[0] - a[0]) < 20 for a, b in zip(points, points[1:])))
        self.assertAlmostEqual(points[-1][0], -118.41 + 360, places=3)


def itineraire_ors(points):
    return {"routes": [{"summary": {"distance": 465000.0, "duration": 16380.0}, "geometry": encoder(points)}]}


class TestTraceDesAdaptateurs(TestAdaptateur):
    COUDE = [PARIS, [3.5, 48.0], [4.0, 46.5], LYON]

    def test_voiture_trace_garde_et_simplifie(self):
        self.simuler_reponse(itineraire_ors(self.COUDE))
        option = ors.option_voiture(PARIS, LYON, "cle")
        self.assertEqual(option.trace["nature"], "itineraire")
        self.assertFalse(option.trace["approximatif"])
        self.assertEqual(option.trace["source"], "OpenRouteService")
        self.assertEqual(option.trace["points"], [[round(lon, 4), round(lat, 4)] for lon, lat in self.COUDE])
        # Le tracé est dans le cache : une seconde demande le retrouve sans appeler la source.
        self.simuler_panne()
        self.assertEqual(ors.option_voiture(PARIS, LYON, "cle").trace["points"], option.trace["points"])

    def test_sans_geometrie_dans_la_reponse_pas_de_trace(self):
        self.simuler_reponse({"routes": [{"summary": {"distance": 465000.0, "duration": 16380.0}}]})
        self.assertIsNone(ors.option_voiture(PARIS, LYON, "cle").trace)
        option, _ = ors.option_marche_ou_velo("velo", PARIS, LYON, "cle")
        self.assertIsNone(option.trace)

    def test_le_trajet_vers_l_aeroport_ne_garde_pas_de_trace(self):
        self.simuler_reponse(itineraire_ors(self.COUDE))
        ors.duree_en_voiture(PARIS, LYON, "cle", "acces:essai")
        cache = json.loads(commun.FICHIER_CACHE.read_text(encoding="utf-8"))
        self.assertNotIn("trace", cache["ors:acces:essai"]["donnees"])

    def test_train_trace_gares_et_longueurs(self):
        gare_de_lyon, part_dieu = [2.3735, 48.8443], [4.8594, 45.7606]
        etape = lambda mode, depart, arrivee, nom_depart, nom_arrivee, duree: {  # noqa: E731
            "mode": mode, "duration": duree, "startTime": "2026-12-16T06:00:00Z",
            "from": {"name": nom_depart, "lon": depart[0], "lat": depart[1]}, "to": {"name": nom_arrivee, "lon": arrivee[0], "lat": arrivee[1]},
            "legGeometry": {"points": encoder([depart, arrivee], 6), "precision": 6, "length": 2},
        }
        self.simuler_reponse({"itineraries": [{"duration": 8400, "legs": [
            etape("WALK", PARIS, gare_de_lyon, "START", "Paris Gare de Lyon", 600),
            etape("HIGHSPEED_RAIL", gare_de_lyon, part_dieu, "Paris Gare de Lyon", "Lyon Part-Dieu", 7200),
            {**etape("WALK", part_dieu, LYON, "Lyon Part-Dieu", "END", 600), "legGeometry": {"points": "", "precision": 6, "length": 0}},
        ]}]})
        with mock.patch.object(transitous, "aujourdhui", return_value=transitous.Date(2026, 12, 9)):
            option = transitous.chercher("train", PARIS, LYON, "contact@exemple.fr", "2026-12-16").option
        self.assertEqual(option.trace["nature"], "itineraire")
        self.assertEqual(option.trace["points"][0], [round(PARIS[0], 4), round(PARIS[1], 4)])
        # La marche de la gare au centre est revenue sans point : le tracé est rattaché au centre.
        self.assertEqual(option.trace["points"][-2], [round(part_dieu[0], 4), round(part_dieu[1], 4)])
        self.assertEqual(option.trace["points"][-1], [round(LYON[0], 4), round(LYON[1], 4)])
        self.assertEqual(option.positions, [
            {"role": "depart", "sorte": "gare", "nom": "Paris Gare de Lyon", "lon": 2.3735, "lat": 48.8443},
            {"role": "arrivee", "sorte": "gare", "nom": "Lyon Part-Dieu", "lon": 4.8594, "lat": 45.7606},
        ])
        en_train = commun.distance_vol_oiseau_km(gare_de_lyon, part_dieu)
        self.assertAlmostEqual(option.trajet["longueur_mode_km"], en_train, delta=0.1)
        self.assertGreater(option.trajet["longueur_trace_km"], option.trajet["longueur_mode_km"])
        # La distance de l'option est la longueur du tracé du train, pas celle de la marche.
        self.assertAlmostEqual(option.distance_km, en_train, delta=0.1)
        self.assertEqual(option.source["distance"], "Transitous, longueur du tracé")

    def test_train_sans_trace_utilisable_distance_par_bareme(self):
        gare_de_lyon, part_dieu = [2.3735, 48.8443], [4.8594, 45.7606]
        etape = {"mode": "HIGHSPEED_RAIL", "duration": 7200, "startTime": "2026-12-16T06:00:00Z",
                 "from": {"name": "Paris Gare de Lyon", "lon": gare_de_lyon[0], "lat": gare_de_lyon[1]},
                 "to": {"name": "Lyon Part-Dieu", "lon": part_dieu[0], "lat": part_dieu[1]}}
        # Sans tracé, puis avec un tracé qui s'arrête à mi-chemin (plus court que la ligne droite entre les gares).
        a_mi_chemin = [(gare_de_lyon[0] + part_dieu[0]) / 2, (gare_de_lyon[1] + part_dieu[1]) / 2]
        for trace in (None, {"points": encoder([gare_de_lyon, a_mi_chemin], 6), "precision": 6}):
            with self.subTest(trace=bool(trace)):
                commun.FICHIER_CACHE.unlink(missing_ok=True)
                self.simuler_reponse({"itineraries": [{"duration": 7200, "legs": [{**etape, "legGeometry": trace}]}]})
                with mock.patch.object(transitous, "aujourdhui", return_value=transitous.Date(2026, 12, 9)):
                    option = transitous.chercher("train", PARIS, LYON, "contact@exemple.fr", "2026-12-16").option
                self.assertAlmostEqual(option.distance_km, commun.estimer_distance_km("train", PARIS, LYON))
                self.assertIn("Barème", option.source["distance"])


class TestTraceDansLaComparaison(TestAdaptateur):
    def options(self, sources=fausses_sources):
        self.simuler_sources(sources)
        resultat = comparer("Paris", "Lyon", DATE, CLES)
        json.dumps(resultat)
        return {option["mode"]: option for option in resultat["options"]}

    def test_chaque_option_a_un_trace(self):
        options = self.options()
        self.assertEqual(set(options), {"avion", "train", "bus", "voiture", "velo"})
        for mode, option in options.items():
            with self.subTest(mode=mode):
                self.assertGreaterEqual(len(option["trace"]["points"]), 2)
                self.assertIn(option["trace"]["nature"], ("itineraire", "arc", "ligne_droite"))
                self.assertTrue(option["trace"]["source"])

    def test_sans_trace_des_sources_ligne_droite_approximative(self):
        # Les fausses sources de ces tests ne renvoient aucune géométrie, comme un repli par barème.
        voiture = self.options()["voiture"]["trace"]
        self.assertEqual((voiture["nature"], voiture["approximatif"], len(voiture["points"])), ("ligne_droite", True, 2))
        self.assertEqual(voiture["points"], [[round(PARIS[0], 4), round(PARIS[1], 4)], [round(LYON[0], 4), round(LYON[1], 4)]])

    def test_avion_arc_entre_les_aeroports_de_la_paire_de_calcul(self):
        avion = self.options()["avion"]
        self.assertEqual((avion["trace"]["nature"], avion["trace"]["approximatif"]), ("arc", False))
        self.assertEqual([position["sorte"] for position in avion["positions"]], ["aéroport", "aéroport"])
        depart, arrivee = avion["positions"]
        self.assertEqual((depart["role"], arrivee["role"]), ("depart", "arrivee"))
        for code, position in zip(avion["aeroports"]["paire_de_calcul"], avion["positions"]):
            self.assertIn(f"({code})", position["nom"])
            self.assertIn(code, avion["trace"]["source"])
        self.assertAlmostEqual(avion["trace"]["points"][0][0], depart["lon"], places=3)
        self.assertAlmostEqual(avion["trace"]["points"][-1][1], arrivee["lat"], places=3)

    def test_sources_en_panne_toutes_les_options_en_ligne_droite(self):
        def panne(url, corps=None, entetes=None):
            if "pelias" in url:
                return fausses_sources(url, corps, entetes)
            raise commun.ErreurSource("panne simulée")

        for mode, option in self.options(panne).items():
            if mode != "avion":
                with self.subTest(mode=mode):
                    self.assertTrue(option["trace"]["approximatif"])


class TestFondDeCarte(unittest.TestCase):
    FICHIER = DOSSIER_DONNEES.parent.parent / "frontend" / "donnees" / "fond_de_carte.json"

    def test_fichier_leger_et_bien_forme(self):
        self.assertLess(self.FICHIER.stat().st_size, 500_000)
        fond = json.loads(self.FICHIER.read_text(encoding="utf-8"))
        self.assertEqual(fond["type"], "FeatureCollection")
        self.assertIn("Natural Earth", fond["source"])
        noms = {pays["properties"]["nom"] for pays in fond["features"]}
        self.assertTrue({"France", "Espagne", "Italie", "Thaïlande"} <= noms)
        for pays in fond["features"]:
            self.assertEqual(pays["geometry"]["type"], "MultiPolygon")
            for polygone in pays["geometry"]["coordinates"]:
                self.assertGreaterEqual(len(polygone[0]), 4)
                self.assertTrue(all(-180 <= lon <= 180 and -90 <= lat <= 90 for lon, lat in polygone[0]))


if __name__ == "__main__":
    unittest.main()
