"""Tests du voyage en plusieurs segments : totaux, raccourcis, route /comparer."""

import json
import unittest

import pytest

from backend import serveur, voyage
from backend.comparateur import ErreurDemande, comparer_voyage
from backend.tests.outils import LYON, PARIS, TestAdaptateur, couper_marche_et_velo
from backend.tests.test_comparateur import CLES, DATE, fausses_sources


@pytest.fixture(autouse=True)
def quatre_premiers_modes(monkeypatch):
    """Ces tests portent sur l'avion, le train, le car et la voiture (voir outils.couper_marche_et_velo)."""
    couper_marche_et_velo(monkeypatch)

MARSEILLE = [5.3698, 43.2965]
BUDGET_ESSAI = {"valeur_kg_par_an": 2000, "source": "Source d'essai"}


def option(mode, distance_km, duree_min, prix_min, prix_max, co2_kg, incertitude=None):
    """Fabrique une option réduite aux champs lus par les totaux."""
    return {"mode": mode, "distance_km": distance_km, "duree_min": duree_min, "prix_min": prix_min,
            "prix_max": prix_max, "co2_kg": co2_kg, "incertitude": incertitude}


# Deux segments aux chiffres ronds, pour vérifier les additions de tête.
TRAIN_1 = option("train", 400, 120, 20, 100, 1.0, [0.8, 12.0])
AVION_1 = option("avion", 350, 300, 30, 110, 80.0, [50.0, 100.0])
BUS_2 = option("bus", 600, 500, 10, 40, 20.0, [20.0, 23.0])
VOITURE_2 = option("voiture", 620, 360, 60, 170, 70.0, [60.0, 130.0])
SEGMENTS = [{"options": [TRAIN_1, AVION_1]}, {"options": [BUS_2, VOITURE_2]}]


def etapes(*lieux):
    """Paris, Lyon, Marseille -> la liste de lieux attendue par comparer_voyage (positions fournies)."""
    cles = ["depart"] + [f"etape{numero}" for numero in range(1, len(lieux) - 1)] + ["arrivee"]
    return [{"cle": cle, "nom": nom, "point": f"{point[0]},{point[1]}"} for cle, (nom, point) in zip(cles, lieux)]


VOYAGE = etapes(("Paris, France", PARIS), ("Lyon, Rhône, France", LYON), ("Marseille, Bouches-du-Rhône, France", MARSEILLE))


class TestTotaliser(unittest.TestCase):
    def test_prix_duree_et_co2_s_additionnent(self):
        total = voyage.totaliser([TRAIN_1, BUS_2], attente_min=60, budget=None)

        self.assertEqual(total["modes"], ["train", "bus"])
        self.assertEqual(total["distance_km"], 1000)
        self.assertEqual((total["prix_min"], total["prix_max"]), (30, 140))
        self.assertAlmostEqual(total["co2_kg"], 21.0)
        self.assertEqual(total["incertitude"], [20.8, 35.0])  # les fourchettes s'additionnent aussi
        # Seule la durée ajoute un terme : une attente entre les deux segments.
        self.assertEqual(total["attente_totale_min"], 60)
        self.assertEqual(total["duree_min"], 120 + 500 + 60)

    def test_une_attente_entre_chaque_paire_de_segments(self):
        self.assertEqual(voyage.totaliser([TRAIN_1], attente_min=60, budget=None)["attente_totale_min"], 0)
        self.assertEqual(voyage.totaliser([TRAIN_1, BUS_2, TRAIN_1], attente_min=60, budget=None)["attente_totale_min"], 120)

    def test_niveau_du_voyage_d_apres_l_intensite_moyenne(self):
        # 21 kg sur 1 000 km = 21 g/km : niveau B, alors que les segments sont A et B.
        total = voyage.totaliser([TRAIN_1, BUS_2], attente_min=60, budget=None)
        self.assertAlmostEqual(total["intensite_g_pkm"], 21.0)
        self.assertEqual((total["niveau"], total["niveau_libelle"]), ("B", "faible"))
        # 150 kg sur 970 km = 155 g/km : niveau D.
        self.assertEqual(voyage.totaliser([AVION_1, VOITURE_2], attente_min=60, budget=None)["niveau"], "D")

    def test_distance_totale_nulle_pas_de_division_par_zero(self):
        # Départ et arrivée au même endroit : avant la correction, ZeroDivisionError.
        sur_place = {**TRAIN_1, "distance_km": 0, "co2_kg": 0.0, "incertitude": [0.0, 0.0], "duree_min": 0}
        total = voyage.totaliser([sur_place], attente_min=60, budget=None)
        self.assertEqual((total["distance_km"], total["co2_kg"], total["intensite_g_pkm"]), (0, 0.0, 0.0))
        self.assertEqual(total["niveau"], "A")

    def test_option_gratuite_et_sans_emission_dans_un_voyage(self):
        gratuit = {**TRAIN_1, "prix_min": 0, "prix_max": 0, "co2_kg": 0.0, "intensite_g_pkm": 0.0, "incertitude": [0.0, 0.0]}
        seul = voyage.totaliser([gratuit], attente_min=60, budget=BUDGET_ESSAI)
        self.assertEqual((seul["prix_min"], seul["prix_max"], seul["co2_kg"], seul["niveau"]), (0, 0, 0.0, "A"))
        self.assertEqual(seul["part_budget_pct"], 0.0)
        # Avec un autre segment : les valeurs s'additionnent normalement.
        total = voyage.totaliser([gratuit, BUS_2], attente_min=60, budget=None)
        self.assertEqual((total["prix_min"], total["prix_max"]), (BUS_2["prix_min"], BUS_2["prix_max"]))
        self.assertAlmostEqual(total["co2_kg"], BUS_2["co2_kg"])

    def test_pas_de_fourchette_si_un_segment_n_en_a_pas(self):
        sans = {**BUS_2, "incertitude": None}
        self.assertIsNone(voyage.totaliser([TRAIN_1, sans], attente_min=60, budget=None)["incertitude"])

    def test_part_du_budget_annuel(self):
        self.assertIsNone(voyage.totaliser([TRAIN_1, BUS_2], attente_min=60, budget=None)["part_budget_pct"])
        total = voyage.totaliser([AVION_1, VOITURE_2], attente_min=60, budget=BUDGET_ESSAI)
        self.assertAlmostEqual(total["part_budget_pct"], 7.5)  # 150 kg sur 2 000 kg

    def test_attente_par_defaut_lue_dans_le_bareme_et_a_valider(self):
        bareme = json.loads(voyage.commun.FICHIER_BAREME.read_text(encoding="utf-8"))
        self.assertEqual(bareme["statut"], "convention du projet")
        attente = bareme["voyage"]["attente_entre_segments_min"]
        self.assertEqual(voyage.charger_attente_min(), attente)
        self.assertEqual(voyage.totaliser([TRAIN_1, BUS_2], budget=None)["attente_totale_min"], attente)

    def test_liste_vide_refusee(self):
        with self.assertRaises(ValueError):
            voyage.totaliser([], attente_min=60)


class TestRaccourcis(unittest.TestCase):
    def test_meilleure_option_de_chaque_segment(self):
        raccourcis = voyage.calculer_raccourcis(SEGMENTS, attente_min=60)
        self.assertEqual(raccourcis["moins_emetteur"]["modes"], ["train", "bus"])
        self.assertEqual(raccourcis["plus_rapide"]["modes"], ["train", "voiture"])
        # Milieu des fourchettes : train 60 € contre avion 70 € ; bus 25 € contre voiture 115 €.
        self.assertEqual(raccourcis["moins_cher"]["modes"], ["train", "bus"])

    def test_les_totaux_sont_ceux_des_options_retenues(self):
        raccourcis = voyage.calculer_raccourcis(SEGMENTS, attente_min=60)
        self.assertAlmostEqual(raccourcis["moins_emetteur"]["co2_kg"], 21.0)
        self.assertEqual(raccourcis["plus_rapide"]["duree_min"], 120 + 360 + 60)
        self.assertEqual((raccourcis["moins_cher"]["prix_min"], raccourcis["moins_cher"]["prix_max"]), (30, 140))

    def test_aucun_voyage_plus_sobre_rapide_ou_economique_n_existe(self):
        # On vérifie le raccourci contre toutes les combinaisons possibles (ici 2 × 2).
        raccourcis = voyage.calculer_raccourcis(SEGMENTS, attente_min=60)
        tous = [voyage.totaliser([a, b], attente_min=60, budget=None) for a in SEGMENTS[0]["options"] for b in SEGMENTS[1]["options"]]
        self.assertAlmostEqual(raccourcis["moins_emetteur"]["co2_kg"], min(total["co2_kg"] for total in tous))
        self.assertEqual(raccourcis["plus_rapide"]["duree_min"], min(total["duree_min"] for total in tous))

    def test_segment_sans_option_pas_de_raccourci(self):
        self.assertIsNone(voyage.calculer_raccourcis([SEGMENTS[0], {"options": []}], attente_min=60))


def total_de(co2_kg, modes=("train", "bus")):
    """Un total réduit à ce que lit la phrase d'écart."""
    return {"co2_kg": co2_kg, "modes": list(modes)}


class TestEcartAvecLePlusEmetteur(unittest.TestCase):
    PLUS = total_de(150.0, ("avion", "voiture"))
    MOINS = total_de(21.0)

    def phrase(self, co2_kg, plus=None, moins=None):
        return voyage.phrase_d_ecart(total_de(co2_kg), plus or self.PLUS, moins or self.MOINS)

    def test_voyage_le_plus_emetteur_la_pire_option_de_chaque_segment(self):
        plus = voyage.calculer_plus_emetteur(SEGMENTS, attente_min=60)
        self.assertEqual(plus["modes"], ["avion", "voiture"])
        self.assertAlmostEqual(plus["co2_kg"], 150.0)
        self.assertEqual(plus["duree_min"], 300 + 360 + 60)
        # Aucune combinaison n'émet davantage (ici 2 × 2).
        tous = [voyage.totaliser([a, b], attente_min=60, budget=None) for a in SEGMENTS[0]["options"] for b in SEGMENTS[1]["options"]]
        self.assertAlmostEqual(plus["co2_kg"], max(total["co2_kg"] for total in tous))
        self.assertIsNone(voyage.calculer_plus_emetteur([SEGMENTS[0], {"options": []}], attente_min=60))

    def test_n_fois_moins_a_partir_du_double(self):
        self.assertEqual(self.phrase(21.0), "Émet 7,1 fois moins de CO₂ que le voyage le plus émetteur (l'avion, puis la voiture).")
        self.assertEqual(self.phrase(75.0), "Émet 2 fois moins de CO₂ que le voyage le plus émetteur (l'avion, puis la voiture).")

    def test_pourcentage_en_dessous_du_double(self):
        self.assertEqual(self.phrase(100.0), "Émet 33 % de CO₂ en moins que le voyage le plus émetteur (l'avion, puis la voiture).")

    def test_a_peu_pres_autant_sous_5_pour_cent(self):
        self.assertEqual(self.phrase(145.0), "Émet à peu près autant de CO₂ que le voyage le plus émetteur (l'avion, puis la voiture).")

    def test_le_plus_emetteur_est_compare_au_moins_emetteur(self):
        self.assertEqual(self.phrase(150.0),
                         "Voyage le plus émetteur parmi les modes proposés : 7,1 fois plus de CO₂ que le voyage le moins émetteur (le train, puis le car).")
        self.assertEqual(self.phrase(150.0, moins=total_de(100.0)),
                         "Voyage le plus émetteur parmi les modes proposés : 50 % de CO₂ en plus que le voyage le moins émetteur (le train, puis le car).")
        self.assertEqual(self.phrase(150.0, moins=total_de(146.0)),
                         "Émet à peu près autant de CO₂ que le voyage le moins émetteur (le train, puis le car).")

    def test_voyage_a_zero_kg_regle_des_emissions_nulles(self):
        # Marche ou vélo sur tous les segments : pas de rapport avec zéro.
        self.assertEqual(self.phrase(0.0, moins=total_de(0.0, ("velo", "velo"))), "N'émet pas de CO₂ à l'usage.")

    def test_le_plus_emetteur_face_a_un_voyage_a_zero_kg(self):
        # On ne divise pas par zéro : la phrase dit seulement que l'autre voyage n'émet rien.
        self.assertEqual(self.phrase(150.0, moins=total_de(0.0, ("velo", "marche"))),
                         "Voyage le plus émetteur parmi les modes proposés ; le voyage le moins émetteur (le vélo, puis la marche) n'émet pas de CO₂ à l'usage.")

    def test_une_seule_combinaison_rien_a_comparer(self):
        self.assertIsNone(self.phrase(150.0, moins=total_de(150.0, ("avion", "voiture"))))

    def test_la_phrase_ne_recommande_rien(self):
        for co2_kg in (0.0, 21.0, 100.0, 145.0, 150.0):
            phrase = self.phrase(co2_kg) or ""
            for mot in ("préfér", "choisi", "conseil", "recommand", "mieux", "devriez"):
                self.assertNotIn(mot, phrase.lower())


class TestSelection(unittest.TestCase):
    def test_sans_demande_le_moins_emetteur(self):
        selection = voyage.decrire_selection(SEGMENTS, attente_min=60)
        self.assertEqual(selection["modes"], ["train", "bus"])
        self.assertEqual(selection["modes_refuses"], [])
        self.assertAlmostEqual(selection["total"]["co2_kg"], 21.0)
        self.assertIn("7,1 fois moins", selection["ecart"])

    def test_modes_demandes_retablis(self):
        selection = voyage.decrire_selection(SEGMENTS, ["avion", "bus"], attente_min=60)
        self.assertEqual(selection["modes"], ["avion", "bus"])
        self.assertAlmostEqual(selection["total"]["co2_kg"], 100.0)
        self.assertEqual(selection["ecart"], "Émet 33 % de CO₂ en moins que le voyage le plus émetteur (l'avion, puis la voiture).")

    def test_mode_qui_n_est_plus_propose_on_le_dit_et_on_garde_le_defaut(self):
        segments = [{**SEGMENTS[0], "depart": {"ville": "Paris"}, "arrivee": {"ville": "Lyon"}}, SEGMENTS[1]]
        selection = voyage.decrire_selection(segments, ["voiture", "voiture"], attente_min=60)
        self.assertEqual(selection["modes"], ["train", "voiture"])  # le segment 2 garde le mode demandé
        self.assertEqual(selection["modes_refuses"], [
            "Le lien demandait la voiture pour Paris → Lyon : ce mode n'est pas proposé pour ce segment. "
            "Le choix par défaut (le train) est gardé."])

    def test_mode_inconnu_jamais_recopie_dans_la_phrase(self):
        selection = voyage.decrire_selection(SEGMENTS, ["<script>", None], attente_min=60)
        self.assertEqual(selection["modes"], ["train", "bus"])
        self.assertIn("un mode inconnu", selection["modes_refuses"][0])
        self.assertNotIn("script", selection["modes_refuses"][0])

    def test_liste_trop_courte_ou_trop_longue(self):
        self.assertEqual(voyage.decrire_selection(SEGMENTS, ["avion"], attente_min=60)["modes"], ["avion", "bus"])
        self.assertEqual(voyage.decrire_selection(SEGMENTS, ["avion", "bus", "train"], attente_min=60)["modes"], ["avion", "bus"])

    def test_voyage_entier_a_velo_phrase_des_emissions_nulles(self):
        velo = option("velo", 500, 1800, 0, 0, 0.0, [0.0, 0.0])
        segments = [{"options": [TRAIN_1, velo]}, {"options": [BUS_2, velo]}]
        selection = voyage.decrire_selection(segments, ["velo", "velo"], attente_min=60)
        self.assertEqual(selection["total"]["co2_kg"], 0.0)
        self.assertEqual(selection["ecart"], "N'émet pas de CO₂ à l'usage.")
        # Et le voyage le plus émetteur, face à lui, ne donne pas de division par zéro.
        self.assertIn("n'émet pas de CO₂ à l'usage", voyage.decrire_selection(segments, ["train", "bus"], attente_min=60)["ecart"])

    def test_trajet_simple_aucun_mode_par_defaut(self):
        # Un seul segment : la page montre toutes les options, aucune n'est retenue d'office.
        simple = [{**SEGMENTS[0], "depart": {"ville": "Paris"}, "arrivee": {"ville": "Lyon"}}]
        selection = voyage.decrire_selection(simple, attente_min=60)
        self.assertEqual(selection, {"modes": [None], "modes_refuses": [], "total": None, "ecart": None})
        # Un mode demandé (lien partagé) est retenu, avec sa phrase d'écart.
        selection = voyage.decrire_selection(simple, ["train"], attente_min=60)
        self.assertEqual(selection["modes"], ["train"])
        # Un seul segment : la phrase compare des options, pas des voyages.
        self.assertEqual(selection["ecart"], "Émet 80 fois moins de CO₂ que l'option la plus émettrice (l'avion).")
        self.assertEqual(voyage.decrire_selection(simple, ["avion"], attente_min=60)["ecart"],
                         "Option la plus émettrice parmi les modes proposés : 80 fois plus de CO₂ que l'option la moins émettrice (le train).")
        # Un mode qui n'est pas proposé : on le dit, et aucun mode n'est retenu.
        selection = voyage.decrire_selection(simple, ["voiture"], attente_min=60)
        self.assertEqual(selection["modes"], [None])
        self.assertEqual(selection["modes_refuses"], [
            "Le lien demandait la voiture pour Paris → Lyon : ce mode n'est pas proposé pour ce trajet. Aucun mode n'est retenu."])

    def test_segment_sans_option_pas_de_selection(self):
        self.assertIsNone(voyage.decrire_selection([SEGMENTS[0], {"options": []}], attente_min=60))


class TestComparerVoyage(TestAdaptateur):
    def test_deux_segments(self):
        self.simuler_sources(fausses_sources)
        resultat = comparer_voyage(VOYAGE, DATE, CLES)

        self.assertEqual([lieu["ville"] for lieu in resultat["etapes"]], ["Paris", "Lyon", "Marseille"])
        self.assertEqual(len(resultat["segments"]), 2)
        premier, second = resultat["segments"]
        self.assertEqual((premier["depart"]["ville"], premier["arrivee"]["ville"]), ("Paris", "Lyon"))
        self.assertEqual((second["depart"]["ville"], second["arrivee"]["ville"]), ("Lyon", "Marseille"))
        self.assertEqual([o["mode"] for o in premier["options"]], ["avion", "train", "bus", "voiture"])
        # Lyon-Marseille : moins de 300 km à vol d'oiseau, le site n'y propose pas l'avion.
        self.assertEqual([o["mode"] for o in second["options"]], ["train", "bus", "voiture"])
        self.assertIn("300 km", second["sans_option"]["avion"])
        for segment in resultat["segments"]:
            # Les repères (classement, phrase de comparaison) valent segment par segment.
            rangs = sorted(o["reperes"]["rang_co2"] for o in segment["options"])
            self.assertEqual(rangs, list(range(1, len(segment["options"]) + 1)))
        json.dumps(resultat)  # tout doit pouvoir partir en JSON

    def test_totaux_des_raccourcis_egaux_a_la_somme_des_segments(self):
        self.simuler_sources(fausses_sources)
        resultat = comparer_voyage(VOYAGE, DATE, CLES)

        sobre = resultat["raccourcis"]["moins_emetteur"]
        self.assertEqual(sobre["modes"], ["train", "train"])
        trains = [next(o for o in segment["options"] if o["mode"] == "train") for segment in resultat["segments"]]
        self.assertAlmostEqual(sobre["co2_kg"], trains[0]["co2_kg"] + trains[1]["co2_kg"])
        self.assertAlmostEqual(sobre["prix_min"], trains[0]["prix_min"] + trains[1]["prix_min"])
        attente = resultat["attente_entre_segments_min"]
        self.assertAlmostEqual(sobre["duree_min"], trains[0]["duree_min"] + trains[1]["duree_min"] + attente)

    def test_un_seul_segment_sans_attente(self):
        self.simuler_sources(fausses_sources)
        resultat = comparer_voyage(VOYAGE[:1] + [{**VOYAGE[1], "cle": "arrivee"}], DATE, CLES)
        self.assertEqual(len(resultat["segments"]), 1)
        self.assertEqual(resultat["raccourcis"]["plus_rapide"]["attente_totale_min"], 0)

    def test_homonyme_sur_une_etape_on_demande(self):
        self.simuler_sources(fausses_sources)
        lieux = [VOYAGE[0], {"cle": "etape1", "nom": "Brest", "point": None}, VOYAGE[2]]
        resultat = comparer_voyage(lieux, DATE, CLES)
        self.assertEqual(list(resultat["a_preciser"]), ["etape1"])  # la question porte sur ce champ
        self.assertNotIn("segments", resultat)

    def test_plafond_de_six_segments(self):
        self.simuler_sources(fausses_sources)
        villes = [("Paris, France", PARIS), ("Lyon, Rhône, France", LYON)] * 4  # 8 lieux = 7 segments
        with self.assertRaises(ErreurDemande) as contexte:
            comparer_voyage(etapes(*villes), DATE, CLES)
        self.assertEqual(contexte.exception.code, 400)
        self.assertIn("6 segments", str(contexte.exception))
        # 7 lieux = 6 segments : accepté.
        self.assertEqual(len(comparer_voyage(etapes(*villes[:7]), DATE, CLES)["segments"]), 6)

    def test_deux_etapes_de_suite_au_meme_endroit(self):
        self.simuler_sources(fausses_sources)
        lieux = etapes(("Paris, France", PARIS), ("Lyon, Rhône, France", LYON), ("Lyon, Rhône, France", LYON))
        with self.assertRaises(ErreurDemande) as contexte:
            comparer_voyage(lieux, DATE, CLES)
        self.assertEqual(contexte.exception.code, 400)
        self.assertIn("même endroit", str(contexte.exception))

    def test_les_reponses_sont_mises_en_cache(self):
        # Quotas : un voyage déjà demandé ne réinterroge aucune source.
        faux_appel = self.simuler_sources(fausses_sources)
        comparer_voyage(VOYAGE, DATE, CLES)
        appels = faux_appel.call_count
        comparer_voyage(VOYAGE, DATE, CLES)
        self.assertEqual(faux_appel.call_count, appels)
        # Positions fournies : aucun géocodage n'a été dépensé.
        self.assertFalse(any("pelias" in appel.args[0] for appel in faux_appel.call_args_list))


class TestRouteVoyage(TestAdaptateur):
    def demande(self, **plus):
        return {"depart": "Paris, France", "depart_point": "2.3522,48.8566", "arrivee": "Marseille, Bouches-du-Rhône, France",
                "arrivee_point": "5.3698,43.2965", "date": DATE, **plus}

    def test_etapes_dans_l_adresse(self):
        self.simuler_sources(fausses_sources)
        code, reponse = serveur.repondre_a_comparer(self.demande(etape1="Lyon, Rhône, France", etape1_point="4.8357,45.764"), CLES)
        self.assertEqual(code, 200)
        self.assertEqual([lieu["ville"] for lieu in reponse["etapes"]], ["Paris", "Lyon", "Marseille"])
        self.assertEqual(len(reponse["segments"]), 2)

    def test_sans_etape_un_seul_segment(self):
        self.simuler_sources(fausses_sources)
        code, reponse = serveur.repondre_a_comparer(self.demande(), CLES)
        self.assertEqual(code, 200)
        self.assertEqual(len(reponse["segments"]), 1)

    def test_etape_vide_ignoree_et_ordre_respecte(self):
        self.simuler_sources(fausses_sources)
        demande = self.demande(etape1="  ", etape3="Lyon, Rhône, France", etape3_point="4.8357,45.764")
        code, reponse = serveur.repondre_a_comparer(demande, CLES)
        self.assertEqual(code, 200)
        self.assertEqual([lieu["ville"] for lieu in reponse["etapes"]], ["Paris", "Lyon", "Marseille"])

    def test_modes_du_lien_partage(self):
        faux_appel = self.simuler_sources(fausses_sources)
        etape = {"etape1": "Lyon, Rhône, France", "etape1_point": "4.8357,45.764"}
        code, reponse = serveur.repondre_a_comparer(self.demande(**etape), CLES)
        self.assertEqual(reponse["selection"]["modes"], ["train", "train"])  # sans demande : le moins émetteur
        self.assertEqual(reponse["plus_emetteur"]["modes"], ["avion", "voiture"])
        appels = faux_appel.call_count

        code, reponse = serveur.repondre_a_comparer(self.demande(**etape, mode1="bus", mode2="voiture"), CLES)
        self.assertEqual(code, 200)
        selection = reponse["selection"]
        self.assertEqual((selection["modes"], selection["modes_refuses"]), (["bus", "voiture"], []))
        attendu = sum(next(o for o in segment["options"] if o["mode"] == mode)["co2_kg"]
                      for segment, mode in zip(reponse["segments"], ["bus", "voiture"]))
        self.assertAlmostEqual(selection["total"]["co2_kg"], attendu)
        self.assertIn("le voyage le plus émetteur (l'avion, puis la voiture)", selection["ecart"])
        # Changer de mode ne réinterroge aucune source : tout vient du cache.
        self.assertEqual(faux_appel.call_count, appels)

    def test_mode_du_lien_qui_n_est_pas_propose(self):
        self.simuler_sources(fausses_sources)
        etape = {"etape1": "Lyon, Rhône, France", "etape1_point": "4.8357,45.764"}
        # Lyon–Marseille : pas d'avion (moins de 300 km). Le lien le demandait.
        code, reponse = serveur.repondre_a_comparer(self.demande(**etape, mode1="avion", mode2="avion"), CLES)
        self.assertEqual(code, 200)
        self.assertEqual(reponse["selection"]["modes"], ["avion", "train"])
        self.assertEqual(reponse["selection"]["modes_refuses"], [
            "Le lien demandait l'avion pour Lyon → Marseille : ce mode n'est pas proposé pour ce segment. "
            "Le choix par défaut (le train) est gardé."])

    def test_homonyme_la_question_porte_le_nom_du_champ(self):
        self.simuler_sources(fausses_sources)
        code, reponse = serveur.repondre_a_comparer(self.demande(etape2="Brest"), CLES)
        self.assertEqual(code, 200)
        self.assertEqual(list(reponse["a_preciser"]), ["etape2"])


if __name__ == "__main__":
    unittest.main()
