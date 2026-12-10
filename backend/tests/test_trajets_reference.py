"""Contrôle des trajets de référence (donnees/trajets_reference.json).

Sans Internet. Deux jeux :
- trois vols : on vérifie le calcul ADEME, qui est la méthode retenue pour la
  comparaison. La valeur du Travel Impact Model, elle, se contrôle en réel avec
  « python scripts/valider_sources.py » ;
- dix-neuf trajets, tous modes : on rejoue les réponses des sources relevées par
  « python scripts/relever_trajets_reference.py » et on vérifie que le site en
  déduit les mêmes options qu'au jour du relevé.

Les comparaisons se font avec une tolérance, jamais sur une valeur exacte.
"""

import json
import re
import unittest
from datetime import date as Date
from unittest import mock

from backend import modes
from backend import geometrie
from backend.adaptateurs import aeroports, commun, ors, transitous
from backend.tests.test_geometrie import encoder
from backend.comparateur import comparer
from backend.moteur_co2 import DOSSIER_DONNEES, calculer_co2, charger_methode
from backend.tests.outils import TestAdaptateur

REFERENCE = json.loads((DOSSIER_DONNEES / "trajets_reference.json").read_text(encoding="utf-8"))
TOLERANCE = REFERENCE["tolerances"]["ademe"]
POINTS = {aeroport["iata"]: aeroport["point"] for aeroport in aeroports.charger_aeroports()}


class TestTrajetsDeReference(unittest.TestCase):
    def test_la_methode_active_est_celle_des_valeurs_de_reference(self):
        # Les valeurs attendues valent pour : calcul ADEME, traînées incluses.
        methode = charger_methode()
        self.assertEqual(methode["co2_avion"]["methode"], "ademe")
        self.assertTrue(
            methode["options_ademe"]["trainees_de_condensation"],
            "Réglage des traînées modifié : recalculer « co2_ademe_kg » dans trajets_reference.json.",
        )

    def test_distance_entre_aeroports(self):
        for trajet in REFERENCE["trajets"]:
            with self.subTest(trajet=trajet["nom"]):
                distance = commun.distance_vol_oiseau_km(POINTS[trajet["origine"]], POINTS[trajet["destination"]])
                self.assertAlmostEqual(distance, trajet["distance_km"], delta=trajet["distance_km"] * 0.01)

    def test_co2_ademe_dans_la_tolerance(self):
        for trajet in REFERENCE["trajets"]:
            with self.subTest(trajet=trajet["nom"]):
                distance = commun.distance_vol_oiseau_km(POINTS[trajet["origine"]], POINTS[trajet["destination"]])
                resultat = calculer_co2("avion", distance)
                attendu = trajet["co2_ademe_kg"]
                self.assertAlmostEqual(resultat.co2_kg, attendu, delta=attendu * TOLERANCE)
                self.assertEqual(resultat.niveau, trajet["niveau_attendu"])

    def test_repere_google_flights_dans_la_tolerance_du_travel_impact_model(self):
        # 616 kg (portfolio) contre la valeur relevée : l'écart doit rester sous la tolérance.
        bangkok = next(trajet for trajet in REFERENCE["trajets"] if trajet["nom"] == "Paris-Bangkok")
        ecart = abs(616 - bangkok["co2_tim_kg"]) / bangkok["co2_tim_kg"]
        self.assertLess(ecart, REFERENCE["tolerances"]["tim"])

    def test_l_avion_emet_plus_que_la_voiture_a_distance_egale(self):
        # But de la méthode homogène : l'avion ne ressort plus sous la voiture (une personne à bord).
        for distance in (400, 800, 1500, 3000, 9000):
            with self.subTest(distance=distance):
                self.assertGreater(calculer_co2("avion", distance).co2_kg, calculer_co2("voiture", distance).co2_kg)


TOUS_MODES = REFERENCE["tous_modes"]
CLES = {"ORS_API_Key": "fausse-cle", "TIM_API_Key": "fausse-cle", "TRANSITOUS_CONTACT": "contact@exemple.fr"}


# Profil d'OpenRouteService -> mode du site.
PROFILS = {"driving-car": "voiture"} | {
    reglage["profil"]: mode for mode, reglage in ors.charger_reglages()["marche_et_velo"].items() if isinstance(reglage, dict)
}


def trace_de_longueur(a, b, longueur_km):
    """Un tracé de a à b en trois points, dont la longueur vaut « longueur_km » (à quelques mètres près).

    Le point du milieu est décalé vers le nord, de plus en plus, jusqu'à la bonne longueur.
    """
    milieu = lambda decalage: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + decalage]  # noqa: E731
    bas, haut = 0.0, 30.0
    for _ in range(50):
        essai = (bas + haut) / 2
        if geometrie.longueur_km([a, milieu(essai), b]) < longueur_km:
            bas = essai
        else:
            haut = essai
    return [a, milieu(haut), b]


def sources_du_releve(trajet):
    """Sources simulées qui redonnent ce qu'elles ont répondu le jour du relevé."""
    releve = trajet["releve"]

    def sources(url, corps=None, entetes=None):
        if "directions" in url and "radiuses" in corps:
            # Trajet entre une ville et son aéroport : le plus petit rayon est celui de la ville.
            sens = "depart" if corps["radiuses"][0] < corps["radiuses"][1] else "arrivee"
            minutes = releve["avion"]["acces_min"][sens]
            if minutes is None:  # pas de route trouvée jusqu'à cet aéroport le jour du relevé
                raise commun.ErreurSource("HTTP 404", corps='{"error":{"code":2009}}', code=404)
            return {"routes": [{"summary": {"distance": 0.0, "duration": minutes * 60}}]}
        if "directions" in url:
            # La fin de l'adresse dit le mode : driving-car, foot-walking ou cycling-regular.
            mode = PROFILS[url.rsplit("/", 1)[1]]
            if mode not in releve:
                raise AssertionError(f"{trajet['nom']} : le mode « {mode} » ne devait pas être demandé à la source.")
            if releve[mode] is None:  # vraie forme du refus « pas de route »
                raise commun.ErreurSource("HTTP 404", corps='{"error":{"code":2009}}', code=404)
            itineraire = releve[mode]
            route = {"summary": {"distance": itineraire["distance_km"] * 1000, "duration": itineraire["duree_min"] * 60}}
            if "ferry_km" in itineraire:  # marche et vélo : la part de ferry est lue dans « waytype » (9 = ferry)
                route["extras"] = {"waytype": {"summary": [{"value": 9, "distance": itineraire["ferry_km"] * 1000}]}}
            return {"routes": [route]}
        if "transitous" in url:
            mode, etape = ("bus", "COACH") if "COACH" in url else ("train", "HIGHSPEED_RAIL")
            if releve[mode] is None:
                return {"itineraries": []}
            trouve = releve[mode]
            if "au_jour_demande" in trouve:
                # Date au-delà de l'horizon : une réponse pour le jour demandé, une autre pour la date de référence.
                demande = f"time={trajet['date']}" in url
                trouve = trouve["au_jour_demande" if demande else "a_la_date_de_reference"]
            if trouve is None:
                return {"itineraries": []}
            trajet_en_mode = {"mode": etape}
            if trouve.get("distance_km"):
                # Transitous avait donné un tracé : on en refabrique un de la même longueur,
                # dans le vrai format (polyligne de précision 6), pour que le site le mesure.
                a, b = ([trajet[bout]["lon"], trajet[bout]["lat"]] for bout in ("depart", "arrivee"))
                trajet_en_mode["from"] = {"name": "Départ", "lon": a[0], "lat": a[1]}
                trajet_en_mode["to"] = {"name": "Arrivée", "lon": b[0], "lat": b[1]}
                trajet_en_mode["legGeometry"] = {"points": encoder(trace_de_longueur(a, b, trouve["distance_km"]), 6), "precision": 6}
            return {"itineraries": [{"duration": trouve["duree_min"] * 60, "legs": [trajet_en_mode]}]}
        if "travelimpactmodel" in url:
            # Une réponse par paire demandée : avec une valeur si le relevé connaît ce vol.
            connus = releve["avion"]["vols_connus_g"]
            return {"typicalFlightEmissions": [
                {"emissionsGramsPerPax": {"economy": connus[paire]}} if paire in connus else {}
                for paire in (f"{vol['origin']}-{vol['destination']}" for vol in corps["markets"])
            ]}
        raise commun.ErreurSource("Appel inattendu : les villes ont déjà leur position.")

    return sources


def debut_de_remarque(remarque):
    """Le début d'une remarque, jusqu'au premier « : » ou « . » (comme dans le script de relevé)."""
    return re.split(r"[:.]", remarque)[0].strip()


class TestTrajetsTousModes(TestAdaptateur):
    def setUp(self):
        super().setUp()
        # On se replace au jour du relevé : la date de chaque trajet garde ainsi le même
        # écart avec « aujourd'hui » (dans l'horizon de Transitous, ou au-delà pour J+45).
        jour = mock.patch.object(transitous, "aujourdhui", return_value=Date.fromisoformat(TOUS_MODES["releve_le"]))
        jour.start()
        self.addCleanup(jour.stop)

    def comparer_trajet(self, trajet):
        self.simuler_sources(sources_du_releve(trajet))
        depart, arrivee = trajet["depart"], trajet["arrivee"]
        return comparer(
            depart["nom"], arrivee["nom"], trajet["date"], CLES,
            point_depart=f"{depart['lon']},{depart['lat']}", point_arrivee=f"{arrivee['lon']},{arrivee['lat']}",
        )

    def test_madrid_memes_modes_depuis_deux_positions(self):
        # Défaut constaté le 2026-12-09 : à 3 km d'écart, l'un des deux points ne donnait ni train ni car.
        menu, par_nom = (trajet for trajet in TOUS_MODES["trajets"] if trajet["nom"].startswith("Barcelone-Madrid"))
        self.assertEqual(set(menu["attendu"]), set(par_nom["attendu"]))

    def test_date_lointaine_duree_d_une_date_plus_proche(self):
        trajet = next(trajet for trajet in TOUS_MODES["trajets"] if trajet.get("jours_avant_le_depart", 0) > 28)
        train = next(option for option in self.comparer_trajet(trajet)["options"] if option["mode"] == "train")
        self.assertTrue(train["remarques"][0].startswith("Horaires pas encore publiés"))
        self.assertNotEqual(train["trajet"]["date_des_horaires"], trajet["date"])

    def test_le_jeu_couvre_les_cas_prevus(self):
        trajets = TOUS_MODES["trajets"]
        self.assertGreaterEqual(len(trajets), 19)
        # Marche et vélo : proposés, et écartés par leur plafond.
        for mode in ("marche", "velo"):
            with self.subTest(mode=mode):
                self.assertTrue(any(mode in trajet["attendu"] for trajet in trajets))
                self.assertTrue(any("au-delà de" in trajet["sans_option"].get(mode, "") for trajet in trajets))
        # Vélo écarté à cause d'un ferry (Paris-Londres, Marseille-Ajaccio). Pour la marche, aucun
        # trajet du jeu ne le montre : ceux qui prennent un ferry dépassent déjà son plafond.
        self.assertTrue(any("ferry" in trajet["sans_option"].get("velo", "") for trajet in trajets))
        self.assertTrue(any("avion" not in trajet["attendu"] for trajet in trajets))
        self.assertEqual({trajet["categorie"] for trajet in trajets}, {"court", "moyen", "long"})
        # Avec et sans train, avec et sans route.
        for mode in ("train", "voiture"):
            with self.subTest(mode=mode):
                self.assertTrue(any(mode in trajet["attendu"] for trajet in trajets))
                self.assertTrue(any(mode not in trajet["attendu"] for trajet in trajets))

    def test_modes_proposes_et_modes_absents(self):
        for trajet in TOUS_MODES["trajets"]:
            with self.subTest(trajet=trajet["nom"]):
                resultat = self.comparer_trajet(trajet)
                proposes = {option["mode"] for option in resultat["options"]}
                self.assertEqual(proposes, set(trajet["attendu"]))
                # La raison donnée pour chaque mode absent est celle du jour du relevé.
                self.assertEqual(resultat["sans_option"], trajet["sans_option"])
                # Tout mode non proposé est annoncé, avec sa raison.
                self.assertEqual(proposes | set(resultat["sans_option"]), set(modes.identifiants_actifs()))

    def test_valeurs_dans_la_tolerance(self):
        tolerance = TOUS_MODES["tolerance"]
        for trajet in TOUS_MODES["trajets"]:
            for option in self.comparer_trajet(trajet)["options"]:
                attendu = trajet["attendu"][option["mode"]]
                with self.subTest(trajet=trajet["nom"], mode=option["mode"]):
                    self.assertEqual(option["niveau"], attendu["niveau"])
                    self.assertEqual([debut_de_remarque(remarque) for remarque in option["remarques"]], attendu["remarques"])
                    if option["mode"] == "avion":
                        self.assertEqual("-".join(option["aeroports"]["paire_de_calcul"]), attendu["aeroports"])
                    # Marche et vélo : jours d'étape (None si le trajet tient dans une journée d'effort).
                    self.assertEqual((option["effort"] or {}).get("jours"), attendu.get("jours_d_etape"))
                    for champ in ("distance_km", "duree_min", "co2_kg", "prix_min", "prix_max"):
                        # Au moins 1 d'écart toléré : les valeurs du fichier sont arrondies.
                        marge = max(attendu[champ] * tolerance, 1)
                        self.assertAlmostEqual(option[champ], attendu[champ], delta=marge, msg=champ)

    def test_classement_du_moins_au_plus_emetteur(self):
        for trajet in TOUS_MODES["trajets"]:
            with self.subTest(trajet=trajet["nom"]):
                options = self.comparer_trajet(trajet)["options"]
                ordre = [option["mode"] for option in sorted(options, key=lambda option: option["co2_kg"])]
                self.assertEqual(ordre, trajet["ordre_co2"])
                # Le rang affiché sur chaque carte suit le même ordre. Deux options à égalité
                # (marche et vélo, à 0 kg) ont le même rang.
                for option in options:
                    moins_emettrices = sum(1 for autre in options if autre["co2_kg"] < option["co2_kg"])
                    self.assertEqual(option["reperes"]["rang_co2"], moins_emettrices + 1)


if __name__ == "__main__":
    unittest.main()
