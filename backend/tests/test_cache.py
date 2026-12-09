"""Tests du cache (refait le 9 décembre 2026) : gardé en mémoire, écrit d'un seul geste, ménage."""

import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from unittest import mock

from backend.adaptateurs import commun
from backend.tests.outils import TestAdaptateur

RACINE = commun.DOSSIER_BACKEND.parent


def il_y_a(**duree):
    return (datetime.now(timezone.utc) - timedelta(**duree)).isoformat()


class TestCache(TestAdaptateur):
    def test_le_fichier_n_est_lu_qu_une_fois(self):
        commun.avec_repli("essai:1", lambda: {"valeur": 1})
        with mock.patch.object(commun.json, "loads", side_effect=AssertionError("le fichier a été relu")):
            for _ in range(3):
                self.assertEqual(commun.avec_repli("essai:1", lambda: 1 / 0), ({"valeur": 1}, commun._lire_cache()["essai:1"]["date"][:10]))

    def test_un_fichier_change_par_un_autre_programme_est_relu(self):
        commun.avec_repli("essai:1", lambda: {"valeur": 1})
        commun.FICHIER_CACHE.write_text(json.dumps({"essai:2": {"date": il_y_a(hours=1), "donnees": {"valeur": 2}}}), encoding="utf-8")
        self.assertEqual(commun.avec_repli("essai:2", lambda: 1 / 0)[0], {"valeur": 2})

    def test_fichier_sans_indentation_et_sans_fichier_provisoire(self):
        commun.avec_repli("essai:1", lambda: {"points": [[1.5, 2.5], [3.5, 4.5]]})
        texte = commun.FICHIER_CACHE.read_text(encoding="utf-8")
        self.assertNotIn("\n", texte)
        self.assertNotIn(", ", texte)
        self.assertEqual([fichier.name for fichier in commun.FICHIER_CACHE.parent.iterdir()], ["reponses.json"])

    def test_modifier_une_reponse_ne_change_pas_le_cache(self):
        commun.avec_repli("essai:1", lambda: {"points": [1, 2]})
        donnees, _ = commun.avec_repli("essai:1", lambda: 1 / 0)
        donnees["points"].append(3)
        self.assertEqual(commun.avec_repli("essai:1", lambda: 1 / 0)[0], {"points": [1, 2]})

    def test_menage_a_la_lecture(self):
        vraie = {"valeur": 1}
        commun.FICHIER_CACHE.write_text(json.dumps({
            "ors:voiture:ancien": {"date": il_y_a(days=1), "donnees": vraie},        # ancien format de clé
            "transitous:v2:ancien": {"date": il_y_a(days=1), "donnees": vraie},
            "tim:trop_vieux": {"date": il_y_a(days=commun.SECOURS_CACHE_JOURS + 1), "donnees": vraie},
            "tim:secours": {"date": il_y_a(days=commun.SECOURS_CACHE_JOURS - 1), "donnees": vraie},  # périmée, mais encore un secours
            "ors:v2:absence_perimee": {"date": il_y_a(hours=25), "donnees": None, "absence": True},
            "ors:v2:absence_recente": {"date": il_y_a(hours=1), "donnees": None, "absence": True},
            "ors:v2:illisible": {"donnees": vraie},
            "ors:v2:recent": {"date": il_y_a(days=1), "donnees": vraie},
        }), encoding="utf-8")
        attendues = {"tim:secours", "ors:v2:absence_recente", "ors:v2:recent"}
        self.assertEqual(set(commun._lire_cache()), attendues)
        # Le fichier lui-même est allégé.
        self.assertEqual(set(json.loads(commun.FICHIER_CACHE.read_text(encoding="utf-8"))), attendues)

    def test_une_absence_est_marquee(self):
        commun.avec_repli("essai:rien", lambda: {"duree_min": None}, est_absence=lambda donnees: donnees["duree_min"] is None)
        commun.avec_repli("essai:trouve", lambda: {"duree_min": 5}, est_absence=lambda donnees: donnees["duree_min"] is None)
        cache = json.loads(commun.FICHIER_CACHE.read_text(encoding="utf-8"))
        self.assertTrue(cache["essai:rien"]["absence"])
        self.assertNotIn("absence", cache["essai:trouve"])

    def test_fichier_abime_on_repart_de_zero(self):
        commun.FICHIER_CACHE.parent.mkdir(parents=True, exist_ok=True)
        commun.FICHIER_CACHE.write_text('{"essai:1": {"date": "2026-12-0', encoding="utf-8")
        self.assertEqual(commun.avec_repli("essai:1", lambda: {"valeur": 1}), ({"valeur": 1}, None))
        self.assertEqual(set(json.loads(commun.FICHIER_CACHE.read_text(encoding="utf-8"))), {"essai:1"})

    def test_ecriture_impossible_le_site_continue(self):
        with mock.patch.object(commun.os, "replace", side_effect=OSError("disque plein")):
            self.assertEqual(commun.avec_repli("essai:1", lambda: {"valeur": 1}), ({"valeur": 1}, None))
            # La réponse reste en mémoire.
            self.assertEqual(commun.avec_repli("essai:1", lambda: 1 / 0)[0], {"valeur": 1})

    def test_arret_brutal_pendant_l_ecriture(self):
        # Un autre programme remplit un gros cache sans s'arrêter ; on le tue net, plusieurs
        # fois, à des moments différents. Le fichier doit toujours être entier et lisible.
        programme = (
            "import sys; from pathlib import Path; from backend.adaptateurs import commun\n"
            "commun.FICHIER_CACHE = Path(sys.argv[1])\n"
            "rang = 0\n"
            "while True:\n"
            "    rang += 1\n"
            "    commun._ecrire_cache(f'essai:{rang % 300}', {'points': [[2.3488, 48.8534]] * 3000})\n"
        )
        for attente_s in (0.6, 0.8, 1.0, 1.25, 1.5):
            processus = subprocess.Popen([sys.executable, "-c", programme, str(commun.FICHIER_CACHE)], cwd=RACINE)
            time.sleep(attente_s)
            processus.kill()  # arrêt immédiat, sans laisser le programme finir son écriture
            processus.wait()
            cache = json.loads(commun.FICHIER_CACHE.read_text(encoding="utf-8"))
            self.assertGreater(len(cache), 0)
            for entree in cache.values():
                self.assertEqual(len(entree["donnees"]["points"]), 3000)
        # Et le site repart de ce fichier, en écrivant par-dessus un éventuel fichier provisoire resté là.
        self.assertEqual(commun.avec_repli("essai:apres", lambda: {"valeur": 1}), ({"valeur": 1}, None))
        self.assertIn("essai:apres", json.loads(commun.FICHIER_CACHE.read_text(encoding="utf-8")))
