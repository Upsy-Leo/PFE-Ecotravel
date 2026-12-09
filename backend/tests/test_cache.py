"""Tests de la durée de vie du cache.

Règle : une vraie réponse est gardée 30 jours ; une réponse « rien trouvé »
(pas de trajet, pas de route, vol inconnu, ville inconnue) n'est gardée que 24 heures
et ne sert jamais de secours en cas de panne.
"""

import http.client
from datetime import date, timedelta
import io
import unittest
import urllib.error
from unittest import mock

from backend.adaptateurs import commun, ors, tim, transitous
from backend.tests.outils import LYON, PARIS, TestAdaptateur

AUCUN_TRAJET = {"itineraries": []}
UN_TRAIN = {"itineraries": [{"duration": 8400, "legs": [{"mode": "HIGHSPEED_RAIL"}]}]}
CONTACT = "contact@exemple.fr"
# Une date proche : dans l'horizon de Transitous, « rien trouvé » veut dire « aucun trajet »
# (au-delà, l'adaptateur relance la recherche sur une autre date : voir test_transitous.py).
DANS_UNE_SEMAINE = (date.today() + timedelta(days=7)).isoformat()


class TestDureeDeVieDuCache(TestAdaptateur):
    def test_pas_de_trajet_garde_moins_d_un_jour(self):
        faux_appel = self.simuler_reponse(AUCUN_TRAJET)
        self.assertIsNone(transitous.option_train(PARIS, LYON, CONTACT, DANS_UNE_SEMAINE))
        # Dans la foulée : la question n'est pas reposée.
        self.assertIsNone(transitous.option_train(PARIS, LYON, CONTACT, DANS_UNE_SEMAINE))
        self.assertEqual(faux_appel.call_count, 1)

    def test_pas_de_trajet_redemande_apres_deux_jours(self):
        # Cas réel visé : des horaires pas encore publiés le premier jour, publiés ensuite.
        self.simuler_reponse(AUCUN_TRAJET)
        self.assertIsNone(transitous.option_train(PARIS, LYON, CONTACT, DANS_UNE_SEMAINE))
        self.vieillir_cache(jours=2)

        faux_appel = self.simuler_reponse(UN_TRAIN)
        option = transitous.option_train(PARIS, LYON, CONTACT, DANS_UNE_SEMAINE)
        self.assertEqual(faux_appel.call_count, 1)  # la source est réinterrogée
        self.assertAlmostEqual(option.duree_min, 140.0)
        self.assertEqual(option.source["duree"], "Transitous")  # réponse fraîche, pas le cache

    def test_vraie_reponse_toujours_gardee_trente_jours(self):
        faux_appel = self.simuler_reponse(UN_TRAIN)
        transitous.option_train(PARIS, LYON, CONTACT, DANS_UNE_SEMAINE)
        self.vieillir_cache(jours=2)
        option = transitous.option_train(PARIS, LYON, CONTACT, DANS_UNE_SEMAINE)
        self.assertEqual(faux_appel.call_count, 1)  # servie par le cache
        self.assertIn("cache du", option.source["duree"])

    def test_vieille_absence_jamais_utilisee_en_secours(self):
        # « Pas de train » d'il y a deux jours, puis panne : on ne ressort pas la vieille
        # absence, on estime avec le barème et on le dit.
        self.simuler_reponse(AUCUN_TRAJET)
        transitous.option_train(PARIS, LYON, CONTACT, DANS_UNE_SEMAINE)
        self.vieillir_cache(jours=2)

        self.simuler_panne()
        option = transitous.option_train(PARIS, LYON, CONTACT, DANS_UNE_SEMAINE)
        self.assertIsNotNone(option)
        self.assertIn("Barème", option.source["duree"])

    def test_vieille_vraie_reponse_utilisee_en_secours(self):
        # À l'inverse, une vraie durée de plus de 30 jours reste meilleure qu'une estimation.
        self.simuler_reponse(UN_TRAIN)
        transitous.option_train(PARIS, LYON, CONTACT, DANS_UNE_SEMAINE)
        self.vieillir_cache(jours=45)

        self.simuler_panne()
        option = transitous.option_train(PARIS, LYON, CONTACT, DANS_UNE_SEMAINE)
        self.assertAlmostEqual(option.duree_min, 140.0)
        self.assertIn("cache du", option.source["duree"])

    def test_meme_regle_pour_les_autres_sources(self):
        # Pas de route (voiture), vol inconnu (avion), ville inconnue (géocodage).
        refus = commun.ErreurSource("HTTP 404", corps='{"error":{"code":2009}}')
        cas = {
            "voiture": (lambda: ors.option_voiture(PARIS, [-74.006, 40.7128], "fausse-cle"), refus),
            "avion": (lambda: tim.option_vol("CDG", "XXX", 1000, "fausse-cle"), {"typicalFlightEmissions": [{}]}),
            "ville": (lambda: ors.chercher_lieux("Xyzzyville", "fausse-cle"), {"features": []}),
        }
        for nom, (demander, reponse) in cas.items():
            with self.subTest(source=nom):
                faux_appel = self.simuler_sources(
                    lambda *arguments, **options: self._repondre(reponse)
                )
                demander()
                demander()
                self.assertEqual(faux_appel.call_count, 1)  # gardée quelques heures
                self.vieillir_cache(jours=2)
                demander()
                self.assertEqual(faux_appel.call_count, 2)  # redemandée après deux jours

    @staticmethod
    def _repondre(reponse):
        if isinstance(reponse, Exception):
            raise reponse
        return reponse


class TestPannes(TestAdaptateur):
    def test_avec_repli_transmet_l_erreur_a_l_adaptateur(self):
        erreur = commun.ErreurSource("HTTP 429", code=429)
        pannes = []
        resultat = commun.avec_repli("essai:cle", mock.Mock(side_effect=erreur), pannes=pannes)
        self.assertEqual(resultat, (None, None))
        self.assertEqual(pannes, [erreur])

    def test_raison_de_la_panne(self):
        cas = [
            (commun.ErreurSource("délai dépassé"), "ne répond pas"),
            (commun.ErreurSource("HTTP 429", code=429), "quota"),
            (commun.ErreurSource("HTTP 403", code=403), "clé"),
            (commun.ErreurSource("HTTP 410", code=410), "fermé"),
            (commun.ErreurSource("HTTP 500", code=500), "code 500"),
        ]
        for erreur, attendu in cas:
            with self.subTest(code=erreur.code):
                self.assertIn(attendu, commun.decrire_panne(erreur))

    def test_appeler_json_garde_le_code_http(self):
        refus = urllib.error.HTTPError("https://exemple.invalid", 429, "Too Many Requests", {}, io.BytesIO(b"quota"))
        with mock.patch("urllib.request.urlopen", side_effect=refus):
            with self.assertRaises(commun.ErreurSource) as contexte:
                commun.appeler_json("https://exemple.invalid")
        self.assertEqual(contexte.exception.code, 429)
        self.assertEqual(contexte.exception.corps, "quota")

    def test_appeler_json_connexion_coupee(self):
        # Une coupure en cours de route devient une ErreurSource, pas un plantage.
        for coupure in (ConnectionResetError("coupée"), TimeoutError("trop long"), http.client.IncompleteRead(b"")):
            with self.subTest(coupure=type(coupure).__name__):
                with mock.patch("urllib.request.urlopen", side_effect=coupure):
                    with self.assertRaises(commun.ErreurSource) as contexte:
                        commun.appeler_json("https://exemple.invalid")
                self.assertIsNone(contexte.exception.code)


if __name__ == "__main__":
    unittest.main()
