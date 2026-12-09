"""Tests de la marche et du vélo (chantier 3b), avec un OpenRouteService simulé."""

import unittest
from unittest import mock

from backend import modes, reperes, voyage
from backend.adaptateurs import commun, ors
from backend.comparateur import avertissements, comparer
from backend.tests.outils import LYON, PARIS, TestAdaptateur
from backend.tests.test_comparateur import CLES, DATE, fausses_sources

VERSAILLES = [2.130122, 48.804865]  # à 17 km de Paris
GRENOBLE = [5.718545, 45.177879]  # à 94 km de Lyon
BARCELONE = [2.159592, 41.400347]  # à 830 km de Paris
BANGKOK = [100.644533, 13.881591]


def itineraire(distance_km, heures, ferry_km=0):
    """Réponse d'OpenRouteService réduite aux champs lus (mètres, secondes, « waytype » 9 = ferry)."""
    return {"routes": [{
        "summary": {"distance": distance_km * 1000, "duration": heures * 3600},
        "extras": {"waytype": {"summary": [{"value": 9, "distance": ferry_km * 1000}, {"value": 4, "distance": 1000}]}},
    }]}


class TestJoursDEtape(unittest.TestCase):
    MARCHE = {"heures_par_jour": 6, "activite": "de marche"}
    VELO = {"heures_par_jour": 5, "activite": "de vélo"}

    def test_exemple_de_l_equipe(self):
        effort = ors.decrire_effort(98.6 * 60, self.MARCHE)
        self.assertEqual(effort, {"jours": 16, "heures_par_jour": 6, "texte": "98 h de marche, soit environ 16 jours à 6 h par jour"})

    def test_moins_d_une_journee_d_effort_pas_de_jours(self):
        self.assertEqual(ors.decrire_effort(3.7 * 60, self.MARCHE), {"jours": None, "heures_par_jour": 6, "texte": None})
        self.assertIsNone(ors.decrire_effort(5 * 60, self.VELO)["jours"])  # pile une journée

    def test_un_peu_plus_d_une_journee_un_jour_au_singulier(self):
        self.assertEqual(ors.decrire_effort(6.3 * 60, self.VELO)["texte"], "6 h de vélo, soit environ 1 jour à 5 h par jour")


class TestOptionMarcheOuVelo(TestAdaptateur):
    def test_velo_valeurs_et_demande_envoyee(self):
        faux_appel = self.simuler_reponse(itineraire(553, 32.5))
        option, raison = ors.option_marche_ou_velo("velo", PARIS, LYON, "cle")

        self.assertIsNone(raison)
        self.assertEqual(faux_appel.call_args.args[0], "https://api.heigit.org/openrouteservice/v2/directions/cycling-regular")
        self.assertEqual(faux_appel.call_args.kwargs["corps"], {"coordinates": [PARIS, LYON], "extra_info": ["waytype"]})
        self.assertEqual((option.mode, round(option.distance_km), round(option.duree_min)), ("velo", 553, 1950))
        # Gratuit, aucune émission, niveau A.
        self.assertEqual((option.prix_min, option.prix_max, option.co2_kg, option.niveau), (0, 0, 0, "A"))
        self.assertEqual(option.source["prix"], "Aucun billet ni carburant à payer")
        self.assertEqual(option.source["duree"], "OpenRouteService")
        self.assertEqual(option.effort["texte"], "32 h de vélo, soit environ 6 jours à 5 h par jour")
        self.assertEqual(option.remarques, [
            "Gratuit avec votre propre vélo : ni location ni entretien ne sont comptés.",
            "Trajet de plusieurs jours : prix hors hébergement et repas.",
        ])

    def test_marche_d_une_demi_journee_sans_remarque(self):
        faux_appel = self.simuler_reponse(itineraire(18, 3.7))
        option, _ = ors.option_marche_ou_velo("marche", PARIS, VERSAILLES, "cle")
        self.assertTrue(faux_appel.call_args.args[0].endswith("/foot-walking"))
        self.assertEqual(option.remarques, [])
        self.assertIsNone(option.effort["jours"])

    def test_au_dela_du_plafond_la_source_n_est_pas_interrogee(self):
        faux_appel = self.simuler_reponse(itineraire(493, 98.6))
        cas = {("marche", tuple(LYON)): "la marche au-delà de 100 km", ("velo", tuple(BANGKOK)): "le vélo au-delà de 1500 km"}
        for (mode, arrivee), attendu in cas.items():
            with self.subTest(mode=mode):
                option, raison = ors.option_marche_ou_velo(mode, PARIS, list(arrivee), "cle")
                self.assertIsNone(option)
                self.assertIn(attendu, raison)
                self.assertIn("à vol d'oiseau", raison)
        faux_appel.assert_not_called()

    def test_plafonds_lus_dans_la_configuration(self):
        reglages = ors.charger_reglages()["marche_et_velo"]
        self.assertEqual((reglages["marche"]["plafond_vol_oiseau_km"], reglages["velo"]["plafond_vol_oiseau_km"]), (100, 1500))

    def test_marche_proposee_juste_sous_son_plafond(self):
        self.simuler_reponse(itineraire(113, 22.5))
        lyon_grenoble = commun.distance_vol_oiseau_km(LYON, GRENOBLE)
        self.assertTrue(90 < lyon_grenoble < 100)
        option, raison = ors.option_marche_ou_velo("marche", LYON, GRENOBLE, "cle")
        self.assertIsNone(raison)
        self.assertEqual(option.effort["jours"], 4)

    def test_reponse_gardee_en_cache_par_mode(self):
        faux_appel = self.simuler_reponse(itineraire(18, 3.7))
        ors.option_marche_ou_velo("marche", PARIS, VERSAILLES, "cle")
        ors.option_marche_ou_velo("marche", PARIS, VERSAILLES, "cle")
        self.assertEqual(faux_appel.call_count, 1)
        ors.option_marche_ou_velo("velo", PARIS, VERSAILLES, "cle")  # autre mode : autre demande
        ors.option_voiture(PARIS, VERSAILLES, "cle")
        self.assertEqual(faux_appel.call_count, 3)

    def test_pas_d_itineraire(self):
        refus = commun.ErreurSource("HTTP 404", corps='{"error":{"code":2009}}', code=404)
        self.simuler_sources(mock.Mock(side_effect=refus))
        option, raison = ors.option_marche_ou_velo("marche", PARIS, VERSAILLES, "cle")
        self.assertIsNone(option)
        self.assertIn("Pas d'itinéraire à pied", raison)

    def test_itineraire_surtout_en_ferry_pas_d_option(self):
        self.simuler_reponse(itineraire(440, 23.8, ferry_km=120))
        option, raison = ors.option_marche_ou_velo("velo", PARIS, LYON, "cle")
        self.assertIsNone(option)
        self.assertIn("ferry sur 120 km (27 % du trajet)", raison)

    def test_petit_ferry_option_avec_remarque(self):
        self.simuler_reponse(itineraire(500, 30, ferry_km=4))
        option, _ = ors.option_marche_ou_velo("velo", PARIS, LYON, "cle")
        self.assertTrue(option.remarques[-1].startswith("Comprend environ 4 km de ferry"))

    def test_panne_repli_sur_le_bareme_et_l_option_le_dit(self):
        self.simuler_panne()
        option, raison = ors.option_marche_ou_velo("velo", PARIS, LYON, "cle")
        self.assertIsNone(raison)
        self.assertIn("Barème", option.source["distance"])
        self.assertTrue(option.remarques[-1].startswith("Précision dégradée : OpenRouteService ne répond pas"))
        self.assertIn("itinéraire à vélo n'est pas vérifiée", option.remarques[-1])
        # Barème : vol d'oiseau × 1,4, à 17 km/h (bareme.json, à valider).
        vol = commun.distance_vol_oiseau_km(PARIS, LYON)
        self.assertAlmostEqual(option.distance_km, vol * 1.4, delta=1)
        self.assertAlmostEqual(option.duree_min, vol * 1.4 / 17 * 60, delta=1)


class TestLimiteParMinute(TestAdaptateur):
    def setUp(self):
        super().setUp()
        for remplacement in (mock.patch.object(ors, "LIMITE_ACTIVE", True), mock.patch.object(ors, "_HEURES_DES_DEMANDES", ors.collections.deque())):
            remplacement.start()
            self.addCleanup(remplacement.stop)
        limite = ors.charger_reglages()["limite"]
        self.maximum, self.reserve = limite["itineraires_par_minute_max"], limite["reserve_pour_voiture_et_aeroports"]

    def demander(self, nombre, prioritaire):
        for _ in range(nombre):
            ors._prendre_un_tour(prioritaire)

    def test_marche_et_velo_s_arretent_avant_la_voiture(self):
        self.demander(self.maximum - self.reserve, prioritaire=False)
        with self.assertRaises(commun.ErreurSource) as refus:
            ors._prendre_un_tour(prioritaire=False)
        self.assertEqual(refus.exception.code, 429)
        self.demander(self.reserve, prioritaire=True)  # la réserve reste ouverte à la voiture
        with self.assertRaises(commun.ErreurSource):
            ors._prendre_un_tour(prioritaire=True)
        self.assertEqual(ors.itineraires_de_la_derniere_minute(), self.maximum)

    def test_les_demandes_de_plus_d_une_minute_ne_comptent_plus(self):
        self.demander(self.maximum, prioritaire=True)
        with mock.patch.object(ors.time, "monotonic", return_value=ors.time.monotonic() + 61):
            ors._prendre_un_tour(prioritaire=True)  # ne lève pas
            self.assertEqual(ors.itineraires_de_la_derniere_minute(), 1)

    def test_limite_atteinte_le_velo_passe_au_bareme_sans_appeler_la_source(self):
        faux_appel = self.simuler_reponse(itineraire(553, 32.5))
        self.demander(self.maximum - self.reserve, prioritaire=False)
        option, _ = ors.option_marche_ou_velo("velo", PARIS, LYON, "cle")
        faux_appel.assert_not_called()
        self.assertIn("a atteint son quota de demandes", option.remarques[-1])
        # La voiture, elle, passe encore.
        self.assertEqual(ors.option_voiture(PARIS, LYON, "cle").source["distance"], "OpenRouteService")

    def test_une_reponse_en_cache_ne_compte_pas(self):
        self.simuler_reponse(itineraire(18, 3.7))
        for _ in range(3):
            ors.option_marche_ou_velo("marche", PARIS, VERSAILLES, "cle")
        self.assertEqual(ors.itineraires_de_la_derniere_minute(), 1)


class TestDansLaComparaison(TestAdaptateur):
    """Les six modes ensemble, sur Paris-Lyon (393 km : vélo proposé, marche au-delà de son plafond)."""

    def setUp(self):
        super().setUp()
        self.simuler_sources(fausses_sources)  # tout itinéraire : 465 km en 4 h 33
        self.resultat = comparer("Paris", "Lyon", DATE, CLES)
        self.options = {option["mode"]: option for option in self.resultat["options"]}

    def test_velo_propose_marche_annoncee_absente(self):
        self.assertEqual(set(self.options), {"avion", "train", "bus", "voiture", "velo"})
        self.assertIn("ne propose pas la marche au-delà de 100 km", self.resultat["sans_option"]["marche"])

    def test_reperes_d_une_option_sans_emission(self):
        velo = self.options["velo"]["reperes"]
        self.assertEqual(velo["niveau_libelle"], "aucune émission à l'usage")
        self.assertEqual(velo["comparaison"], "N'émet pas de CO₂ à l'usage.")
        self.assertEqual(velo["rang_co2"], 1)
        # Les autres options se comparent toujours entre elles, pas au vélo.
        self.assertIn("que l'avion", self.options["train"]["reperes"]["comparaison"])
        self.assertEqual(self.options["train"]["reperes"]["niveau_libelle"], "très faible")

    def test_la_reponse_donne_le_libelle_sans_emission(self):
        self.assertEqual(self.resultat["libelle_sans_emission"], "aucune émission à l'usage")

    def test_avertissements(self):
        textes = self.resultat["avertissements"]
        self.assertEqual(textes[0], "La date ne sert qu'à la durée pour le train et le car. Les prix, le CO2 et les durées "
                                    "des autres modes (la voiture, l'avion, le vélo et la marche) n'en dépendent pas.")
        self.assertTrue(any("temps d'effort" in texte for texte in textes))
        self.assertNotIn(None, avertissements()[:1])

    def test_sans_marche_ni_velo_pas_d_avertissement_sur_l_effort(self):
        with mock.patch.object(modes, "identifiants_actifs", return_value=["train", "bus", "voiture", "avion"]):
            textes = [texte for texte in avertissements() if texte]
        self.assertFalse(any("temps d'effort" in texte for texte in textes))
        self.assertIn("(la voiture et l'avion)", textes[0])


class TestVoyage(unittest.TestCase):
    def option(self, mode, heures, jours, co2_kg=0.0):
        return {"mode": mode, "distance_km": 100.0, "duree_min": heures * 60, "prix_min": 0, "prix_max": 0, "co2_kg": co2_kg,
                "incertitude": [co2_kg, co2_kg], "effort": {"jours": jours} if mode in ("marche", "velo") else None}

    def test_total_duree_d_effort_et_jours_d_etape(self):
        total = voyage.totaliser([self.option("velo", 32, 6), self.option("marche", 3, None), self.option("train", 2, None, 1.0)], attente_min=60)
        # La durée additionne les temps d'effort (et l'attente) ; les jours d'étape sont donnés à part.
        self.assertEqual(total["duree_min"], (32 + 3 + 2) * 60 + 120)
        self.assertEqual(total["jours_d_etape"], 6)
        self.assertEqual(total["niveau_libelle"], "très faible")

    def test_voyage_entier_sans_emission(self):
        total = voyage.totaliser([self.option("velo", 32, 6), self.option("marche", 30, 5)], attente_min=60)
        self.assertEqual((total["co2_kg"], total["niveau"], total["niveau_libelle"]), (0, "A", "aucune émission à l'usage"))
        self.assertEqual(total["jours_d_etape"], 11)

    def test_libelle_du_niveau(self):
        self.assertEqual(reperes.libelle_du_niveau("A", co2_kg=0), "aucune émission à l'usage")
        self.assertEqual(reperes.libelle_du_niveau("A", co2_kg=0.2), "très faible")
        self.assertEqual(reperes.libelle_du_niveau("A"), "très faible")


if __name__ == "__main__":
    unittest.main()
