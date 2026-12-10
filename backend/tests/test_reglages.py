"""Tests de la bulle « Réglages d'affichage » et de la page « Accessibilité ».

Le JavaScript n'a pas de tests automatiques dans ce projet : on vérifie ici ce qui se lit
dans les fichiers (présence sur toutes les pages, rien d'envoyé au serveur, classes du
script connues de la feuille de style) et on **calcule** les contrastes à partir des
couleurs de style.css. Le comportement (clavier, annonces) est vérifié dans un navigateur.
"""

import re
import unittest

from backend import serveur

FRONT = serveur.DOSSIER_FRONTEND
PAGES = ("index.html", "methode.html", "pro.html", "accessibilite.html")
STYLE = (FRONT / "style.css").read_text(encoding="utf-8")
SCRIPT = (FRONT / "reglages.js").read_text(encoding="utf-8")


def lire(page):
    return (FRONT / page).read_text(encoding="utf-8")


def variables(bloc):
    """« --foret: #244B3E; » -> {"foret": "#244B3E"}"""
    return dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})\b", bloc))


def bloc_css(debut):
    """Le contenu entre accolades de la première règle qui commence par « debut »."""
    depart = STYLE.index(debut)
    ouverture = STYLE.index("{", depart)
    return STYLE[ouverture + 1:STYLE.index("}", ouverture)]


def contraste(couleur_1, couleur_2):
    """Rapport de contraste WCAG entre deux couleurs « #RRGGBB »."""
    def luminance(couleur):
        parts = [int(couleur[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        parts = [p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
    claire, sombre = sorted((luminance(couleur_1), luminance(couleur_2)), reverse=True)
    return (claire + 0.05) / (sombre + 0.05)


NORMAL = variables(bloc_css(":root {"))
RENFORCE = {**NORMAL, **variables(bloc_css("html.contraste-renforce {"))}


class TestPresenceSurToutesLesPages(unittest.TestCase):
    def test_script_dans_l_en_tete_et_liens_du_pied(self):
        for page in PAGES:
            with self.subTest(page=page):
                html = lire(page)
                # Dans l'en-tête : les classes sont posées avant l'affichage de la page.
                self.assertIn('<script src="reglages.js"></script>', html.split("</head>")[0])
                pied = html.split('<footer class="pied">')[1]
                self.assertIn('href="accessibilite.html"', pied)
                # Sans script, le lien mène à l'explication de la bulle ; avec, il la rouvre.
                self.assertIn('<a href="accessibilite.html#bulle" data-reglages>Réglages d\'affichage</a>', pied)

    def test_la_bulle_n_est_pas_ecrite_dans_les_pages(self):
        # Elle est construite par reglages.js : une seule définition pour tout le site.
        for page in PAGES:
            self.assertNotIn('id="reglages-bulle"', lire(page))


class TestScript(unittest.TestCase):
    def test_rien_n_est_envoye_au_serveur_ni_a_un_autre_site(self):
        self.assertNotRegex(SCRIPT, r"fetch\(|XMLHttpRequest|sendBeacon|WebSocket|document\.cookie|\.src\s*=")
        self.assertNotRegex(SCRIPT, r"https?://(?!www\.w3\.org/2000/svg)")  # seule adresse : le nom du format SVG

    def test_pas_de_style_ecrit_dans_la_page(self):
        # La politique de sécurité de contenu l'interdirait : tout passe par des classes.
        self.assertNotRegex(SCRIPT, r"\.style\b|cssText|setAttribute\(\s*[\"']style")
        self.assertIn("racine.classList.toggle", SCRIPT)

    def test_stockage_protege(self):
        # Chaque accès à localStorage est dans un « try » : un navigateur qui le refuse ne casse rien.
        for acces in re.finditer(r"localStorage\.", SCRIPT):
            avant = SCRIPT[:acces.start()]
            self.assertGreater(avant.rfind("try {"), avant.rfind("catch ("), "localStorage hors d'un try")

    def test_chaque_classe_du_script_existe_dans_le_style(self):
        classes = re.findall(r'classe: "([a-z-]+)"', SCRIPT)
        self.assertEqual(len(classes), 4)
        for classe in classes + ["texte-125", "texte-150", "texte-200", "etroit-44", "etroit-64", "serre", "avec-bulle"]:
            with self.subTest(classe=classe):
                self.assertIn(f".{classe}", STYLE)

    def test_tailles_proposees(self):
        self.assertIn("const TAILLES = [100, 125, 150, 200];", SCRIPT)
        for taille in (125, 150, 200):
            self.assertIn(f"html.texte-{taille} {{ font-size: {taille}%; }}", STYLE)

    def test_controles_etiquetes_et_annonce(self):
        for morceau in ('type: "radio"', 'type: "checkbox"', 'creer("label"', 'creer("legend"', 'role: "status"',
                        '"aria-expanded"', '"aria-controls"', '"aria-label": NOM', '"Escape"', "Réinitialiser", "Masquer la bulle"):
            self.assertIn(morceau, SCRIPT)


class TestStyle(unittest.TestCase):
    def test_espacement_aux_valeurs_du_critere_1_4_12(self):
        bloc = bloc_css("html.espacement-texte body, html.espacement-texte body *")
        for valeur in ("line-height: 1.5 !important", "letter-spacing: 0.12em !important", "word-spacing: 0.16em !important"):
            self.assertIn(valeur, bloc)
        self.assertIn("html.espacement-texte p { margin-bottom: 2em !important; }", STYLE)

    def test_le_site_suit_les_reglages_de_l_appareil(self):
        self.assertIn("@media (prefers-contrast: more)", STYLE)
        self.assertIn("@media (prefers-reduced-motion: reduce)", STYLE)
        # Mêmes couleurs par la case de la bulle et par le réglage de l'appareil.
        appareil = STYLE[STYLE.index("@media (prefers-contrast: more)"):]
        self.assertEqual(variables(appareil[:appareil.index("}")]), variables(bloc_css("html.contraste-renforce {")))

    def test_la_bulle_ne_s_imprime_pas(self):
        impression = STYLE[STYLE.index("@media print"):]
        self.assertIn(".reglages { display: none !important; }", impression)
        self.assertIn("html { font-size: 100% !important; }", impression)

    def test_la_bulle_n_est_fixe_que_sur_grand_ecran(self):
        # Ailleurs elle passerait au-dessus des lignes d'options : elle est rangée en fin de page.
        self.assertNotIn("position: fixed", bloc_css(".reglages {"))
        grand = STYLE[STYLE.index("@media (min-width: 64rem) and (min-height: 25rem)"):]
        self.assertIn("html:not(.etroit-64) .reglages { position: fixed;", grand[:grand.index("\n}\n")])
        self.assertIn("width: 48px; height: 48px;", bloc_css(".reglages-bulle {"))  # cible d'au moins 44 px

    def test_mise_en_page_grand_ecran_repliee_quand_le_texte_est_agrandi(self):
        for seuil in (44, 64):
            bloc = STYLE[STYLE.index(f"@media (min-width: {seuil}rem) {{"):]
            bloc = bloc[:bloc.index("\n}\n")]
            for ligne in bloc.split("\n")[1:]:
                if re.match(r"^  [^\s/}]", ligne) and "{" in ligne:
                    self.assertTrue(ligne.strip().startswith(f"html:not(.etroit-{seuil})"), ligne)


class TestContrastes(unittest.TestCase):
    """Contrastes calculés à partir des couleurs de style.css (pas mesurés à l'écran)."""

    TEXTES = [("texte", "blanc"), ("texte", "creme"), ("foret", "blanc"), ("foret", "creme"), ("foret", "vert-pale"),
              ("foret", "lime"), ("gris-chaud", "blanc"), ("gris-chaud", "creme"), ("blanc", "foret"), ("erreur", "erreur-fond")]

    def test_sans_reglage_textes_a_4_5(self):
        for texte, fond in self.TEXTES:
            with self.subTest(texte=texte, fond=fond):
                self.assertGreaterEqual(contraste(NORMAL[texte], NORMAL[fond]), 4.5)
        for lettre in "abcde":
            self.assertGreaterEqual(contraste(NORMAL["encre-co2"], NORMAL[f"niveau-{lettre}"]), 4.5)

    def test_contraste_renforce_textes_a_7(self):
        for texte, fond in self.TEXTES:
            with self.subTest(texte=texte, fond=fond):
                self.assertGreaterEqual(contraste(RENFORCE[texte], RENFORCE[fond]), 7)

    def test_contraste_renforce_lettres_a_a_e(self):
        for lettre in "abcde":
            with self.subTest(lettre=lettre):
                avant = contraste(NORMAL["encre-co2"], NORMAL[f"niveau-{lettre}"])
                apres = contraste(RENFORCE["encre-co2"], RENFORCE[f"niveau-{lettre}"])
                self.assertGreaterEqual(apres, 10)
                self.assertGreater(apres, avant)

    def test_contraste_renforce_contours(self):
        # Champs, boutons vert clair (contour forêt ajouté) et contour de l'élément actif.
        self.assertIn("html.contraste-renforce .bouton-secondaire { border-color: var(--foret); }", STYLE)
        for couleur in ("bord-champ", "foret", "focus"):
            self.assertGreaterEqual(contraste(RENFORCE[couleur], RENFORCE["creme"]), 4.5)
        self.assertGreaterEqual(contraste(RENFORCE["filet"], RENFORCE["blanc"]), 3)


class TestPageAccessibilite(unittest.TestCase):
    def test_sections_demandees(self):
        html = lire("accessibilite.html")
        for identifiant in ("verifie", "non-verifie", "limites", "bulle"):
            self.assertIn(f'<h2 id="{identifiant}">', html)
        for mot in ("axe (version 4.14)", "Clavier seul", "lecteur d'écran", "vrai téléphone", "D'autres navigateurs", "personnes concernées"):
            self.assertIn(mot, html)

    def test_aucune_page_ne_se_dit_conforme(self):
        # On écrit ce qui a été testé, jamais que le site est « conforme ».
        for page in PAGES:
            with self.subTest(page=page):
                self.assertNotRegex(lire(page).lower(), r"conform")
        for script in ("app.js", "carte.js", "methode.js", "pro.js", "reglages.js"):
            self.assertNotRegex((FRONT / script).read_text(encoding="utf-8").lower(), r"conform")


if __name__ == "__main__":
    unittest.main()
