# État des lieux n° 2 — 9 décembre 2026

Ce document photographie le projet après les étapes 13, 14 et 15 (préparée). Il sert à préparer quatre chantiers : (1) fiabilité des disponibilités, (2) carte interactive, (3) nouveaux modes (marche, vélo, bateau), (4) refonte de l'interface.

**Comment il a été fait.** Aucun fichier du code n'a été modifié. Tous les appels aux sources ont été faits en réel le 9 décembre 2026, avec un cache vide, et chaque réponse brute est rangée dans `diagnostic/` (104 fichiers, 12 Mo avec les captures ; les longues listes sont tronquées, les clés sont remplacées par `***`). Le contenu de `.env` n'a jamais été affiché : seuls les noms des variables apparaissent ici.

**Convention.** « Non vérifié » = je ne l'ai pas testé réellement pour ce document. Les dates de voyage utilisées : le 16 décembre 2026 (J+7), sauf mention contraire.

**Les cinq découvertes à lire en premier**

1. **Transitous ne connaît les horaires que 28 jours à l'avance.** À partir de J+29, il répond « aucun itinéraire » (ce n'est pas une panne). Le site retire alors le train et le car, avec le message « Aucun trajet en train trouvé par Transitous ce jour-là. », même pour Paris–Lyon (partie B.6).
2. **Le Travel Impact Model a changé ses valeurs** : `valider_sources.py` échoue aujourd'hui sur deux vols sur trois (écarts de +15,6 % et +16,9 %, tolérance 15 %) (partie A.3).
3. **La règle de choix des aéroports se trompe sur des cas simples** : pour Ajaccio, le site prend Figari (à 56 km) et ignore l'aéroport d'Ajaccio (à 5 km) ; pour Dunkerque, il prend Ostende ; il propose un vol La Rochelle–Ostende (partie B.2).
4. **Ajouter un mode à émission nulle fait planter le calcul des repères** dès qu'il y a trois options (division par zéro) (partie D.5).
5. **OpenRouteService fait prendre le bateau à la voiture sans le dire** dans la réponse que le code demande ; il le dit si on ajoute un paramètre (partie D.2).

---

## A. État général

### A.1 État de chaque étape

Tâches de `CLAUDE.md` (les quatre premières) et étapes de `PLAN_SUITE.md` :

| Étape | État | Écart avec le plan |
|---|---|---|
| Tâches 1 à 4 : structure, moteur CO₂, validation des sources, écran de comparaison | Faites | — |
| Étapes 5 à 7 (branchement d'OpenRouteService, Transitous, Travel Impact Model, tarifs SNCF, aéroports) | Faites | Détail dans `ETAT_DES_LIEUX.md` (non relu ligne à ligne pour ce document) |
| 8 — État des lieux | Faite (23 novembre), plus une étape 8 bis de corrections | — |
| 9 — Brancher l'API Impact CO2 | **Partielle (version allégée)** | Pas d'adaptateur ni d'appel pendant une recherche : un script récupère les facteurs et réécrit le fichier JSON |
| 10 — Méthode pour l'avion | Faite (décision du 24 novembre : calcul ADEME) | La question des traînées reste ouverte |
| 11 — Repères de lecture du CO₂ | **Partielle** | Manque la part du budget carbone (valeur et source à fournir) ; le critère « une personne extérieure classe les quatre options » n'a pas été vérifié par l'équipe |
| 12 — Plusieurs segments | Faite | Une seule date pour tout le voyage ; attente de 60 min « à valider » |
| 13 — Robustesse et trajets de référence | Faite (commit `861b366`) | Code HTTP d'un quota dépassé jamais observé en réel |
| 14 — Accessibilité et page Méthode | **Partielle**, non commitée | Aucun essai avec un lecteur d'écran ni avec des personnes concernées : la conformité AA ne peut pas être déclarée |
| 15 — Mise en ligne | **Préparée, non terminée**, non commitée | Le site n'est pas en ligne ; l'hébergeur n'est pas choisi |

### A.2 Arborescence (rôle et taille de chaque fichier)

Tailles en octets, relevées le 9 décembre 2026 (fichiers suivis par Git, plus le cache et `diagnostic/`).

```
CLAUDE.md                28 199   contexte du projet, lu à chaque session
PLAN_SUITE.md             8 515   étapes 8 à 15
ETAT_DES_LIEUX.md        17 342   bilan du 23 novembre (ne pas modifier)
ETAT_DES_LIEUX_2.md               ce document
README.md                 8 890   installation, lancement, tests, mise en ligne, vie privée
.gitignore                        .env, __pycache__/, .pytest_cache/, backend/cache/
.env                              clés (hors Git) : TIM_API_Key, ORS_API_Key, IMPACT_API_Key, TRANSITOUS_CONTACT
Portfolio (PDF)       3 494 789   portfolio du projet (suivi par Git : à retirer si le dépôt devient public)
DA/
  [NOM] · Accueil mobile.pdf                 533 491   maquette de l'accueil
  [NOM] · Identité et design system.pdf    5 191 954   couleurs, police, composants
  [NOM] · Résultats mobile.pdf             1 436 892   maquette des résultats
backend/
  __init__.py                 104
  moteur_co2.py             6 341   distance × facteur, niveau A–E, fourchette
  modeles.py                1 916   classe Option ; forme d'un voyage et d'un segment (en commentaire)
  comparateur.py           11 774   assemble les options de chaque segment ; homonymes
  reperes.py                6 256   libellés, classement, phrase de comparaison, budget
  voyage.py                 4 267   totaux d'un voyage, attente, trois raccourcis
  serveur.py               10 370   serveur web : /comparer, /lieux, /reference, fichiers du site
  adaptateurs/
    __init__.py               265
    commun.py              12 003   appel HTTP, cache, repli, barèmes, fabrication d'une Option
    ors.py                  9 879   OpenRouteService : villes, voiture
    tim.py                  6 838   option avion ; Travel Impact Model (valeur indicative)
    transitous.py           5 094   durée en train et en car
    sncf.py                 4 518   prix du train (fichier SNCF)
    aeroports.py            2 299   aéroports proches d'une ville
  donnees/
    methode.json            1 821   choix de méthode de l'équipe
    facteurs_emission.json  5 077   facteurs ADEME (Impact CO2)
    niveaux_co2.json          975   seuils et libellés A–E
    budget_carbone.json       899   budget annuel (vide)
    bareme.json             3 114   détours, vitesses, temps d'aéroport, attente
    bareme_prix.json        3 118   prix au km
    trajets_reference.json 19 166   3 vols + 12 trajets tous modes (non-régression)
    tarifs_sncf.csv     3 292 453   36 349 lignes de tarifs
    aeroports.csv         269 119   3 245 aéroports
  cache/reponses.json      64 048   réponses des sources (ignoré par Git ; taille du jour)
  tests/                            outils.py + 13 fichiers de tests (un par module), 107 000 octets environ
frontend/
  index.html                8 479   page de recherche et de résultats
  app.js                   39 241   tout le comportement de cette page (876 lignes)
  methode.html             27 029   page « Méthode et limites »
  methode.js                8 933   remplit les tableaux de cette page depuis /reference
  style.css                15 169   styles (313 lignes)
  polices/Manrope-Variable.ttf  164 700 ; polices/OFL.txt  4 387
scripts/
  valider_sources.py        9 304   contrôle en réel de trois sources
  actualiser_facteurs.py    8 352   récupère les facteurs Impact CO2
  relever_trajets_reference.py 4 816 refait les valeurs des douze trajets
  preparer_aeroports.py     1 626   réduit le fichier d'OurAirports
diagnostic/                         réponses brutes de ce document (non suivi par Git)
  captures/                         15 captures d'écran
```

### A.3 Python, dépendances, lancement, tests

- **Python 3.12.7** sur le poste où ce relevé est fait. Version minimale exigée : non vérifiée (le code utilise `float | None`, donc au moins 3.10).
- **Dépendances : aucune.** `pytest` (9.2.0 ici) sert seulement à lancer les tests.
- **Lancement** : `python -m backend.serveur` → http://localhost:8000/ (variables `HOTE` et `PORT` pour changer).
- **Tests** : `python -m pytest backend/tests -q` → **191 tests et 199 sous-tests passent** en 7 s, sans Internet.

| Fichier | Tests | Fichier | Tests |
|---|---|---|---|
| test_comparateur | 36 | test_serveur | 13 |
| test_voyage | 22 | test_tim | 13 |
| test_ors | 19 | test_actualiser_facteurs | 11 |
| test_moteur_co2 | 18 | test_cache | 10 |
| test_reperes | 16 | test_sncf, test_trajets_reference | 9 et 9 |
| test_baremes | 8 | test_transitous | 7 |

**Ce que les tests ne couvrent pas :**

- le JavaScript (aucun test : formulaire, tri, étapes, totaux recalculés dans la page) ;
- les vraies sources : elles sont toujours simulées. Un changement de format ou de comportement d'une API (comme l'horizon de 28 jours de Transitous) passe inaperçu ;
- `aeroports.py` n'a pas de fichier de tests à lui (testé à travers `test_comparateur` et `test_tim`) ;
- l'affichage dans un navigateur, la charge (plusieurs visiteurs), l'hébergement ;
- la justesse des valeurs : les trajets de référence disent ce que le site calcule, pas que c'est juste.

**`python scripts/valider_sources.py` (9 décembre) : 2 sources sur 3.**

| Contrôle | Résultat |
|---|---|
| Travel Impact Model, Paris–Lyon (ORY–LYS) | **Hors tolérance** : 73 kg, attendu 62 (+16,9 %) |
| Travel Impact Model, Paris–Barcelone (ORY–BCN) | OK : 90 kg, attendu 85 (+6,2 %) |
| Travel Impact Model, Paris–Bangkok (ORY–DMK) | **Hors tolérance** : 768 kg, attendu 665 (+15,6 %) |
| OpenRouteService, Paris–Lyon en voiture | OK : 465 km, 4 h 33 |
| Impact CO2, sept facteurs | OK : identiques au fichier local (relevé du 24 novembre) |

Le modèle de Google s'annonce en version 4.0.0 datée du 9 décembre 2026. Ces valeurs ne servent qu'à titre indicatif (ni niveau, ni classement). À noter : le cache local garde l'ancienne valeur pendant 30 jours ; la capture d'écran des résultats affiche donc encore 62 kg pour Paris–Lyon.

### A.4 Routes du backend

| Route | Paramètres | Réponse |
|---|---|---|
| `GET /comparer` | `depart`, `arrivee`, `date` (AAAA-MM-JJ), `etape1` à `etape5`, et pour chaque lieu un `…_point` facultatif (« longitude,latitude ») | 200 : le voyage ; 200 avec `a_preciser` : question entre homonymes ; 400 : demande mal formée ; 404 : ville introuvable ; 503 : géocodage en panne |
| `GET /lieux?texte=gren` | au moins 3 lettres, 100 caractères au plus | `{"lieux": [...]}` (10 propositions), ou `"indisponible": true` |
| `GET /reference` | aucun | les fichiers de configuration, pour la page Méthode |
| tout autre chemin | — | fichiers de `frontend/` |

Toutes les réponses portent les en-têtes de sécurité (`Content-Security-Policy: default-src 'self'`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`).

**Exemple réel, un segment** — `/comparer?depart=Lyon&arrivee=Grenoble&date=2026-12-16` (fichier complet : `diagnostic/A_comparer_un_segment_lyon_grenoble_par_nom.json`, 4 909 octets). Les options bus et voiture et deux raccourcis sont abrégés ici ; ils ont exactement la même forme que ceux montrés.

```json
{
 "etapes": [
  {"ville": "Lyon", "region": "Rhône", "pays": "France", "lon": 4.840823, "lat": 45.752181,
   "nom": "Lyon, Rhône, France", "source": "OpenRouteService"},
  {"ville": "Grenoble", "region": "Isère", "pays": "France", "lon": 5.718545, "lat": 45.177879,
   "nom": "Grenoble, Isère, France", "source": "OpenRouteService"}
 ],
 "date": "2026-12-16",
 "segments": [
  {
   "depart": { "…": "même objet que etapes[0]" },
   "arrivee": { "…": "même objet que etapes[1]" },
   "options": [
    {
     "mode": "train",
     "distance_km": 102.97330373360715,
     "duree_min": 116.0,
     "prix_min": 10.0,
     "prix_max": 31.0,
     "type_prix": "indicatif",
     "co2_kg": 0.23683859858729644,
     "intensite_g_pkm": 2.3,
     "niveau": "A",
     "incertitude": [0.2059466074672143, 3.089199112008215],
     "source": {
      "distance": "Barème (à valider) : vol d'oiseau × coefficient de détour",
      "duree": "Transitous",
      "prix": "SNCF Voyageurs, Tarifs TGV INOUI et OUIGO (ODbL), 2de classe plein tarif, fichier du 2026-03-17",
      "co2": "Impact CO2 (ADEME), récupéré le 2026-11-24 : TGV (à valider)"
     },
     "co2_indicatif": null,
     "remarques": [],
     "reperes": {
      "niveau_libelle": "très faible",
      "rang_co2": 1,
      "classement": "1re option sur 3 : la moins émettrice.",
      "comparaison": "Émet 49 fois moins de CO₂ que la voiture sur ce trajet.",
      "part_budget_pct": null
     }
    },
    { "mode": "bus", "distance_km": 112.33, "duree_min": 117.0, "prix_min": 2, "prix_max": 9, "co2_kg": 3.72, "niveau": "B", "…": "…" },
    { "mode": "voiture", "distance_km": 104.9993, "duree_min": 72.795, "prix_min": 10, "prix_max": 29, "co2_kg": 11.61, "niveau": "C", "…": "…" }
   ],
   "sans_option": {
    "avion": "Pas d'aéroport à moins de 100 km d'une des deux villes, ou même aéroport pour les deux."
   }
  }
 ],
 "raccourcis": {
  "moins_emetteur": {
   "modes": ["train"], "distance_km": 102.97330373360715, "duree_min": 116.0, "attente_totale_min": 0,
   "prix_min": 10.0, "prix_max": 31.0, "co2_kg": 0.23683859858729644, "intensite_g_pkm": 2.3,
   "niveau": "A", "niveau_libelle": "très faible",
   "incertitude": [0.2059466074672143, 3.089199112008215], "part_budget_pct": null
  },
  "plus_rapide": { "modes": ["voiture"], "…": "…" },
  "moins_cher": { "modes": ["bus"], "…": "…" }
 },
 "attente_entre_segments_min": 60,
 "niveaux": [
  {"lettre": "A", "libelle": "très faible", "en_dessous_de": 10},
  {"lettre": "B", "libelle": "faible", "en_dessous_de": 50},
  {"lettre": "C", "libelle": "moyen", "en_dessous_de": 120},
  {"lettre": "D", "libelle": "élevé", "en_dessous_de": 200},
  {"lettre": "E", "libelle": "très élevé", "en_dessous_de": null}
 ],
 "budget_carbone": null,
 "facteurs": {"source": "API Impact CO2 (ADEME)", "date": "2026-11-24"},
 "avertissements": [
  "La date ne sert qu'à la durée en train et en bus. Prix, CO2 et durées en voiture et en avion n'en dépendent pas.",
  "Les prix sont indicatifs : ce sont des fourchettes, pas des tarifs à la date demandée.",
  "Facteurs d'émission et barèmes sont provisoires (« à valider »)."
 ]
}
```

**Exemple réel, plusieurs segments** — Paris → Barcelone → Madrid (fichier complet : `diagnostic/A_comparer_trois_lieux_paris_barcelone_madrid.json`, 9 452 octets). Mêmes clés ; ce qui change :

```json
{
 "etapes": ["Paris", "Barcelone", "Madrid (trois objets lieu)"],
 "segments": [
  {"depart": "Paris", "arrivee": "Barcelone", "options": ["avion", "train", "bus", "voiture"], "sans_option": {}},
  {"depart": "Barcelone", "arrivee": "Madrid", "options": ["avion", "train", "voiture"],
   "sans_option": {"bus": "Aucun trajet en car trouvé par Transitous ce jour-là."}}
 ],
 "raccourcis": {
  "moins_emetteur": {"modes": ["train", "train"], "distance_km": 1467.48, "duree_min": 718.0,
                     "attente_totale_min": 60, "prix_min": 58, "prix_max": 396, "co2_kg": 3.375,
                     "intensite_g_pkm": 2.3, "niveau": "A", "niveau_libelle": "très faible"},
  "plus_rapide": {"modes": ["avion", "train"], "duree_min": 605.37, "co2_kg": 186.63,
                  "intensite_g_pkm": 135.06, "niveau": "D"},
  "moins_cher": {"modes": ["bus", "train"], "duree_min": 1125.0, "prix_min": 42, "prix_max": 230, "co2_kg": 34.26}
 }
}
```

Autres réponses relevées : question entre homonymes (`A_comparer_homonymes_brest_lyon.json`), ville introuvable (404, « Ville introuvable : « Xyzzyqqw ». Vérifiez l'orthographe. », `A_comparer_erreur_ville_introuvable.json`), menu de villes (`A_lieux_gren.json`).

### A.5 Modèle de données

Seule `Option` est une classe (`backend/modeles.py`). Le voyage et le segment sont des dictionnaires.

**Option**

| Champ | Type | Contenu |
|---|---|---|
| `mode` | texte | `avion`, `train`, `bus`, `voiture` |
| `distance_km` | nombre | distance du segment |
| `duree_min` | nombre ou vide | durée estimée |
| `prix_min`, `prix_max` | nombre ou vide | fourchette en euros |
| `type_prix` | texte ou vide | toujours `indicatif` aujourd'hui |
| `co2_kg` | nombre | émissions par passager |
| `intensite_g_pkm` | nombre | g CO₂e par passager·km |
| `niveau` | texte | lettre A à E |
| `incertitude` | deux nombres ou vide | CO₂ minimum et maximum, en kg |
| `source` | dictionnaire | un texte par valeur : `distance`, `duree`, `prix`, `co2` |
| `co2_indicatif` | dictionnaire ou vide | `co2_kg`, `intensite_g_pkm`, `source` (seconde estimation, pour information) |
| `remarques` | liste de textes | mises en garde |
| `reperes` | dictionnaire, ajouté par `reperes.py` | `niveau_libelle`, `rang_co2`, `classement`, `comparaison`, `part_budget_pct` |

**Segment** : `depart` (lieu), `arrivee` (lieu), `options` (liste), `sans_option` (`{mode: raison}`).

**Lieu** : `ville`, `region`, `pays`, `lon`, `lat`, `nom`, `source`.

**Voyage** (réponse de `/comparer`) : `etapes` (lieux), `date`, `segments`, `raccourcis` (ou vide si un segment n'a aucune option), `attente_entre_segments_min`, `niveaux`, `budget_carbone`, `facteurs` (source et date), `avertissements`.

**Total** (chaque raccourci) : `modes`, `distance_km`, `duree_min`, `attente_totale_min`, `prix_min`, `prix_max`, `co2_kg`, `intensite_g_pkm`, `niveau`, `niveau_libelle`, `incertitude`, `part_budget_pct`.

À savoir pour les chantiers : **aucun de ces objets ne contient de tracé, d'horaire, de nom de gare ou d'aéroport structuré** (les codes d'aéroport n'apparaissent que dans le texte de `source.distance`).

### A.6 Fichiers de configuration (contenu intégral)

**Règle générale : aucune valeur n'est « validée ».** La seule décision d'équipe enregistrée est `co2_avion.methode = ademe` (24 novembre 2026). Tout le reste est « à valider », et le budget carbone est vide.

#### `backend/donnees/methode.json`

```json
{
  "explication": "Choix de méthode du calcul du CO2. Les changer ici suffit : aucun code à modifier. La page « Méthode et limites » lit ce fichier.",
  "co2_avion": {
    "methode": "ademe",
    "methodes_possibles": {
      "ademe": "Distance × facteur ADEME (Impact CO2), comme pour le train, le car et la voiture. La valeur du Travel Impact Model est affichée à titre indicatif.",
      "tim": "Valeur du Travel Impact Model (Google). Le calcul ADEME est affiché à titre indicatif, et sert de repli si la source ne répond pas."
    },
    "decision": "Décision de l'équipe du 2026-11-24 : méthode « ademe ».",
    "raison": "Comparaison homogène : les quatre modes sont calculés avec la même formule et la même source de facteurs. Avec le Travel Impact Model pour le seul avion, l'avion ressortait deux à trois fois plus bas que par le calcul ADEME, et parfois sous la voiture.",
    "valeur_indicative": "La valeur de l'autre méthode est affichée avec sa source. Elle ne sert ni au niveau A-E, ni au classement, ni aux totaux."
  },
  "options_ademe": {
    "explication": "Réglages du calcul ADEME, les mêmes pour tous les modes. Vérifiés le 2026-11-24 sur l'API Impact CO2 (paramètres includeConstruction et ignoreRadiativeForcing) et dans son code source.",
    "construction_des_vehicules": false,
    "trainees_de_condensation": true,
    "a_decider": "ATTENTION, À TRANCHER EN ÉQUIPE : les facteurs ADEME de l'avion INCLUENT les traînées de condensation (réglage par défaut d'Impact CO2), alors que le portfolio et CLAUDE.md annonçaient qu'elles étaient exclues. Elles pèsent 45 % du facteur de l'avion. Passer « trainees_de_condensation » à false les retire du calcul. La valeur active n'a pas été changée : c'est celle utilisée depuis le début du projet."
  }
}
```

| Valeur | État | Source |
|---|---|---|
| `co2_avion.methode = ademe` | **Validée** (décision d'équipe du 24 novembre) | équipe |
| `construction_des_vehicules = false` | à valider | réglage de départ du projet |
| `trainees_de_condensation = true` | **à trancher** | réglage par défaut d'Impact CO2 |

#### `backend/donnees/niveaux_co2.json`

```json
{
  "statut": "à valider",
  "unite": "g CO2e par passager·km",
  "regle": "La liste se lit dans l'ordre. Le niveau retenu est le premier dont l'intensité est strictement inférieure à « en_dessous_de ». Le dernier niveau (null) prend tout le reste. Une valeur pile sur un seuil passe donc au niveau le plus émetteur (10 donne B, 200 donne E).",
  "libelles": "Chaque niveau porte une lettre ET un libellé en mots : le site n'utilise jamais la couleur seule. « très faible » et « très élevé » viennent de la direction artistique ; les trois libellés du milieu sont une proposition, à valider.",
  "niveaux": [
    { "lettre": "A", "libelle": "très faible", "en_dessous_de": 10 },
    { "lettre": "B", "libelle": "faible", "en_dessous_de": 50 },
    { "lettre": "C", "libelle": "moyen", "en_dessous_de": 120 },
    { "lettre": "D", "libelle": "élevé", "en_dessous_de": 200 },
    { "lettre": "E", "libelle": "très élevé", "en_dessous_de": null }
  ]
}
```

Seuils 10, 50, 120, 200 : à valider (proposition provisoire du portfolio). Libellés « faible », « moyen », « élevé » : à valider (proposition) ; « très faible » et « très élevé » : direction artistique.

#### `backend/donnees/budget_carbone.json`

```json
{
  "statut": "à fournir par l'équipe",
  "explication": "Budget carbone annuel par personne. Il sert à afficher, sur chaque option, la part de ce budget que le trajet représente (par exemple « 5 % du budget carbone annuel »). Tant que « valeur_kg_par_an » vaut null, le site n'affiche pas ce repère : aucune valeur n'est inventée.",
  "valeur_kg_par_an": null,
  "source": null,
  "comment_remplir": "Mettre la valeur en kg de CO2e par personne et par an (un nombre, par exemple 2000 pour 2 tonnes) et, dans « source », la référence exacte : organisme, document, année, lien. Sans source, le repère reste masqué.",
  "piste_non_verifiee": "La maquette de la direction artistique affiche « 5,2 % du budget carbone annuel » pour 104 kg, ce qui correspond à 2 000 kg par an. Ce chiffre de la maquette n'est pas sourcé : à l'équipe de choisir la valeur et de citer sa source."
}
```

Valeur et source : **absentes, à fournir par l'équipe.**

#### `backend/donnees/bareme.json`

```json
{
  "statut": "à valider",
  "avertissement": "Valeurs PROVISOIRES, utilisées seulement quand une source ne répond pas et qu'il n'y a rien en cache. Elles sont calées sur UN SEUL trajet (Paris-Lyon, relevé du 2026-11-12) : à vérifier sur les trajets de référence avant de s'y fier.",
  "methode": "distance estimée = distance à vol d'oiseau × coefficient_detour ; durée estimée = distance estimée ÷ vitesse_km_h (vitesse moyenne de porte à porte).",
  "releve_paris_lyon": {
    "vol_d_oiseau_km": 392,
    "voiture": "OpenRouteService : 465 km en 4 h 33",
    "train": "Transitous : 2 h 20 de centre à centre (TGV + métro). Distance par le rail d'environ 430 km : chiffre non vérifié.",
    "bus": "Transitous : 6 h 28 de centre à centre (car longue distance + métro). Distance par la route supposée égale à celle de la voiture."
  },
  "modes": {
    "voiture": { "coefficient_detour": 1.2, "vitesse_km_h": 100 },
    "train": { "coefficient_detour": 1.1, "vitesse_km_h": 185 },
    "bus": { "coefficient_detour": 1.2, "vitesse_km_h": 70 },
    "avion": {
      "vitesse_km_h": 880,
      "temps_decollage_atterrissage_min": 40,
      "temps_aeroport_min": 150,
      "temps_acces_aeroport_min": 45
    }
  },
  "duree_avion": {
    "methode": "durée = 2 × temps_acces_aeroport_min + temps_aeroport_min + temps_decollage_atterrissage_min + distance ÷ vitesse_km_h × 60. La distance est celle à vol d'oiseau entre les deux aéroports.",
    "hypotheses": [
      "Vol direct : une escale n'est pas comptée. Or le site ne sait pas si un vol direct existe : la durée est donc un minimum.",
      "Temps de vol = une part fixe (roulage, montée, descente : 40 min) + la distance à 880 km/h. Ces deux chiffres sont calés sur DEUX durées de vol citées de mémoire, NON VÉRIFIÉES : Paris-Nice (690 km) en 1 h 30 environ et Paris-Bangkok (9 450 km) en 11 h 20 environ.",
      "Temps d'aéroport = 150 min : arriver 2 h avant le départ, puis 30 min pour sortir à l'arrivée. NON VÉRIFIÉ, c'est une convention à choisir en équipe (un vol intérieur demande moins, un long-courrier souvent plus).",
      "Trajet entre la ville et l'aéroport = 45 min, compté deux fois (au départ et à l'arrivée), pour comparer l'avion de centre à centre comme le train et le car. NON VÉRIFIÉ : c'est une valeur unique, à valider, alors que le vrai temps dépend de chaque aéroport (Orly est à 14 km de Paris, Beauvais à 70 km)."
    ]
  },
  "a_verifier": [
    "La vitesse du train (185 km/h) vient d'une ligne à grande vitesse : elle est trop optimiste pour un train classique.",
    "Le barème ne sait pas si le trajet existe vraiment (pas de route ou de train entre deux continents)."
  ],
  "voyage": {
    "attente_entre_segments_min": 60,
    "hypothese": "Temps d'attente compté entre deux segments d'un voyage (changer de gare, attendre le départ suivant). NON VÉRIFIÉ : c'est une convention unique, à valider en équipe. En réalité, on peut aussi bien enchaîner en 20 minutes que passer la nuit sur place."
  }
}
```

| Valeur | État | Source |
|---|---|---|
| Détours 1,2 / 1,1 / 1,2 ; vitesses 100 / 185 / 70 km/h | à valider | calées sur le seul Paris–Lyon (relevé du 12 novembre) |
| Avion : 880 km/h, 40 min de part fixe | à valider | deux durées citées de mémoire, non vérifiées |
| Avion : 150 min d'aéroport, 45 min d'accès | à valider | conventions, sans source |
| Attente entre segments : 60 min | à valider | convention, sans source |

Rappel : la distance du train et du car vient **toujours** de ce barème (Transitous ne la donne pas… dans ce que le code lit : voir C.2).

#### `backend/donnees/bareme_prix.json`

```json
{
  "statut": "à valider",
  "avertissement": "Prix INDICATIFS et PROVISOIRES, en euros par km et par voyageur, aller simple. Ils donnent un ordre de grandeur, pas un tarif : toujours afficher la fourchette, jamais une valeur unique. Chaque mode précise d'où viennent ses chiffres et ce qui n'a pas été vérifié.",
  "methode": "prix minimum = distance × prix_min_eur_km ; prix maximum = distance × prix_max_eur_km, arrondis à l'euro. Comme pour les facteurs d'émission, un mode peut avoir plusieurs tranches de distance.",
  "releve_le": "2026-11-12",
  "modes": {
    "voiture": {
      "tranches": [
        { "jusqu_a_km": null, "prix_min_eur_km": 0.10, "prix_max_eur_km": 0.28 }
      ],
      "hypotheses": [
        "Une seule personne dans la voiture (comme pour le facteur d'émission) : elle paie tout.",
        "Seuls le carburant et les péages sont comptés. Ni usure, ni assurance, ni stationnement, ni location.",
        "Carburant : 2,00 à 2,20 €/L. RELEVÉ le 2026-11-12 (moyenne nationale E10, SP95 et gazole, données ouvertes prix-carburants, data.economie.gouv.fr).",
        "Consommation : 5 à 8 L/100 km. NON VÉRIFIÉ, ordre de grandeur.",
        "Péages : de 0 (route sans péage) à 0,10 €/km (autoroute). NON VÉRIFIÉ, ordre de grandeur.",
        "Minimum = 5 L × 2,00 € ÷ 100 = 0,10 €/km. Maximum = 8 L × 2,20 € ÷ 100 + 0,10 = 0,28 €/km."
      ]
    },
    "train": {
      "tranches": [
        { "jusqu_a_km": null, "prix_min_eur_km": 0.04, "prix_max_eur_km": 0.27 }
      ],
      "hypotheses": [
        "Sert seulement quand le trajet n'est pas dans le fichier des tarifs SNCF (tarifs_sncf.csv).",
        "Calé sur UN SEUL trajet : Paris-Lyon, 16 à 115 € en 2de classe plein tarif (fichier SNCF), pour 433 km estimés.",
        "C'est un tarif de train à grande vitesse en France : rien ne dit qu'il vaut pour un train régional ou à l'étranger."
      ]
    },
    "bus": {
      "tranches": [
        { "jusqu_a_km": null, "prix_min_eur_km": 0.02, "prix_max_eur_km": 0.08 }
      ],
      "hypotheses": [
        "NON VÉRIFIÉ : ordre de grandeur des cars longue distance en France, sans relevé. À remplacer par des prix relevés sur les trajets de référence."
      ]
    },
    "avion": {
      "tranches": [
        { "jusqu_a_km": 1000, "prix_min_eur_km": 0.06, "prix_max_eur_km": 0.30 },
        { "jusqu_a_km": 5000, "prix_min_eur_km": 0.04, "prix_max_eur_km": 0.15 },
        { "jusqu_a_km": null, "prix_min_eur_km": 0.03, "prix_max_eur_km": 0.10 }
      ],
      "hypotheses": [
        "NON VÉRIFIÉ : ordres de grandeur sans relevé. C'est le barème le plus fragile, le prix d'un vol dépend surtout de la date et de l'avance de réservation, peu de la distance.",
        "Classe économique, aller simple, vol direct, sans bagage en soute ni trajet vers l'aéroport.",
        "Trois tranches, car le prix au km baisse quand le vol s'allonge (les coûts de décollage et d'aéroport pèsent moins).",
        "Un prix au km sous-estime les vols très courts : 300 km donneraient 18 € au minimum."
      ]
    }
  }
}
```

| Valeur | État | Source |
|---|---|---|
| Voiture 0,10–0,28 €/km | à valider | carburant relevé le 12 novembre (data.economie.gouv.fr) ; consommation et péages non vérifiés |
| Train 0,04–0,27 €/km | à valider | un seul trajet du fichier SNCF (Paris–Lyon) |
| Car 0,02–0,08 €/km | à valider | aucune (ordre de grandeur) |
| Avion, trois tranches | à valider | aucune (ordre de grandeur) |

#### `backend/donnees/facteurs_emission.json`

```json
{
  "statut": "à valider",
  "unite": "g CO2e par passager·km",
  "avertissement": "Valeurs PROVISOIRES. Elles servent à faire tourner le moteur et ses tests. Elles doivent être vérifiées dans la Base Empreinte ADEME et validées par l'équipe avant d'être affichées comme définitives. Quand un facteur est validé, passer son « statut » à « validé ».",
  "releve": {
    "source": "API Impact CO2 (ADEME)",
    "url": "https://impactco2.fr/api/v1/transport",
    "date": "2026-11-24",
    "recupere_par": "scripts/actualiser_facteurs.py",
    "reglages": "Sans la construction des véhicules, une personne par véhicule. Le facteur de l'avion contient les traînées de condensation ; leur part est notée « dont_trainees_g_pkm », et methode.json dit si le calcul les compte.",
    "fourchettes": "Les bornes min et max viennent des ordres de grandeur ADEME cités dans le Portfolio (partie 1.3.2), sauf pour le bus (voir sa note)."
  },
  "modes": {
    "avion": {
      "id_impact_co2": 1,
      "tranches": [
        { "jusqu_a_km": 1000, "facteur_g_pkm": 224.2, "libelle": "Avion trajet court", "dont_trainees_g_pkm": 101.0 },
        { "jusqu_a_km": 2000, "facteur_g_pkm": 184.3, "libelle": "Avion trajet moyen", "dont_trainees_g_pkm": 83.0 },
        { "jusqu_a_km": 5000, "facteur_g_pkm": 166.5, "libelle": "Avion trajet moyen à long", "dont_trainees_g_pkm": 75.0 },
        { "jusqu_a_km": null, "facteur_g_pkm": 177.6, "libelle": "Avion trajet long", "dont_trainees_g_pkm": 80.0 }
      ],
      "min_g_pkm": 145,
      "max_g_pkm": 290,
      "source": "Impact CO2 (ADEME), récupéré le 2026-11-24",
      "statut": "à valider",
      "a_verifier": [
        "RÉPONSE TROUVÉE le 2026-11-24 : OUI, ces facteurs incluent les traînées de condensation (101 g sur 224,2 pour un vol court, soit 45 %). Le projet annonçait les exclure : à trancher en équipe. Le réglage est dans methode.json (« trainees_de_condensation »).",
        "Le facteur change d'un coup à 1 000, 2 000 et 5 000 km : un vol de 1 001 km ressort avec moins de CO2 qu'un vol de 1 000 km. C'est un effet connu des facteurs par tranche.",
        "Fourchette 145 à 290 : ordre de grandeur du Portfolio, pas une incertitude officielle ADEME.",
        "Fourchette 145 à 290 : elle n'a de sens qu'avec les traînées. Sans elles, les facteurs (91,5 à 123,2) sont sous la borne basse : dans ce cas, aucune fourchette n'est affichée pour l'avion."
      ]
    },
    "train": {
      "id_impact_co2": 2,
      "tranches": [ { "jusqu_a_km": null, "facteur_g_pkm": 2.3, "libelle": "TGV" } ],
      "min_g_pkm": 2,
      "max_g_pkm": 30,
      "source": "Impact CO2 (ADEME), récupéré le 2026-11-24",
      "statut": "à valider",
      "a_verifier": [
        "Valeur centrale = TGV (identifiant 2). L'API distingue quatre trains (relevé du 2026-11-24) : TGV 2,3 ; Intercités 5,8 (identifiant 3) ; RER ou Transilien 6,6 (identifiant 14) ; TER 22,9 (identifiant 15). La fourchette 2 à 30 couvre du TGV au TER.",
        "Faut-il distinguer TGV, Intercités et TER dans l'outil ? À trancher en équipe.",
        "Facteurs valables pour la France (électricité peu carbonée). Un train à l'étranger peut émettre nettement plus."
      ]
    },
    "bus": {
      "id_impact_co2": 6,
      "tranches": [ { "jusqu_a_km": null, "facteur_g_pkm": 33.14, "libelle": "Autocar thermique" } ],
      "min_g_pkm": 33.1,
      "max_g_pkm": 37.6,
      "source": "Impact CO2 (ADEME), récupéré le 2026-11-24",
      "statut": "à valider",
      "a_verifier": [
        "Le Portfolio ne donne pas d'ordre de grandeur pour le bus. La fourchette est donc faute de mieux l'écart entre « sans construction » (33,1) et « avec construction » (37,6) : c'est un choix de périmètre, pas une vraie incertitude.",
        "Il s'agit de l'autocar longue distance, pas du bus urbain (113,5 dans le même relevé)."
      ]
    },
    "voiture": {
      "id_impact_co2": 4,
      "tranches": [ { "jusqu_a_km": null, "facteur_g_pkm": 110.56, "libelle": "Voiture thermique, une personne à bord" } ],
      "min_g_pkm": 100,
      "max_g_pkm": 220,
      "source": "Impact CO2 (ADEME), récupéré le 2026-11-24",
      "statut": "à valider",
      "a_verifier": [
        "Valeur pour UNE personne dans la voiture. À deux, le CO2 par passager est divisé par deux (55,3). Le nombre de passagers n'est pas encore pris en compte par le moteur.",
        "Avec la construction du véhicule, le même relevé donne 142,3.",
        "Voiture thermique uniquement (électrique : 12,1 dans le même relevé)."
      ]
    }
  }
}
```

(Seule la mise en page des tranches est resserrée ici ; les valeurs sont celles du fichier.)

| Valeur | État | Source |
|---|---|---|
| Facteurs (224,2 ; 184,3 ; 166,5 ; 177,6 ; 2,3 ; 33,14 ; 110,56) | à valider (récupérés, pas validés) | API Impact CO2, 24 novembre ; **revérifiés identiques le 9 décembre** |
| Fourchettes avion, train, voiture | à valider | ordres de grandeur du portfolio |
| Fourchette du car | à valider | écart avec/sans construction (faute de mieux) |

#### `backend/donnees/trajets_reference.json` (résumé, 710 lignes)

Deux blocs : `trajets` (trois vols : Paris–Lyon, Paris–Barcelone, Paris–Bangkok, avec la valeur ADEME attendue et la valeur du Travel Impact Model du 24 novembre) et `tous_modes` (douze trajets relevés le 9 décembre pour un voyage le 15, tolérance 2 %). Les valeurs du Travel Impact Model de ce fichier sont **dépassées** (voir A.3).

### A.7 Une recherche jamais vue : appels, temps, quotas

Mesuré avec un cache vide (les fichiers `B1…B8` de `diagnostic/` gardent chaque appel).

| Appel | Nombre par segment | Temps mesuré |
|---|---|---|
| Géocodage OpenRouteService | 1 par ville tapée sans position (0 si choisie dans le menu) | 0,5 s |
| Travel Impact Model | 1 (0 s'il n'y a pas d'aéroport) | 0,35 s environ |
| Transitous | 2 (train, car) | 0,4 à 1,9 s chacun |
| Itinéraire OpenRouteService | 1 | 0,4 à 0,9 s |

Les quatre modes d'un segment sont interrogés l'un après l'autre ; les segments, trois à la fois.

| Recherche (cache vide) | Appels | Temps total |
|---|---|---|
| Lyon → Grenoble, noms tapés | 2 géocodages, 2 Transitous, 1 itinéraire | 4,0 s |
| Paris → Lyon, positions fournies | 1 TIM, 2 Transitous, 1 itinéraire | 3,4 s |
| Paris → Bangkok | idem (l'itinéraire est refusé tout de suite) | 1,4 s |
| Paris → Barcelone → Madrid | 2 TIM, 4 Transitous, 2 itinéraires | 4,1 s |
| Menu de villes (`/lieux?texte=gren`) | 1 autocomplétion | 0,26 s |

Avec le cache, la même recherche répond en 0,02 s (mesuré dans le navigateur : 19 ms).

**Quotas (en-têtes `X-Ratelimit-*` d'OpenRouteService, relevés le 9 décembre après tous mes essais) :**

| Service | Limite par jour | Restant |
|---|---|---|
| Géocodage (recherche, autocomplétion, inverse) | 3 000 | 2 914 |
| Itinéraires (tous profils confondus) | 2 000 | 1 950 environ |
| Isochrones | 500 | 499 |
| Matrice de distances | 500 | 499 |
| Rattachement à la route (« snap ») | 2 000 | 1 999 |

Transitous, Travel Impact Model, Impact CO2 : **aucun en-tête de quota** dans leurs réponses ; leurs limites sont non vérifiées. Rien ne protège ces quotas dans le code (pas de limite par visiteur).

### A.8 Cache

- Un seul fichier : `backend/cache/reponses.json` (64 048 octets aujourd'hui), ignoré par Git, sans clé d'API, protégé par un verrou pour les fils d'exécution.
- Clés : `ors:voiture:<départ>:<arrivée>`, `transitous:<mode>:<départ>:<arrivée>:<date>`, et de même pour le géocodage, le menu de villes et le Travel Impact Model.
- Une vraie réponse sert 30 jours ; au-delà, la source est réinterrogée et l'ancienne réponse ne sert que de secours.
- Une réponse « rien trouvé » sert 24 heures et jamais de secours.
- Limites : le fichier grossit sans fin (aucun ménage) ; il est relu et réécrit en entier à chaque appel ; chez un hébergeur au disque non durable, il est perdu à chaque redémarrage (non vérifié, dépend de l'hébergeur).
- Conséquence vue aujourd'hui : une réponse « aucun train » à J+29 reste 24 h en cache, et une valeur du Travel Impact Model reste 30 jours même si le modèle change.

### A.9 Hébergement

**Aucun.** Le site ne tourne qu'en local (127.0.0.1:8000). Pas de fournisseur, pas d'adresse, donc pas de limite ni de différence observable avec le local. Trois hébergeurs sont proposés dans `README.md` (Render, Koyeb, alwaysdata) ; leurs conditions viennent de sites tiers et sont **non vérifiées**. Ce qui est prêt côté code : `HOTE`, `PORT`, clés lues dans l'environnement, journal sans adresse IP, en-têtes de sécurité.

### A.10 Git, bugs connus, décisions en attente

**Git** : branche `main`, à jour avec `origin/main` (commit `861b366`, « robustesse et ajout tri »), 11 commits. **Non commités** : les étapes 14 et 15 (`CLAUDE.md`, `README.md`, `backend/serveur.py`, `backend/tests/test_serveur.py`, les cinq fichiers de `frontend/`), plus `ETAT_DES_LIEUX_2.md` et `diagnostic/` (nouveaux, non suivis).

**Bugs et défauts connus** (ceux de `CLAUDE.md`, plus ceux trouvés aujourd'hui, marqués *nouveau*) :

- *nouveau* — train et car disparaissent pour toute date à plus de 28 jours ;
- *nouveau* — choix des aéroports : un grand aéroport lointain l'emporte sur un aéroport moyen tout proche (Ajaccio → Figari) ;
- *nouveau* — `valider_sources.py` échoue (valeurs du Travel Impact Model dépassées dans `trajets_reference.json`) ;
- *nouveau* — division par zéro dans `reperes.py` et `voyage.py` avec une émission ou une distance nulle (sans effet avec les quatre modes actuels) ;
- la position d'une ville change la réponse de Transitous (Madrid) ;
- la voiture prend le ferry, compté comme de la route ;
- un vol peut être proposé là où aucun vol direct n'existe ;
- train et car proposés par barème quand Transitous est en panne ;
- forfait unique de 45 min vers l'aéroport ; facteur du TGV français appliqué partout ;
- quotas non protégés ; aucun test du JavaScript.

**Décisions en attente de l'équipe** : hébergeur ; budget carbone annuel (valeur et source) ; traînées de condensation ; validation des facteurs, des seuils A–E, des libellés, des barèmes ; attente de 60 min ; milieu des fourchettes pour « le moins cher » ; nom du site (« [NOM] ») ; distinction TGV / Intercités / TER ; retrait du PDF du portfolio si le dépôt devient public ; essais avec un lecteur d'écran.

---

## B. Disponibilités (chantier 1)

### B.1 Comment le code décide qu'une option existe

| Mode | L'option existe si… | Ce qui n'est pas vérifié |
|---|---|---|
| Avion | les deux villes ont un aéroport du fichier à moins de 100 km, et ce ne sont pas les mêmes | **l'existence d'un vol**. Le Travel Impact Model n'est pas consulté pour décider, seulement pour la valeur indicative |
| Train | Transitous renvoie au moins un itinéraire qui contient une étape en train (`HIGHSPEED_RAIL`, `LONG_DISTANCE`, `NIGHT_RAIL`, `REGIONAL_RAIL`, `REGIONAL_FAST_RAIL`), parmi les départs entre 5 h et 17 h UTC du jour demandé | qu'il ne s'agit pas d'un trajet surtout fait en bus avec un bout de train ; les départs du soir |
| Car | idem avec une étape `COACH` | idem |
| Voiture | OpenRouteService renvoie un itinéraire (les codes 2004, 2009, 2010 signifient « pas de route ») | que la route ne passe pas par un bateau |

Si Transitous ou OpenRouteService est **en panne** (et rien en cache), le barème propose quand même l'option, avec la remarque « Précision dégradée ». Le fichier des tarifs SNCF ne sert jamais à décider qu'un train existe : seulement à donner son prix.

### B.2 Avion : aéroports

- **Règle** (`backend/adaptateurs/aeroports.py`) : rayon de 100 km autour du point de la ville ; on garde les **grands** aéroports s'il y en a au moins un, sinon les moyens ; au plus 2, les plus proches. Puis `comparateur._option_avion` prend la paire (départ, arrivée) de codes différents dont la somme des éloignements est la plus petite.
- **Colonnes conservées** d'OurAirports : `iata_code`, `name`, `municipality`, `iso_country`, `type`, `latitude_deg`, `longitude_deg`. La colonne `scheduled_service` sert de filtre à la préparation (`yes`) mais n'est pas gardée.
- **3 245 aéroports** : 1 151 `large_airport`, 2 094 `medium_airport` ; 233 pays ; 46 en France. Aucun `small_airport`.

Défauts constatés aujourd'hui :

| Ville | Aéroports retenus | Problème |
|---|---|---|
| Ajaccio | Figari (grand, 56 km), Bastia (grand, 93 km) | l'aéroport d'Ajaccio (AJA, à 5 km) est classé « moyen », donc écarté |
| Dunkerque | Ostende (grand, 39 km), Lille (73 km) | Ostende est classé « grand » par OurAirports ; desserte réelle non vérifiée |
| Calais | Ostende (75 km), Lille (97 km) | idem |
| La Rochelle | La Rochelle (moyen, 4 km) | correct, mais l'aéroport n'a que peu de lignes (non vérifié) |
| Gap, Nevers | aucun | correct : pas d'option avion |

Le classement « grand / moyen » d'OurAirports ne dit donc pas ce qu'on croit, et `scheduled_service = yes` ne dit pas vers où l'on peut voler.

### B.3 Transitous

- **Adresse** : `GET https://api.transitous.org/api/v6/plan` (API MOTIS, version 6 dans le chemin).
- **Paramètres envoyés, tous** : `fromPlace` et `toPlace` (« latitude,longitude »), `time` = `<date>T05:00:00Z`, `searchWindow` = 43 200 (12 heures), `transitModes` = `RAIL,TRAM,BUS` pour le train, `COACH,BUS,TRAM,SUBWAY,SUBURBAN` pour le car. En-tête `User-Agent` avec le contact. Rien d'autre : pas de nombre de correspondances maximum, pas de `timetableView`, pas de réglage de marche à pied (valeurs par défaut du service).
- **Ce que le code lit** : seulement `itineraries[].duration` et `itineraries[].legs[].mode`. Tout le reste est jeté (gares, horaires, compagnies, tracé).
- **Durée retenue** : la plus courte.
- Curiosité : la demande « train » n'autorise pas le métro (`SUBWAY`), la demande « car » si.

### B.4 Tarifs SNCF

- **Colonnes** : `transporteur ; gare_origine ; gare_origine_code_uic ; gare_destination ; gare_destination_code_uic ; classe ; profil_tarifaire ; prix_minimum ; prix_maximum`.
- **36 349 lignes** : TGV INOUI 35 544, OUIGO 629, OUIGO Train Classique 176 ; 2de classe 18 577, 1re 17 772 ; 4 profils tarifaires.
- **Retenu** : 2de classe, « Tarif Normal » → 5 248 lignes, 245 gares, 4 884 couples orientés, **4 506 liaisons** (sans tenir compte du sens). Aucune gare étrangère repérée (recherche par mots-clés, non exhaustive).
- **Rattachement ville → gares** : par le **nom seulement**. Le nom est simplifié (sans accents, majuscules, SAINT → ST) ; une gare correspond si son nom est celui de la ville, ou commence par lui suivi d'un espace (« LYON PART DIEU » pour Lyon). Les codes UIC et les positions ne servent pas. Conséquences : une gare dont le nom ne commence pas par la ville est manquée (« MARNE LA VALLEE CHESSY » pour Chessy, « AEROPORT CDG 2 TGV » pour Roissy — exemples non vérifiés un à un), et le fichier n'a **aucune coordonnée** : on ne peut pas placer ces gares sur une carte sans une autre source.

### B.5 Recherches réelles (16 décembre 2026, cache vide)

Pour chaque recherche, `diagnostic/Bn_…__appelN_<service>.json` contient chaque réponse brute et `…__site.json` ce que le site renvoie.

| Trajet | Aéroports | Avion | Train | Car | Voiture |
|---|---|---|---|---|---|
| **B1** La Rochelle–Dunkerque, **1er janvier 2027** | LRH – OST | 633 km, 5 h 23, 38–190 €, 141,9 kg (E) ; indicatif 71,8 kg | 7 h 03 (Transitous), 660 km et 26–178 € (barème), 1,5 kg (A) | 12 h 49, 14–58 €, 23,9 kg (B) | 764 km, 7 h 28, 76–214 €, 84,5 kg (C) |
| **B2** Paris–Lyon | ORY – LYS | 392 km, 5 h 07, 24–118 €, 88,0 kg (E) ; indicatif 72,9 kg | 2 h 22, 16–115 € (SNCF), 1,0 kg ; 45 itinéraires reçus | 6 h 19, 9–38 €, 15,6 kg ; 9 itinéraires | 465 km, 4 h 32, 46–130 €, 51,4 kg |
| **B3** Brest–Nice | BES – NCE | 1 042 km, 5 h 51, 42–156 €, 192,1 kg (D) ; indicatif 207,8 kg | 10 h 35, 46–310 € (barème), 2,6 kg | 23 h 58, 41,5 kg | 1 444 km, 13 h 48, 144–404 €, 159,7 kg |
| **B4** Paris–Barcelone | ORY – BCN | 827 km, 5 h 36, 50–248 €, 185,4 kg (E) ; indicatif 90,1 kg | 7 h 29, 36–246 € (barème), 2,1 kg | 14 h 16, 33,0 kg | 1 035 km, 9 h 49, 114,5 kg |
| **B5** Lyon–Turin | LYS – TRN | 208 km, 4 h 54, 12–62 €, 46,6 kg (E) ; indicatif **90,7 kg** | 4 h 29, 0,6 kg | 4 h 47, 9,3 kg | 302 km, 3 h 31, 33,4 kg |
| **B6** Paris–Bangkok | ORY – DMK | 9 441 km, 15 h 24, 283–944 €, 1 676,7 kg (D) ; indicatif 768,4 kg | aucun (0 itinéraire) | aucun | aucune (refus 2004 : plus de 6 000 km) |
| **B7** Paris–Lyon le **8 janvier 2027** (liaison de la grille SNCF, sans réponse de Transitous) | ORY – LYS | comme B2 | **absent** : « Aucun trajet en train trouvé par Transitous ce jour-là. » | **absent** | comme B2 |
| **B8** Paris–Gap (pas d'aéroport à moins de 100 km) | aucun pour Gap | **absent**, Travel Impact Model non appelé | 6 h 13 | 12 h 36 | 703 km, 7 h 28 |

Remarques :

- **B1** : le 1er janvier 2027 est à J+23, donc encore dans l'horizon de Transitous. Le site propose un vol La Rochelle–Ostende, et le Travel Impact Model donne une valeur pour cette paire : **aucun des deux ne prouve qu'un vol existe** (vraisemblablement non ; non vérifié).
- **B5** : la valeur indicative (90,7 kg) est le double de la valeur retenue (46,6 kg) : le Travel Impact Model compte sans doute un trajet avec escale. L'ordre s'inverse par rapport aux autres vols.
- **B6** : Orly–Don Mueang est la paire la plus proche des centres, pas la plus plausible (les vols Paris–Bangkok partent de Roissy vers Suvarnabhumi ; non vérifié).
- **B7** : je n'ai trouvé aucune liaison de la grille SNCF sans train chez Transitous à J+7 (8 essais : Paris–Le Pouliguen, –Les Sables-d'Olonne, –Modane, –Menton, –Hyères, Lille–Hendaye, Lille–Nice, Tourcoing–Marseille : 7 à 33 itinéraires chacun). Le cas existe en revanche pour **toute** liaison dès qu'on dépasse 28 jours.
- Gares retenues : le site n'en retient aucune (il travaille de centre à centre) ; les réponses brutes de Transitous les contiennent.

### B.6 Paris–Lyon en train selon la date

| Date | Écart | Trains trouvés | Cars trouvés |
|---|---|---|---|
| 16 décembre 2026 | J+7 | 45 | 9 |
| 6 janvier 2027 | J+28 | 37 | 5 |
| 7 janvier 2027 | **J+29** | **0** | **0** |
| 8 janvier 2027 | J+30 | 0 | 0 |
| J+45, J+60, J+90, J+180 | | 0 | 0 |

Transitous répond « 200, liste vide » : pour le code, c'est « ce mode ne dessert pas le trajet ». Le site affiche donc seulement l'avion et la voiture, avec un message faux. La page Méthode le mentionne en une ligne (« une date lointaine… »), mais rien sur la page de résultats. La limite exacte peut varier selon les réseaux (non vérifié ailleurs que sur Paris–Lyon). Fichiers : `B_horizon_paris_lyon_*.json`.

### B.7 Travel Impact Model : paire sans vol

Le service répond toujours HTTP 200. Sans estimation, l'élément porte une erreur et pas d'émissions :

```json
{"market": {"origin": "AUR", "destination": "UIP"},
 "errors": [{"code": 5, "message": "No emission estimates were found for the requested market."}]}
```

| Paire | Réponse |
|---|---|
| AUR–UIP (Aurillac–Quimper) | aucune estimation (code 5) |
| XXX–YYY (codes inventés) | aucune estimation (code 5) |
| CDG–CDG | aucune estimation (code 5) |
| LRH–AUR (La Rochelle–Aurillac) | **131,6 kg** |
| GNB–EGC (Grenoble–Bergerac) | **74,3 kg** |
| LRH–OST (La Rochelle–Ostende) | **71,8 kg** |

Les trois dernières n'ont vraisemblablement pas de vol direct (non vérifié) : le modèle couvre les trajets avec escale et les aéroports voisins. **Une réponse ne peut pas servir de preuve d'existence d'un vol ; une absence de réponse est un indice un peu plus sûr.**

---

## C. Carte interactive (chantier 2)

### C.1 Données géographiques déjà possédées

- Position de chaque ville (`lon`, `lat`) dans la réponse de `/comparer` (`etapes`, et `depart`/`arrivee` de chaque segment).
- Position des 3 245 aéroports (`aeroports.csv`), mais **non transmise** au navigateur.
- Rien pour les gares (le fichier SNCF n'a pas de coordonnées).
- Aucun tracé, aucun fond de carte.

### C.2 Les sources renvoient-elles le tracé ?

**OpenRouteService : oui, et le code le jette.** La réponse par défaut (celle que le code reçoit déjà) contient `routes[0].geometry`, une polyligne encodée. Le code ne lit que `summary.distance` et `summary.duration`.

```json
{"bbox": [2.3, 45.7, 4.9, 48.9],
 "routes": [{"summary": {"distance": 465044.9, "duration": 16290.6},
             "segments": [{"steps": [{"distance": 0, "duration": 0, "type": 11, "instruction": "…", "name": "…", "way_points": [0, 1]}]}],
             "bbox": ["…"],
             "geometry": "cteiHyphMb@gCv@iEt@oEVqAVyA`@_CHg@Ha@h@wCHe@f@oC…",
             "way_points": [0, 3161]}],
 "metadata": {"attribution": "openrouteservice.org | OpenStreetMap contributors", "engine": {"version": "10.2.0"}}}
```

Paris–Lyon : polyligne de 12 103 caractères (réponse de 15 Ko). En ajoutant `/geojson` à l'adresse, on reçoit les 3 162 points en clair (75 Ko). Fichiers : `C_ors_itineraire_voiture_paris_lyon_reponse_par_defaut.json` et `…_geojson.json`. (Les valeurs de `bbox` ci-dessus sont arrondies pour l'exemple.)

**Transitous : oui aussi, et le code le jette.** Chaque étape (`legs[]`) d'un itinéraire contient :

- `from` et `to` : `name` (« Gare de Lyon »), `lat`, `lon`, `stopId` ;
- `legGeometry` : `{"points": "<polyligne>", "precision": 6, "length": N}` — **précision 6**, alors que celle d'OpenRouteService est la précision 5 habituelle (non vérifié dans leur documentation, déduit de la longueur des données) ;
- `mode`, `startTime`, `endTime`, `agencyName`, `routeShortName`, `intermediateStops`, et pour la marche `distance`.

Fichier : `C_transitous_itineraire_train_paris_lyon_le_plus_rapide.json`. Les étapes en transport n'ont pas de champ `distance` : la distance du train pourrait se calculer à partir du tracé, ce qui remplacerait l'estimation par barème (à étudier ; non vérifié que le tracé suit bien la voie et pas une ligne droite entre gares).

Pour l'avion : aucun tracé, mais les deux aéroports ont une position ; un arc entre eux se calcule.

### C.3 Build, bibliothèques, CSP, poids

- **Aucun build**, aucune bibliothèque externe, aucun appel à un autre site depuis le navigateur.
- **CSP** : `default-src 'self'` sur toutes les réponses. Elle interdit tout script, style, image ou appel réseau venant d'un autre domaine, et tout script ou style écrit dans la page. Un test (`test_serveur.py`) vérifie qu'aucune page ne contient de script ni de style en ligne.
- **Poids de la page de recherche** (non compressé ; le serveur de la bibliothèque standard ne compresse pas) : `index.html` 8 479 + `style.css` 15 169 + `app.js` 39 241 + police 164 700 = **227 589 octets**, en 4 fichiers. Une réponse de `/comparer` pour un segment : 7 280 octets.

### C.4 Comment l'interface gère les étapes

Tout est dans `frontend/app.js` :

| Fonction ou élément | Rôle |
|---|---|
| `ETAPES_MAX = 5` (ligne 34) | plafond |
| `nomsDesEtapes()`, `nomsDesVilles()` (104, 109) | noms des champs dans l'ordre du voyage |
| `lireEtapes()` (285) | lit les champs : `[{nom, point}]` |
| `construireChampEtape(numero, etape)` (290) | fabrique un champ « Étape n » avec son bouton « Retirer » |
| `dessinerEtapes(etapes)` (335) | efface et redessine tous les champs : c'est ce qui renumérote |
| bouton `#ajouter-etape` (352) | ajoute une étape **à la fin** (juste avant l'arrivée) |
| chargement de la page (854) | relit `etape1`…`etape5` dans l'adresse |

- **Ajouter** : toujours en dernière position. **Retirer** : n'importe laquelle. **Réordonner : impossible** (ni glisser-déposer, ni boutons monter/descendre) ; il faut retirer et retaper.
- Les étapes ne sont gardées nulle part ailleurs que dans les champs et dans l'adresse de la page (pas de `localStorage`). Chaque recherche recharge la page.
- Bonne nouvelle pour une carte : `dessinerEtapes` accepte déjà une liste ordonnée `[{nom, point}]`. Réordonner ou ajouter depuis une carte reviendrait à lui donner une nouvelle liste.

### C.5 Engagements à respecter

Source : `ETAT_DES_LIEUX.md` (partie vie privée et accessibilité) et `README.md`. **Le PDF du portfolio n'a pas pu être relu pour ce document** (pas d'outil de lecture de PDF sur ce poste) : la formulation exacte des engagements est à revérifier par l'équipe.

| Engagement | Aujourd'hui | Avec un fond de carte chargé par le navigateur |
|---|---|---|
| Appels aux API depuis le backend | Tenu | Les tuiles seraient demandées directement au fournisseur : **rompu**, sauf si le backend sert lui-même les tuiles |
| Aucune donnée transmise à des tiers par le navigateur | Tenu (aucune requête externe, police hébergée) | Le fournisseur de tuiles reçoit l'adresse IP du visiteur, son navigateur, et **les zones regardées** (donc à peu près son trajet) : **rompu** |
| Pas de compte, pas de donnée personnelle | Tenu | Inchangé côté site, mais voir la ligne précédente |
| WCAG 2.2 AA | Audit automatique sans erreur, lecteur d'écran non testé | Une carte est difficile à rendre accessible : il faut que **tout ce qu'elle permet reste faisable sans elle** (liste d'étapes au clavier), des cibles de 24 px, un équivalent textuel du tracé, pas d'information portée par la seule couleur des lignes |
| CSP `default-src 'self'` | En place | À assouplir (`img-src` pour les tuiles, peut-être `connect-src`), ou à garder telle quelle en passant par le backend |
| Aucune dépendance, pas de build | Tenu | Une bibliothèque de carte (Leaflet, MapLibre) est une dépendance du front, à héberger sur le site ; sinon, carte dessinée en SVG sans bibliothèque |

Trois pistes compatibles avec les engagements (non testées) : (a) carte schématique en SVG, sans fond de carte, à partir des positions et des tracés déjà reçus ; (b) fond simplifié embarqué (contours des pays en GeoJSON) ; (c) tuiles relayées par le backend avec cache — à vérifier dans les conditions d'usage du fournisseur, et le quota serait à notre charge.

### C.6 Services OpenRouteService disponibles avec notre clé

Sondés le 9 décembre sur `api.heigit.org` (fichiers `C_ors_service_*.json`) :

| Service | Chemin | Résultat | Quota par jour | Utilisé ? |
|---|---|---|---|---|
| Itinéraires (9 profils) | `/openrouteservice/v2/directions/<profil>` | 200 | 2 000 (partagé) | oui, `driving-car` seulement |
| Géocodage : recherche, autocomplétion | `/pelias/v1/search`, `/autocomplete` | 200 | 3 000 (partagé) | oui |
| Géocodage inverse (point → nom) | `/pelias/v1/reverse` | 200 | même quota | non |
| Géocodage structuré | `/pelias/v1/search/structured` | 200 | même quota | non |
| Isochrones (zone atteignable en N minutes) | `/openrouteservice/v2/isochrones/<profil>` | 200 | 500 | non |
| Matrice de distances et durées | `/openrouteservice/v2/matrix/<profil>` | 200 | 500 | non |
| Rattachement à la route | `/openrouteservice/v2/snap/<profil>` | 200 | 2 000 | non |
| Points d'intérêt, altitude, optimisation de tournée | chemins essayés : `/pois`, `/openpoiservice/pois`, `/elevation/point`, `/openelevationservice/elevation/point`, `/optimization`, `/vroom/optimization` | **404** | — | non |

Pour les trois derniers : je n'ai pas trouvé leur adresse sur le nouveau domaine ; cela ne prouve pas qu'ils n'existent pas (**non vérifié** dans la documentation). Le géocodage inverse est ce qu'il faudrait pour « cliquer sur la carte pour ajouter une étape » ; la matrice permettrait de calculer plusieurs segments en un appel. Aucun service de tuiles n'a été sondé.

---

## D. Nouveaux modes (chantier 3)

### D.1 Où les quatre modes sont écrits en dur

| Fichier et ligne | Ce qui est en dur | À faire pour un nouveau mode |
|---|---|---|
| `backend/comparateur.py:149-165` | dictionnaire `recherches` : une fonction et un message « sans option » par mode | ajouter une entrée et sa fonction de recherche |
| `backend/comparateur.py:27` | avertissement « La date ne sert qu'à la durée en train et en bus… » | réécrire |
| `backend/reperes.py:26` | `NOMS` : le mode avec son article (« le car ») | ajouter, sinon `KeyError` dans la phrase de comparaison |
| `backend/adaptateurs/transitous.py:30-40` | `MODES` (modes demandés et modes « principaux ») et `NOMS` | ajouter `ferry` ici si on passe par Transitous |
| `backend/adaptateurs/ors.py:28` | l'adresse contient le profil `driving-car` ; clés de cache et appels à `construire_option("voiture", …)` (192-215) | rendre le profil paramétrable pour la marche et le vélo |
| `backend/adaptateurs/tim.py:98-125`, `sncf.py:94` | `"avion"`, `"train"` | rien |
| `backend/adaptateurs/commun.py:229` | barème de l'avion | rien |
| `backend/donnees/facteurs_emission.json` | une entrée par mode (facteur, fourchette, source, statut) | **obligatoire** : sans elle, `calculer_co2` lève « Mode inconnu » |
| `backend/donnees/bareme_prix.json` | une entrée par mode | **obligatoire** : sans elle, `estimer_prix` lève `KeyError` |
| `backend/donnees/bareme.json` | détour et vitesse par mode | obligatoire si le mode a un repli par barème |
| `backend/donnees/trajets_reference.json` | modes attendus pour douze trajets (110 mentions) | à relever de nouveau (`relever_trajets_reference.py`) |
| `scripts/relever_trajets_reference.py:38, 59, 94` | `VALEUR_RELEVEE` et la liste des quatre modes | ajouter |
| `scripts/actualiser_facteurs.py:56, 107-117` | avion à part, puis `("train", "bus", "voiture")` | ajouter (l'identifiant Impact CO2 vient du fichier JSON) |
| `frontend/app.js:15-20` | `MODES` : nom, article, note de chaque mode ; **l'ordre des cartes vient de l'ordre de la réponse** | ajouter |
| `frontend/app.js:23-28` | `PICTOS` : un dessin SVG par mode | dessiner un pictogramme |
| `frontend/methode.js:5, 114, 147` | `NOMS_MODES`, listes `["train","bus","voiture","avion"]` et `["voiture","train","bus"]` | ajouter |
| `frontend/methode.html` | textes (« jusqu'à quatre modes : train, car, voiture et avion », limites) | réécrire à la main |
| `backend/tests/*` | environ 145 mentions, dont des listes exactes de modes attendus (`test_comparateur`, `test_trajets_reference`) | mettre à jour |
| `backend/modeles.py:26`, `moteur_co2.py:108` | commentaires | mettre à jour |

Aucune liste centrale des modes n'existe : c'est le premier travail du chantier (par exemple un fichier `modes.json` lu par le backend et envoyé au front ; proposition, non décidée).

### D.2 OpenRouteService : marche, vélo, ferry

**Profils acceptés par notre clé** (Paris → Versailles, fichiers `D_ors_*`) :

| Profil | Distance | Durée |
|---|---|---|
| `driving-car` | 19,3 km | 45 min |
| `driving-hgv` (poids lourd) | 42,1 km | 49 min |
| `cycling-regular` | 18,2 km | 1 h 02 |
| `cycling-road` | 18,0 km | 48 min |
| `cycling-mountain` | 17,8 km | 1 h 00 |
| `cycling-electric` | 18,2 km | 50 min |
| `foot-walking` | 17,5 km | 3 h 30 |
| `foot-hiking` | 18,3 km | 3 h 39 |
| `wheelchair` | 18,2 km | 3 h 38 |

Même format de réponse que la voiture (voir `D_ors_foot-walking_paris_versailles.json` et `D_ors_cycling-regular_paris_versailles.json`), même quota de 2 000 par jour. Sur longue distance, le service répond aussi : Paris–Lyon à pied 493 km en 98 h 36, à vélo 553 km en 32 h 28 (durées sans pause ni nuit). Distance maximale de ces profils : non vérifiée.

**La voiture et le ferry** (avec `extra_info: ["waytype", "waycategory"]`, que le code n'envoie pas) :

| Trajet | Réponse | Part en bateau |
|---|---|---|
| Calais → Douvres | 49,6 km, 2 h 27 | 42,0 km (84,7 %) de type de voie 9 ; une seule étape de 41 km et 124 min, instruction « Tournez à gauche », sans nom |
| Marseille → Ajaccio | 745,3 km, 13 h 50 | 204,3 km (27,4 %) de type 9 ; étape « Tournez à gauche sur Genova - Bastia », 204 km, 6 h 49 |

- **La réponse par défaut ne signale pas la traversée** : pas d'avertissement, pas le mot « ferry » dans les instructions. On ne peut la deviner qu'au nom d'une étape (« Genova - Bastia ») ou à sa lenteur.
- **Avec `extra_info`, elle la signale** : `extras.waytype.summary` donne la distance par type de voie. Le type 9 correspond au ferry, et la catégorie 8 aussi (signification tirée de la documentation d'OpenRouteService de mémoire : **non vérifié** ; elle colle avec les deux exemples).
- Marseille–Ajaccio passe par **Gênes puis Bastia** : 541 km de route et 204 km de bateau. Le site compte aujourd'hui 745 km de voiture (82,4 kg) ; le bateau n'a ni facteur d'émission ni prix.
- Calais–Douvres : la traversée peut être le ferry ou la navette du tunnel (non vérifié).
- Pour Douvres, le géocodage ne connaît ni « Douvres » ni « Dover » en Angleterre dans ses dix premiers résultats (que des villes des États-Unis) ; j'ai utilisé des coordonnées saisies à la main.

### D.3 Transitous et le ferry

| Demande (16 décembre) | Calais → Douvres | Marseille → Ajaccio |
|---|---|---|
| `transitModes=FERRY`, 12 h puis 48 h | 0 itinéraire | 0 itinéraire |
| `transitModes=TRANSIT` (tout), 12 h puis 48 h | 19 puis 50 itinéraires, **aucun en bateau** : le plus rapide (4 h 35) passe par Lille, l'Eurostar et Londres | 0 itinéraire |
| modes du train | 14 itinéraires (même trajet par Londres) | 0 |
| modes du car | 5 itinéraires (14 h 39, FlixBus par le tunnel jusqu'à Londres) | 0 |

- Le mode `FERRY` existe et est accepté par le service, mais **aucune traversée n'est ressortie sur ces deux liaisons** : soit les horaires des compagnies n'y sont pas, soit ils ne couvrent pas ce jour (non vérifié sur d'autres liaisons ni d'autres dates).
- **L'adaptateur filtre les modes deux fois** : à la demande (`transitModes`) et au tri (modes « principaux »). Le ferry n'est dans aucune des deux listes : même si Transitous en avait, le site ne le verrait pas.
- Effet de bord visible ici : Calais–Douvres « en train » en 4 h 35 par Londres est un itinéraire que le site afficherait tel quel.

### D.4 Impact CO2 : tous les modes

`GET /api/v1/transport?km=100&displayAll=1&includeConstruction=0&ignoreRadiativeForcing=0` → 136 entrées : 31 modes de base et 105 variantes de voiture (taille, carburant, covoiturage ; identifiants à partir de 100). Sans `displayAll`, l'API n'en renvoie que 123 : elle cache les modes qu'elle juge inadaptés à la distance. Fichiers : `D_impact_co2_transport_*.json`.

Modes de base, en g CO₂e par passager·km, **avec nos options** (sans construction, traînées comptées) :

| Id | Mode | Facteur | Id | Mode | Facteur |
|---|---|---|---|---|---|
| 1 | Avion (nom selon la distance) | 224,2 (court) | 15 | TER | 22,9 |
| 2 | TGV | 2,3 | 16 | Bus électrique | 9,5 |
| 3 | Intercités | 5,8 | 17 | Trottinette à assistance électrique | 2,0 |
| 4 | Voiture thermique | 110,56 | 22–25 | Covoiturage thermique (2 à 5 personnes) | 55,28 à 22,11 |
| 5 | Voiture électrique | 12,09 | 26–29 | Covoiturage électrique (2 à 5 personnes) | 6,04 à 2,42 |
| 6 | Autocar thermique | 33,14 | **30** | **Marche** | **0** |
| **7** | **Vélo mécanique** | **0** | 31 | Camping-car | 377,19 |
| **8** | **Vélo à assistance électrique** | **2,23** | 32 | Moto thermique (≤ 250 cm³) | 53,0 |
| 9 | Bus thermique | 113,5 | 33 | Scooter électrique | 20,7 |
| 10 | Tramway | 3,8 | 34 | Vélo cargo triporteur | 3,0 |
| 11 | Métro | 4,2 | 35 | Van | 237,15 |
| 12 | Scooter thermique | 60,4 | | | |
| 13 | Moto thermique (> 250 cm³) | 140,0 | | | |
| 14 | RER ou Transilien | 6,6 | | | |

- **Marche : oui (30), 0. Vélo : oui (7), 0. Vélo électrique : oui (8), 2,23.**
- **Ferry, bateau : non.** Aucune entrée. Il faudra une autre source (Base Empreinte ADEME directement ; valeur à ne pas inventer).
- Avec la construction comptée, le vélo passe à 0,17 et le vélo électrique à 10,95 : avec notre réglage « sans construction », la marche et le vélo valent exactement zéro.

### D.5 Que se passe-t-il avec une émission nulle ou un prix nul ?

Essais réels sur les fonctions du backend, sans toucher au code (facteur 0 passé en paramètre).

| Élément | Comportement |
|---|---|
| `calculer_co2` avec un facteur 0 | fonctionne : 0 kg, intensité 0, **niveau A**, fourchette (0 ; 0) |
| `calculer_co2("marche", …)` avec les fichiers actuels | `ValueError` « Mode inconnu » |
| `estimer_prix`, `estimer_distance_km`, `estimer_duree_min` pour un mode absent des barèmes | `KeyError` |
| Échelle A–E | 0 donne A. La marche et le TGV auront la même lettre |
| Classement | fonctionne ; deux options à 0 sont toutes deux « 1re » |
| Phrase de comparaison, option à 0 kg | aucune phrase pour elle (voulu : on ne divise pas par zéro) |
| Phrase de comparaison, **une option à 0 et au moins deux autres** | **`ZeroDivisionError`** (`reperes.py:84`) : la plus émettrice est comparée à la moins émettrice, qui vaut 0. Toute la recherche échouerait |
| Phrase de comparaison, une option à 0 et une seule autre | pas de plantage, mais aucune phrase pour aucune des deux |
| `NOMS[mode]` pour un mode inconnu | `KeyError` dès qu'une phrase le cite |
| `voyage.totaliser`, CO₂ total nul | fonctionne : niveau A |
| `voyage.totaliser`, **distance totale nulle** | `ZeroDivisionError` (`voyage.py`, intensité moyenne) ; cas possible si départ = arrivée |
| Raccourci « le moins cher » avec un prix 0–0 | fonctionne : la marche gagnerait toujours ce raccourci, et « le moins émetteur » aussi |
| Part du budget | 0,0 % ; le front écrit « Moins de 0,1 % » en dessous de 0,1 |
| Affichage du prix « 0 à 0 € », de « 0 kg », de la fourchette « 0 kg à 0 kg » | **non vérifié** dans le navigateur (le front n'a pas été essayé avec ces valeurs) |

À prévoir aussi (constats, pas des essais) : `Option` dit « une valeur à None signifie pas encore connue, jamais zéro » — un prix gratuit devra donc valoir 0 et s'afficher « gratuit », pas « 0 à 0 € » ; la marche sur 493 km sera proposée si rien ne limite la distance ; le tri par prix et les raccourcis seront dominés par les modes gratuits.

---

## E. Interface (chantier 4)

### E.1 Fichiers, composants, HTML ou JavaScript

Fichiers : `index.html`, `app.js`, `methode.html`, `methode.js`, `style.css`, `polices/Manrope-Variable.ttf`. Aucune image : logo et pictogrammes sont des SVG écrits dans le HTML ou dans `app.js`.

| Composant | Écrit dans le HTML | Fabriqué par JavaScript |
|---|---|---|
| En-tête, navigation, lien d'évitement, pied de page | oui | — |
| Présentation de l'accueil (`#presentation`, `#reperes`) | oui | masquée quand des résultats s'affichent |
| Formulaire : départ, arrivée, date, bouton « Ajouter une étape », « Comparer » | oui | — |
| Champs d'étape (avec « Retirer ») | — | `construireChampEtape`, `dessinerEtapes` |
| Menu de villes (`<datalist>`) | conteneurs pour départ et arrivée | options : `chargerPropositions` |
| Question entre homonymes (`#choix-lieux`, boutons radio) | conteneur | `afficherChoix` |
| Messages : `#etat` (annonces), `#erreur`, erreurs de champ, `#menu-indisponible` | conteneurs | textes |
| Titre des résultats (`h1#titre-resultats`), résumé, tri (`<select id="tri">`) | oui | textes ; `trierOptions` |
| Bloc voyage : raccourcis, totaux, modes choisis (`#voyage`) | conteneurs | `afficherVoyage`, `afficherTotal`, `appliquerModes` |
| Segment (titre `h2`, cartes, « sans option ») | — | `construireSegment` |
| **Carte d'option** (pictogramme, badges, prix, durée, CO₂, lettre, échelle A–E, phrase, classement, fourchette, distance, sources dépliables, bouton radio de choix) | — | `construireOption` (100 lignes), avec `construirePicto`, `construireLettre`, `construireValeur`, `construireEchelle`, `construireBudget`, `calculerBadges` |
| Légende « Lire le niveau CO₂ » | conteneur | `afficherEchelle` |
| « À savoir sur ces chiffres » | conteneur | liste des avertissements |
| Page Méthode : texte | oui (289 lignes) | — |
| Page Méthode : tableaux (facteurs, niveaux, barèmes, trajets de contrôle, dates) | conteneurs | `methode.js` depuis `/reference` |

À savoir : les totaux d'un voyage sont calculés **deux fois**, dans `voyage.py` (raccourcis) et dans `app.js` (`totaliser`, quand l'utilisateur change un mode). Les badges « Le moins émetteur », « Le plus rapide » d'un segment sont calculés dans `app.js` (`calculerBadges`).

### E.2 Variables CSS, couleurs, polices, contenu de DA/

Variables de `style.css` (`:root`, lignes 16 à 41) :

| Variable | Valeur | Usage |
|---|---|---|
| `--foret` / `--foret-survol` | `#244B3E` / `#193B30` | titres, bouton principal |
| `--lime` | `#C9ED89` | bouton « Ajouter une étape » |
| `--creme` | `#F6F7F2` | fond de page |
| `--blanc` | `#FFFFFF` | cartes |
| `--gris-chaud` | `#626C66` | textes secondaires |
| `--vert-pale` | `#EAF5E5` | badges |
| `--texte` | `#263E35` | texte courant |
| `--filet` | `#DFE5DD` | séparateurs |
| `--bord-champ` | `#717A73` | contour des champs |
| `--pastille` | `#F0F3EF` | fond des pictogrammes |
| `--focus` | `#466C51` | contour de focus |
| `--erreur` / `--erreur-fond` | `#B33842` / `#FBECEE` | erreurs |
| `--encre-co2` | `#10261D` | lettre sur les pastilles de niveau |
| `--niveau-a` … `--niveau-e` | `#279B6A`, `#8FB747`, `#E3C536`, `#F18B32`, `#D96A78` | niveaux A à E |
| `--rayon-carte`, `--rayon-champ`, `--ombre` | 16 px, 12 px, `0 4px 20px #244B3E0A` | formes |

Police : **Manrope** (fichier variable, licence OFL, hébergée), puis polices du système en secours. Une seule rupture de mise en page : `@media (min-width: 44rem)` (704 px).

`DA/` contient trois PDF : « Accueil mobile », « Résultats mobile », « Identité et design system ». **Leur contenu n'a pas été relu pour ce document** (pas d'outil de lecture de PDF) ; l'écart entre la DA et le site actuel est donc non vérifié. Les maquettes sont au format mobile seulement, d'après leurs noms : pas de maquette pour grand écran.

### E.3 Où sont les textes

Ils sont **répartis en quatre endroits**, sans fichier de textes commun :

- `index.html` et `methode.html` : titres, aides, textes fixes ;
- `app.js` : noms et notes des modes (`MODES`), noms des raccourcis, messages d'erreur du formulaire, annonces, libellés des valeurs ;
- backend : phrases de comparaison et de classement (`reperes.py`), remarques et pannes (`commun.py`, `ors.py`, `transitous.py`, `tim.py`), messages « sans option » et avertissements (`comparateur.py`), erreurs (`serveur.py`) ;
- fichiers JSON : libellés des niveaux, libellés des facteurs, hypothèses des barèmes.

Une refonte ou une traduction devra donc toucher le backend. Détail visible sur la capture des résultats : l'avertissement du backend dit « en train et en bus », alors que l'interface dit partout « Car ».

### E.4 Captures d'écran

Prises le 9 décembre dans Edge piloté par programme, page entière, dans `diagnostic/captures/` :

| État | 320 px | 768 px | 1 280 px |
|---|---|---|---|
| Accueil | `accueil_320px.png` (1 559 px de haut) | `accueil_768px.png` (982) | `accueil_1280px.png` (961) |
| Résultats (Paris → Lyon) | `resultats_320px.png` (6 284) | `resultats_768px.png` (3 390) | `resultats_1280px.png` (2 723) |
| Plusieurs segments (Paris → Barcelone → Madrid) | `plusieurs_segments_320px.png` (11 323) | `plusieurs_segments_768px.png` (6 428) | `plusieurs_segments_1280px.png` (4 735) |
| Erreur (ville introuvable) | `erreur_320px.png` | `erreur_768px.png` | `erreur_1280px.png` |
| Page Méthode | `methode_320px.png` (24 209) | `methode_768px.png` (13 149) | `methode_1280px.png` (12 987) |

Vérifié : aucun défilement horizontal dans les 15 cas (largeur du contenu = largeur de l'écran). J'ai ouvert deux captures (accueil à 320 px, résultats à 1 280 px) ; les treize autres n'ont pas été regardées une à une.

Ce que ces captures montrent, utile pour la refonte :

- **les pages sont très longues sur téléphone** : 6 300 px pour quatre options, 11 300 px pour deux segments (environ 14 écrans), 24 000 px pour la page Méthode ;
- à 1 280 px, les quatre cartes sont côte à côte mais de hauteurs inégales (la carte avion porte un encadré et une ligne de plus) : les prix, durées et CO₂ ne sont pas alignés d'une carte à l'autre, ce qui gêne la comparaison ;
- le formulaire reste en haut et les résultats commencent bas dans la page ;
- le nom du site est toujours « [NOM] ».

Ces captures viennent du cache local : la valeur indicative de l'avion y est encore 62 kg (voir A.3).

### E.5 Dernier audit d'accessibilité

- **Outil** : axe-core 4.14.1, lancé le 9 décembre 2026 (étape 14) sur sept états (accueil, formulaire en erreur, question entre homonymes, ville introuvable, résultats d'un trajet, résultats d'un voyage, page Méthode). axe n'est pas dans le dépôt.
- **Résultat** : **0 erreur** sur les sept états, 43 à 49 règles passées selon l'état. axe ne donne pas de score.
- **Score Lighthouse : aucun**, Lighthouse n'a jamais été lancé (non vérifié).
- **Erreurs restantes** : aucune connue de l'outil. Limites connues : menu de villes en `<datalist>` (restitution inégale par les lecteurs d'écran), boutons lime peu détachés du fond (1,3:1).
- Parcours complet au clavier fait le même jour ; contrastes mesurés (le plus faible : 4,54:1).
- **Non vérifié** : lecteur d'écran (NVDA, VoiceOver, TalkBack), autres navigateurs qu'Edge, vrai téléphone, agrandissement du texte, essais avec des personnes concernées. **L'audit n'a pas été refait aujourd'hui** : le code du front n'a pas changé depuis.

---

## F. Synthèse

### F.1 Les dix points les plus fragiles, du plus gênant au moins gênant pour un utilisateur

1. **Train et car absents au-delà de 28 jours**, avec un message qui dit le contraire de la réalité. C'est le cas d'usage central (préparer un long voyage à l'avance).
2. **Un vol est proposé sans savoir s'il existe**, entre des aéroports parfois mal choisis (Ajaccio → Figari, Dunkerque → Ostende, Paris → Orly/Don Mueang). Durée et prix sont alors ceux d'un vol direct imaginaire.
3. **Tous les prix sont des barèmes au kilomètre « à valider »** (sauf le train sur 4 506 liaisons françaises), calés sur un seul trajet ou sur rien. Le prix d'un vol ne dépend presque pas de la distance.
4. **Un mode peut manquer selon le point exact de la ville** (Madrid : 3 km d'écart, plus aucun train). L'utilisateur ne peut pas le deviner.
5. **Le facteur du TGV français est appliqué à tous les trains du monde**, et la distance du train est un barème : le train ressort toujours au niveau A.
6. **La voiture prend le bateau sans le dire** (Marseille–Ajaccio : 204 km de mer comptés comme de la route).
7. **Aucun facteur, seuil ni barème n'est validé par l'équipe**, et la question des traînées (45 % du CO₂ de l'avion) n'est pas tranchée : tous les chiffres affichés sont provisoires.
8. **Pages très longues sur téléphone**, et comparaison difficile côte à côte (cartes non alignées).
9. **Rien ne protège les quotas** (2 000 itinéraires et 3 000 géocodages par jour pour tous les visiteurs) : une fois épuisés, le site passe en barème pour tout le monde. S'y ajoute le cache en un seul fichier, qui grossit sans fin.
10. **Aucun test du JavaScript et aucun contrôle régulier des sources réelles** : le changement de Transitous et celui du Travel Impact Model n'ont été vus que parce que ce diagnostic a été fait.

Hors classement, car invisible pour l'utilisateur aujourd'hui : le site n'est pas en ligne, et les étapes 14 et 15 ne sont pas commitées.

### F.2 Chantier 1 — Fiabilité des disponibilités

**En place** : règle claire par mode ; messages « sans option » ; remarques sur chaque option ; cache distinct pour les réponses « rien trouvé » ; douze trajets de référence ; toutes les réponses brutes de Transitous contiennent gares, compagnies et horaires (non exploités).

**Ce qui bloque** :

- aucune source ne dit si un vol existe (le Travel Impact Model ne le prouve pas) ;
- l'horizon de 28 jours de Transitous, que le code confond avec « pas de trajet » ;
- le classement « grand / moyen » d'OurAirports, trop grossier ;
- le fichier SNCF n'a pas de coordonnées et ne couvre que TGV INOUI et OUIGO.

**Questions à l'équipe** :

- Au-delà de 28 jours : afficher le train « sous réserve » à partir d'une date proche (même jour de la semaine, dans l'horizon), ou afficher « horaires pas encore publiés » ?
- Pour les vols : accepte-t-on une liste de lignes embarquée (par exemple les routes d'OurAirports ou d'OpenFlights ; ancienneté et licence à vérifier), ou reste-t-on sur « vol direct non vérifié » ?
- Faut-il toujours préférer l'aéroport le plus proche, quel que soit son type ? Élargir le rayon de 100 km pour les longs vols ?
- Une liaison présente dans la grille SNCF suffit-elle à dire « un train existe » quand Transitous ne répond rien ?
- Élargir la fenêtre de recherche (aujourd'hui 5 h–17 h UTC) ?

### F.3 Chantier 2 — Carte interactive

**En place** : positions de toutes les villes dans la réponse ; tracé de la voiture et tracés du train et du car déjà reçus (mais jetés) ; positions des aéroports ; `dessinerEtapes` accepte une liste ordonnée ; géocodage inverse disponible avec notre clé.

**Ce qui bloque** :

- la CSP et les engagements de vie privée interdisent un fond de carte chargé chez un tiers ;
- aucune dépendance ni build : une bibliothèque de carte serait la première ;
- l'accessibilité d'une carte (clavier, lecteur d'écran) ;
- les tracés ne sont ni gardés en cache ni transmis au front (le cache ne garde que distance et durée) ;
- on ne peut pas réordonner les étapes aujourd'hui.

**Questions à l'équipe** :

- La carte sert-elle à **montrer** le voyage, ou aussi à le **construire** (cliquer pour ajouter une étape) ?
- Fond de carte : schéma sans fond, contours embarqués, ou tuiles relayées par le backend ? Accepte-t-on de modifier l'engagement « aucune donnée transmise à des tiers » ?
- Accepte-t-on une bibliothèque hébergée sur le site (Leaflet : environ 150 Ko, non vérifié) ?
- Que dit exactement le portfolio sur les tiers ? (PDF non relu ici.)

### F.4 Chantier 3 — Nouveaux modes (marche, vélo, bateau)

**En place** : OpenRouteService répond à pied et à vélo avec notre clé, au même format que la voiture ; Impact CO2 a la marche (0), le vélo (0) et le vélo électrique (2,23) ; le moteur accepte un facteur nul ; OpenRouteService sait dire quelle part d'un trajet en voiture est en bateau (`extra_info`).

**Ce qui bloque** :

- les quatre modes sont écrits en dur dans une quinzaine d'endroits, sans liste centrale ;
- division par zéro dans la phrase de comparaison dès qu'une option vaut 0 kg ;
- **bateau : ni facteur d'émission (absent d'Impact CO2), ni horaires (Transitous n'a rien rendu sur deux liaisons), ni prix** ;
- rien ne borne la distance : la marche serait proposée pour Paris–Lyon ;
- les modes gratuits et sans émission gagneraient tous les raccourcis.

**Questions à l'équipe** :

- Jusqu'à quelle distance proposer la marche et le vélo ? Quelle vitesse, avec ou sans pauses ?
- Vélo mécanique, électrique, ou les deux ? Compte-t-on la construction pour eux (0 → 0,17 et 2,23 → 10,95) alors qu'on ne la compte pas pour les autres ?
- Le bateau est-il un mode à part (passager à pied), ou seulement une partie d'un trajet en voiture à signaler et à compter autrement ? Quelle source pour son facteur ?
- Comment écrire la phrase de comparaison face à une option à 0 kg (« n'émet rien ») ?
- Un mode à 0 kg et le TGV ont tous deux la lettre A : est-ce voulu ?

### F.5 Chantier 4 — Refonte de l'interface

**En place** : HTML sémantique (h1, h2, h3), audit axe sans erreur, parcours au clavier validé, variables CSS, police hébergée, aucune dépendance, quinze captures de référence pour comparer avant et après.

**Ce qui bloque** :

- `construireOption` fabrique toute la carte en une fonction de 100 lignes, sans test : toute refonte se fait à l'aveugle ;
- textes dispersés entre HTML, JavaScript, backend et JSON ;
- maquettes de la DA au format mobile seulement, et non relues ici ;
- totaux calculés à deux endroits (Python et JavaScript) ;
- le nom du site manque.

**Questions à l'équipe** :

- Que doit-on voir en premier sur téléphone : les quatre options résumées en une ligne chacune, puis le détail à la demande ?
- Sur grand écran : cartes alignées ligne à ligne, ou tableau comparatif ?
- La DA est-elle à suivre à la lettre, ou à faire évoluer (elle ne prévoit ni carte, ni plusieurs segments, ni grand écran — à confirmer en relisant les PDF) ?
- Qui fait les essais avec un lecteur d'écran, et quand ? Sans eux, la conformité AA ne peut pas être déclarée, refonte ou pas.
- Quel est le nom du site ?

---

## Annexe — Contenu de `diagnostic/`

| Préfixe | Fichiers | Contenu |
|---|---|---|
| `A_` | 11 | géocodages, exemples complets de `/comparer` et de `/lieux` |
| `B1_` à `B8_` | 39 | les huit recherches : un fichier par appel, plus `__site.json` |
| `B_` | 16 | horizon de Transitous, exemples du Travel Impact Model, recherche d'une liaison SNCF sans réponse |
| `C_` | 14 | tracés d'OpenRouteService et de Transitous, sondes des autres services |
| `D_` | 23 | profils à pied et à vélo, ferries, Impact CO2 |
| `captures/` | 15 | captures d'écran |

Chaque fichier d'appel contient l'adresse (clé masquée), le corps envoyé, le code HTTP, la durée, les en-têtes de quota et la réponse (listes et longs textes tronqués, avec la mention du nombre d'éléments retirés). `diagnostic/` n'est pas dans `.gitignore` : à l'équipe de décider s'il doit être commité (12 Mo, dont 10 Mo de captures).
