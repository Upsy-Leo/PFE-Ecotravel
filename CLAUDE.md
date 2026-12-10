# Contexte du projet — Comparateur d'itinéraires (PFE ECE, PFE27-P-3523)

Ce fichier donne à Claude Code le contexte du projet. Il est lu automatiquement à chaque session.

Deux fichiers le complètent : `PLAN_SUITE.md` (étapes 8 à 15, une étape à la fois) et `ETAT_DES_LIEUX.md` (photographie du code au 23 novembre 2026, à ne pas modifier : c'est un bilan daté).

## Le projet

Comparateur web qui aide un voyageur à arbitrer entre **prix, durée et empreinte carbone** quand il construit son itinéraire. L'enjeu n'est pas seulement d'afficher des kg de CO₂, mais de les rendre **compréhensibles** (repères de lecture) et **comparables côte à côte**.

- Équipe de cinq étudiants, livraison en **décembre 2026**, budget nul.
- Cible : voyageurs réguliers, longs voyages en plusieurs étapes, conscience écologique déjà présente.
- Pas de compte utilisateur, pas de donnée personnelle, pas de réservation.

## Décisions prises

- **Backend : Python.** Rôle : garder les clés d'API, calculer le CO₂, ramener toutes les sources à un format commun.
- **Front : HTML, CSS, JavaScript sans framework**, responsive, conforme **WCAG 2.2 niveau AA** (la couleur n'est jamais le seul porteur d'information, contrastes 4,5:1, champs étiquetés, navigation clavier).
- **Premier incrément : un seul segment (A → B) et quatre modes** : avion, train, bus, voiture. **Fait.**
- Le **modèle de données est multi-segments** (Voyage → Segments → Options), et l'interface aussi depuis l'étape 12 : jusqu'à 5 étapes entre le départ et l'arrivée, soit 6 segments. `Option` est une classe ; le voyage et ses segments sont les dictionnaires renvoyés par `comparateur.comparer_voyage` (décrits dans `modeles.py`).
- Tri des options par CO₂, durée ou prix : fait (étape 13, dans `app.js` ; le tri par prix compare le milieu des fourchettes).
- **Liste centrale des modes** : `backend/donnees/modes.json` (identifiant, nom, article, ordre d'affichage, actif ou non, précision sur la durée, pictogramme, dessin du trait sur la carte), lue par `backend/modes.py` et envoyée aux pages dans `/comparer` et `/reference` (clé `modes`). Ni le front, ni les scripts, ni la page Méthode n'ont de liste à eux. Un mode actif doit aussi avoir un facteur d'émission, un barème de prix et une fonction de recherche dans `comparateur.py` : sinon le serveur refuse de comparer et dit ce qui manque (chantier 3a, 9 décembre 2026).
- **Valeurs nulles** : un prix de 0 à 0 s'affiche « Gratuit », 0 kg s'affiche « Aucune émission à l'usage », sans fourchette ; le libellé du niveau A devient alors « aucune émission à l'usage » (`libelle_sans_emission` dans `niveaux_co2.json`), y compris pour le total d'un voyage ; la phrase de comparaison d'une option à 0 kg est « N'émet pas de CO₂ à l'usage. » et les autres options se comparent entre elles. C'est le cas de la marche et du vélo. Une valeur entre 0 et 0,05 kg s'écrit « moins de 0,1 kg », jamais « 0 kg ».
- **Marche et vélo : faits (chantier 3b, 9 décembre 2026)**, voir « Marche et vélo » plus bas. Bateau : abandonné. Filtres, pondération des critères : plus tard.
- **Aucune dépendance** : bibliothèque standard de Python uniquement, y compris pour le serveur web (`http.server`). `pytest` sert seulement à lancer les tests.
- **Interface d'après la direction artistique** du dossier `DA/` : une ligne par option depuis le chantier 4 (maquette `DA/maquette_resultats_bureau.png`), police Manrope hébergée sur le site. Le site s'appelle **Ecotravel** (décision du 10 décembre 2026). Le mode `bus` s'affiche « Car ».

## Décisions de l'équipe du 10 décembre 2026 et nettoyage du site (N1)

- **Nom du site : Ecotravel** (titres, logo, pieds de page, fiche imprimable, User-Agent envoyé à Transitous).
- **Traînées de condensation : comptées. Places par voiture : 5, conducteur compris. Budget carbone annuel : non fourni**, le repère reste désactivé et le site n'en parle pas.
- **Toutes les autres valeurs de configuration sont adoptées telles quelles comme conventions du projet.** Dans la suite de ce fichier, « à valider » se lit donc : « convention du projet, adoptée le 10 décembre 2026 ». Adoptée ne veut pas dire vérifiée : **`HYPOTHESES.md`** (document interne, à la racine) liste chaque convention, son fichier, son origine, si elle est sourcée et ce qu'il faudrait pour la sourcer. **Toute nouvelle convention doit y être ajoutée.**
- **Fichiers de configuration** : `statut: "convention du projet"` et `decision: "2026-12-10"` ; les facteurs portent par mode `statut: "donnée de source"` et un champ `notes` (ex-`a_verifier`). Les champs `a_verifier`, `a_decider`, `piste_non_verifiee` et `avertissement` n'existent plus (`limites` et `explication` les remplacent dans les barèmes).
- **Textes du site** : plus aucune mention de statut ni d'avancement du projet. Une valeur estimée est dite « estimation » ou « indicatif » ; une règle est énoncée simplement (« le site ne propose pas la marche au-delà de 100 km. »). L'avertissement « Facteurs d'émission et barèmes sont provisoires » est supprimé. Les sources par barème s'écrivent « Barème (estimation)… » : le front reconnaît une valeur estimée au mot « Barème ». Le statut n'est plus ajouté au texte de la source du CO₂.
- **Page Méthode** : section « Données de source et hypothèses du projet » ; le tableau des hypothèses est construit dans `methode.js` (valeurs lues dans `/reference`, raison et appui écrits dans le script : **à compléter quand une convention s'ajoute**).
- **Interdits, contrôlés par `backend/tests/test_textes.py`** dans les pages, les scripts, `/reference` et une réponse de `/comparer` : « à valider », « provisoire », « non vérifié » (seule exception : « Vol direct non vérifié », information au voyageur), « à trancher », « à fournir », « à décider », « [NOM] », et « validé », « certifié », « officiel », « conforme ». Conséquence : un texte de configuration ne peut pas employer ces mots, même dans un autre sens.
- Aucune valeur ni aucun calcul n'a changé : tous les nombres des fichiers de configuration et des dix-neuf trajets de référence sont identiques (comparés un à un avec la version précédente).

## Format commun d'une option

Chaque option de transport, quelle que soit sa source, contient :

| Champ | Contenu |
|---|---|
| mode | identifiant d'un mode de `modes.json` : avion, train, bus, voiture, velo, marche |
| distance_km | distance du segment |
| duree_min | durée estimée |
| prix_min, prix_max | fourchette en euros, jamais une valeur unique si le prix est indicatif |
| type_prix | `reel` ou `indicatif` |
| co2_kg | émissions totales par passager (en voiture à plusieurs : la part d'un voyageur) |
| intensite_g_pkm | g CO₂e par passager·km |
| niveau | lettre A à E déduite de l'intensité |
| incertitude | fourchette autour du CO₂ |
| source | origine de chaque valeur (API, fichier, barème) : un texte par valeur, sous les clés `distance`, `duree`, `prix`, `co2` |
| co2_indicatif | seconde estimation du CO₂ par une autre méthode, avec sa source ; affichée pour information, **ne sert ni au niveau, ni au classement, ni aux totaux** (vide s'il n'y en a pas) |
| remarques | mises en garde à afficher sur l'option (par exemple : vol direct non vérifié ; « Horaires pas encore publiés » ; « Précision dégradée : … » quand une source est en panne et que le barème la remplace) |
| trajet | train et car : gares de départ et d'arrivée, correspondances, heure du trajet retenu, jour dont les horaires ont servi, `longueur_mode_km` (longueur du tracé de Transitous en train ou en car) et `longueur_trace_km` (tout l'itinéraire, marche comprise) (vide sinon) |
| aeroports | avion : aéroports possibles de chaque ville (`depart`, `arrivee`), `paire_de_calcul`, `avec_estimation` (vide sinon) |
| verification | avion : lien Google Flights de ville à ville (`nom`, `url`) |
| reperes | repères de lecture du CO₂, ajoutés par `backend/reperes.py` quand les options d'un trajet sont réunies : `niveau_libelle` (le niveau en mots), `rang_co2` et `classement`, `comparaison` (phrase calculée), `part_budget_pct` (vide tant que le budget n'est pas fourni) |
| effort | marche et vélo : temps d'effort traduit en jours d'étape (`jours`, `heures_par_jour`, `texte` : « 98 h de marche, soit environ 16 jours à 6 h par jour ») ; `jours` et `texte` vides si le trajet tient dans une journée d'effort ; vide pour les autres modes |
| trace | tracé du segment pour la carte (chantier 2a) : `points` (liste de `[longitude, latitude]`, allégée), `nature` (`itineraire`, `arc` pour l'avion, `ligne_droite` en repli), `approximatif` (vrai pour une ligne droite), `source`. **Jamais vide** : sans tracé d'une source, ligne droite entre les deux villes. Ne sert à aucun calcul |
| groupe | valeurs pour tout le groupe de voyageurs (étape B, `backend/groupe.py`) : `voyageurs`, `vehicules` (nombre de véhicules pour la voiture, vide pour les autres modes), `places_par_vehicule`, `prix_min`, `prix_max`, `co2_kg`, `incertitude`, `co2_indicatif_kg`. **Tous les autres champs restent des valeurs par personne.** Avec un seul voyageur, `groupe` répète les valeurs de l'option |
| positions | points utiles à la carte : gares ou arrêts de départ et d'arrivée (train, car), aéroports de la paire de calcul (avion) ; chacun avec `role`, `sorte`, `nom`, `lon`, `lat` (vide sinon) |

Le prix, la durée et le CO₂ s'additionnent d'un segment à l'autre.

Voyage en plusieurs segments (étape 12, `backend/voyage.py`) :

- l'utilisateur choisit un mode par segment ; le total additionne prix, durée et CO₂ des modes choisis ;
- la durée ajoute une attente entre deux segments : `voyage.attente_entre_segments_min` dans `bareme.json`, **60 min, convention du projet, sans source** ;
- le niveau A–E du voyage vient de l'intensité moyenne (CO₂ total ÷ distance totale) ;
- trois raccourcis (« le moins émetteur », « le plus rapide », « le moins cher ») prennent la meilleure option de chaque segment ; « le moins cher » compare le milieu des fourchettes de prix (convention à valider) ;
- une seule date pour tout le voyage ;
- un segment à pied ou à vélo compte pour son **temps d'effort** (la seule durée mesurée ; aucun mode ne compte les nuits), dans le total comme pour « le plus rapide » ; le total donne à part `jours_d_etape` et l'écran rappelle que la durée totale n'est pas un nombre de jours de voyage ;
- la marche et le vélo, gratuits et à 0 kg, gagnent toujours « le moins émetteur » et « le moins cher » là où ils sont proposés ;
- route : `/comparer?depart=Paris&etape1=Barcelone&arrivee=Madrid&date=…` (étapes `etape1` à `etape5`, chacune avec son `_point` facultatif ; `mode1` à `mode6` et `voyageurs`, facultatifs). La réponse contient toujours `etapes`, `segments`, `raccourcis`, `plus_emetteur`, `selection`, `voyageurs` et `places_par_vehicule`, même pour un trajet simple ;
- les segments sont calculés trois à la fois (fils d'exécution), toutes les réponses passent par le cache.

État réel : `type_prix` vaut toujours `indicatif` (aucune source de prix réel).

## Calcul et lecture du CO₂

- Formule unique pour tous les modes : **distance × facteur d'émission ADEME**.
- Vols : **calcul ADEME, comme les autres modes** (décision de l'équipe du 24 novembre 2026, étape 10). La valeur du Travel Impact Model est jointe à titre indicatif. Le choix est dans `backend/donnees/methode.json` (`co2_avion.methode` : `ademe` ou `tim`), pas dans le code.
- Niveaux (g CO₂e/passager·km, convention du projet) : A < 10, B 10–50, C 50–120, D 120–200, E > 200. **À garder en configuration, pas en dur.** Ils sont dans `backend/donnees/niveaux_co2.json`, avec un libellé en mots par niveau (très faible, faible, moyen, élevé, très élevé). Une valeur pile sur un seuil passe au niveau le plus émetteur (200 donne E). **Seuils et libellés : conventions du projet, adoptées le 10 décembre 2026, sans source.**
- Repères de lecture affichés sur chaque option (étape 11, `backend/reperes.py`) : lettre et libellé du niveau, petite échelle A–E, phrase de comparaison, classement de la moins à la plus émettrice, fourchette d'incertitude, source courte de chaque valeur. **Tout est calculé, aucune phrase n'est écrite à la main.**
- Phrase de comparaison : chaque option est comparée à la plus émettrice du trajet, la plus émettrice à la moins émettrice. « N fois moins » à partir du double, un pourcentage en dessous, « à peu près autant » sous 5 % d'écart.
- **Budget carbone annuel : non fourni (décision du 10 décembre 2026).** Le repère reste désactivé et le site n'en parle pas (la ligne de la page Méthode est cachée). Le paramètre reste prêt dans `backend/donnees/budget_carbone.json` (`valeur_kg_par_an` et `source`). Ne pas inventer la valeur : la maquette de la DA suppose 2 000 kg, sans source.
- Les facteurs d'émission viennent de l'API Impact CO2 (ADEME) : ce sont des **données de source**. Ne pas inventer de facteur. Personne n'a comparé ces valeurs à la Base Empreinte elle-même.
- État réel des facteurs (`backend/donnees/facteurs_emission.json`) : récupérés sur l'API Impact CO2 par `scripts/actualiser_facteurs.py`, qui réécrit le fichier avec la date de récupération (dernière : 24 novembre 2026). **Le site lit toujours ce fichier, jamais l'API.** La date s'affiche dans le détail de chaque option et dans « Méthode et limites ». Statut de chaque facteur : « donnée de source » ; les fourchettes et le choix du TGV sont des conventions du projet.
- Trains distingués par l'API (g/passager·km, relevé du 24 novembre 2026) : TGV 2,3 ; Intercités 5,8 ; RER ou Transilien 6,6 ; TER 22,9. Le site n'utilise que le TGV.
- Options ADEME actives, les mêmes pour tous les modes (`methode.json`, `options_ademe`) : **construction des véhicules non comptée** ; **traînées de condensation de l'avion comptées** ; une personne par voiture ; TGV pour le train.
- **Traînées de condensation : comptées (décision de l'équipe du 10 décembre 2026).** Le facteur ADEME de l'avion = carburant + traînées (224,2 g/km sur un vol court, dont 101 g de traînées, soit 45 %). C'est le réglage par défaut d'Impact CO2. Le portfolio annonçait les exclure : il est à corriger. Passer `trainees_de_condensation` à `false` les retirerait (Paris–Bangkok : 1 677 kg → 921 kg) ; il faudrait alors recalculer `trajets_reference.json`.
- Les barèmes (`bareme.json`, `bareme_prix.json`) sont des conventions du projet : calés sur très peu de trajets, souvent le seul Paris–Lyon.

## Sources de données

| Besoin | Source | État au 24 novembre 2026 |
|---|---|---|
| CO₂ tous modes | API Impact CO2 (ADEME) ou facteurs embarqués en JSON | Facteurs embarqués en JSON, rafraîchis à la main par `scripts/actualiser_facteurs.py` (clé `IMPACT_API_Key`). L'API accepte n'importe quelle clé sans le dire : une réponse correcte ne prouve pas que la clé est valide |
| CO₂ vols | Travel Impact Model (Google) | Branché (`adaptateurs/tim.py`). Clé : `TIM_API_Key` |
| Géocodage ; distance et durée en voiture, à pied et à vélo | OpenRouteService | Branché (`adaptateurs/ors.py`), profils `driving-car`, `foot-walking`, `cycling-regular`. Clé : `ORS_API_Key` |
| Durée train et bus | Transitous (API MOTIS) | Branché (`adaptateurs/transitous.py`). Contact : `TRANSITOUS_CONTACT`, envoyé dans le User-Agent ; sans lui, la source n'est pas interrogée. **Distance** : longueur du tracé du train ou du car (`legGeometry`) depuis le 9 décembre 2026, barème en repli |
| Prix train France | Jeu SNCF « Tarifs TGV INOUI et OUIGO » (CSV, licence ODbL) | Embarqué (`donnees/tarifs_sncf.csv`, version du 17 mars 2026), lu par `adaptateurs/sncf.py` |
| Aéroports (position, IATA, longueur de piste) | OurAirports `airports.csv` et `runways.csv` (domaine public) | Embarqué, réduit à 3 244 aéroports (`donnees/aeroports.csv`, fichiers du 9 décembre 2026), lu par `adaptateurs/aeroports.py` |
| Prix vols | Travelpayouts Data API, sinon barème | Barème (Travelpayouts non branché) |
| Prix bus, voiture | Barème maison (€/km ; carburant + péages) | Construit (`donnees/bareme_prix.json`), « à valider » |
| Durée avion | Estimation : distance ÷ vitesse moyenne + temps d'aéroport | Construite (`donnees/bareme.json`), « à valider » |

Écartés : Google Routes (payant), Amadeus Self-Service (fermé en juillet 2026), extraction automatique de Kayak ou Google Flights.

Ce qui reste une estimation même quand toutes les sources répondent : tous les prix, la durée de l'avion. La distance du train et du bus est mesurée sur le tracé de Transitous (barème seulement en repli).

### Travel Impact Model

- Service : `https://travelimpactmodel.googleapis.com`, clé passée en `?key=`.
- `POST /v1/flights:computeFlightEmissions` exige un vol précis (origine, destination, code compagnie, numéro de vol, date) : **pas adapté** tant qu'on n'a pas d'horaires de vols.
- La méthode « typical flight emissions » prend seulement des paires d'aéroports (jusqu'à 1 000 par requête) : **c'est celle utilisée**. Nom vérifié dans la documentation officielle : `POST /v1/flights:computeTypicalFlightEmissions`, corps `{"markets": [{"origin": "CDG", "destination": "BKK"}]}`, réponse dans `typicalFlightEmissions[0].emissionsGramsPerPax.economy`.
- Résultat en grammes par passager, par classe de voyage. Vol avec escale : additionner les tronçons.
- Un trajet inconnu revient sans émissions (ce n'est pas une erreur) : repli sur le facteur ADEME.
- D'après sa documentation, la valeur « typique » couvre les vols **directs et avec escale** d'un trajet, et les aéroports voisins à moins de 150 km. Elle répond donc pour Lyon–Bangkok, et donne la même valeur pour Orly et Roissy : **une réponse ne prouve pas qu'un vol direct existe**. Aucune de nos sources ne le dit ; l'option avion porte donc toujours une remarque de doute (« Vol direct non vérifié » par défaut).
- Elle ne compte pas les traînées de condensation (« not yet included »), contrairement au facteur ADEME.
- Les valeurs changent dans le temps : CDG–BKK valait 667 kg le 12 novembre 2026 et 665 kg le 23 ; ORY–DMK est passé de 665 à 768 kg avec la version 4 du modèle (9 décembre 2026). `valider_sources.py` ne compare donc plus à une valeur attendue : il vérifie que la source répond et que la valeur est plausible (entre 40 et 300 g par passager·km, bornes « à valider » dans `trajets_reference.json`). Une valeur est gardée 7 jours en cache, pas 30.
- **Une absence d'estimation ne prouve pas l'absence de vol** (constat du 9 décembre 2026 : « No emission estimates » pour CDG–BES, ORY–BES et BVA–BES, alors que Google Flights affichait un vol direct Roissy–Brest). Le Travel Impact Model ne sert donc pas à décider si l'avion est proposé.

### OpenRouteService

- **Adresse : `https://api.heigit.org`** (`/pelias/v1/search` et `/pelias/v1/autocomplete` pour les villes, `/openrouteservice/v2/directions/driving-car` pour la voiture). L'ancienne adresse `api.openrouteservice.org` a été fermée fin novembre 2026 (« 410 Gone ») ; la clé et les formats n'ont pas changé.
- Plan gratuit : 2 000 itinéraires/jour, 3 000 géocodages/jour (en-têtes de quota relevés le 8 décembre 2026). Mettre les réponses en cache.
- **Limite par minute** : non documentée et absente des en-têtes ; refus 429 constaté après environ 45 itinéraires en une minute. Le serveur compte ses demandes d'itinéraire sur 60 secondes et s'arrête à 40, dont 10 réservées à la voiture et aux accès aux aéroports : la marche et le vélo s'arrêtent à 30 (`disponibilites.json`, `openrouteservice`, « à valider »). Une demande non envoyée est traitée comme un quota atteint (cache ancien, sinon barème, et l'option le dit). Le compteur est en mémoire : il ne protège ni le quota du jour, ni plusieurs serveurs à la fois.
- **Distance maximale d'un itinéraire : 6 000 km, pour tous les profils** (lu dans la documentation, page « hosted-api-restrictions », et constaté le 9 décembre 2026 : Lisbonne–Iekaterinbourg passe, Lisbonne–Novossibirsk est refusé, code 2004). La limite porte sur une distance approchée, pas sur la longueur réelle (un itinéraire de 7 410 km à vélo est passé).
- Coordonnées dans l'ordre `[longitude, latitude]`.
- Géocodage : on demande 10 villes (`layers=locality`, `lang=fr`). Presque toutes les grandes villes ont des homonymes (7 « Paris », 10 « Londres ») et le premier résultat n'est pas toujours le bon (« Brest » donnait la Biélorussie). **Le site ne garde donc jamais le premier résultat en silence** :
  - pendant la frappe, à partir de 3 lettres, un menu propose des villes avec leur région et leur pays (route `/lieux`, méthode `autocomplete` de la source) ;
  - si l'utilisateur tape un nom sans choisir dans le menu et que ce nom désigne plusieurs villes, le site pose la question avant de comparer ;
  - la ville choisie repart avec son nom complet et sa position (`depart_point`, `arrivee_point` au format « longitude,latitude »), ce qui évite un nouveau géocodage.
- L'autocomplétion consomme le quota de géocodage : le site attend une pause dans la frappe et le serveur met les réponses en cache.
- Itinéraire : les codes d'erreur 2004 (plus de 6 000 km), 2009 (aucune route) et 2010 (point loin de toute route) signifient « pas d'itinéraire », pas une panne : aucune option n'est proposée pour ce mode (voiture, marche ou vélo).

### Transitous

- `GET https://api.transitous.org/api/v6/plan`, coordonnées en « latitude,longitude » (l'inverse d'OpenRouteService).
- Durée retenue : le trajet le plus rapide parmi tous les départs du jour demandé (24 h), de centre à centre, avec jusqu'à 45 min pour rejoindre la gare. Un trajet n'est un « train » que si plus de la moitié du temps en véhicule est en train (idem pour le car). C'est le seul endroit où la date du voyage sert.
- **Horizon** : les horaires complets ne sont publiés qu'environ 23 jours à l'avance (mesuré le 9 décembre 2026 sur Paris–Lyon : 139 min jusqu'à J+22, 146 à 151 min de J+23 à J+28, 161 min au-delà). Pour une date plus lointaine, le site compare avec le même jour de la semaine à une date plus proche, hors jours fériés, et l'option dit « Horaires pas encore publiés ». `valider_sources.py` mesure cet horizon et alerte s'il passe sous le réglage.
- Transitous refuse la quatrième demande simultanée (HTTP 429) : deux demandes à la fois au plus, un nouvel essai après 2 s.
- Second avis pour le train en France : si Transitous ne trouve rien mais que la grille des tarifs SNCF contient la liaison, le train est proposé avec une durée par barème et la remarque « Liaison existante selon la grille SNCF, horaires non trouvés ».
- Tous ces réglages sont dans `backend/donnees/disponibilites.json` (`transitous`), « à valider ».
- Aucun itinéraire trouvé = pas d'option pour ce mode (ce n'est pas une panne).

### Cache

- Un fichier JSON, `backend/cache/reponses.json`, ignoré par Git, sans clé d'API.
- **Refait le 9 décembre 2026** (`commun.py`) : gardé **en mémoire**, lu une fois (relu seulement si le fichier a changé sans le serveur : date ou taille différente, cas d'un script lancé à côté), écrit **sans indentation** à chaque nouvelle réponse. Écriture d'un seul geste : fichier provisoire `reponses.json.provisoire`, `fsync`, puis `os.replace` ; un arrêt brutal laisse l'ancien fichier entier (testé en tuant un programme en pleine écriture). Si l'écriture échoue, le site continue avec la mémoire.
- **Ménage** à la lecture, puis une fois par jour : sont retirées les clés d'anciens formats (`commun.CLES_ABANDONNEES`), les réponses « rien trouvé » de plus de 24 h (marquées `absence`), et toute réponse de plus de **90 jours** (`SECOURS_CACHE_JOURS`, convention « à valider » : entre 30 et 90 jours, une réponse ne sert plus que de secours). Clés actuelles : `ors:v2:…`, `transitous:v4:…`.
- Limite restante : deux programmes qui écrivent en même temps (serveur et script) peuvent perdre la dernière réponse de l'un ; rien n'est abîmé.
- Une vraie réponse est réutilisée pendant 30 jours (7 jours pour le Travel Impact Model, dont les valeurs bougent) ; au-delà, la source est réinterrogée et l'ancienne réponse ne sert que de secours.
- Une réponse « rien trouvé » (pas de trajet, pas de route, vol inconnu, ville inconnue) n'est gardée que 24 heures et ne sert jamais de secours.

## Règles de fiabilité

1. Chaque valeur porte sa provenance, et le site l'affiche (depuis le chantier 4a : « mesuré » ou « estimé » dans le détail de l'option, nom des sources sur la page Méthode).
2. Les prix indicatifs sont toujours des fourchettes.
3. Repli à trois niveaux : source en direct → cache de la même requête → estimation par barème. Le site ne plante pas : il dégrade la précision et le dit.
4. Une page « Méthode et limites » détaille sources, formules et exclusions (traînées de condensation, hébergement).
5. Un jeu d'une dizaine de trajets de référence sert de test de non-régression.

État réel : les cinq règles sont appliquées (étape 13). Pour la règle 4 : les traînées ne sont pas une exclusion tant que le réglage actif les compte.

Règle 3, en détail (testée en coupant chaque source à son tour) :

- quand le barème remplace une source, l'option porte une remarque « Précision dégradée : … » qui dit quelle source manque, pourquoi (ne répond pas, quota atteint, clé refusée, adresse fermée : `commun.decrire_panne`) et ce qui n'est plus vérifié (existence d'un train, d'un car, d'une route) ;
- chaque panne est aussi écrite dans la console du serveur (« [source en panne] … ») ;
- il n'existe pas de repli pour le géocodage : si OpenRouteService est en panne et la ville absente du cache, la recherche échoue avec un message qui dit pourquoi ; le menu de villes, lui, affiche « propositions indisponibles, tapez le nom en entier » ;
- une erreur imprévue dans un mode ne fait pas perdre les trois autres : le mode passe dans « sans option ».
- **Non vérifié en réel** : le code HTTP d'un quota dépassé (429 supposé ; un 403 est annoncé comme « clé invalide ou quota épuisé »). Il faudrait épuiser un quota pour le constater.

Règle 5, en détail (`backend/donnees/trajets_reference.json`) :

- « trajets » : trois vols, contrôlés avec une tolérance (2 % pour le calcul ADEME dans les tests). Pour le Travel Impact Model, `valider_sources.py` vérifie seulement la réponse et la plausibilité ;
- « tous_modes » : dix-neuf trajets courts, moyens et longs, six modes, avec et sans train, car, route, avion, marche ou vélo (relevé du 9 décembre 2026 pour un voyage le 16). Parmi eux : Paris–Versailles (marche et vélo en moins d'une journée), Paris–Londres et Marseille–Ajaccio (vélo écarté à cause du ferry), Paris–Lyon à J+45 (au-delà de l'horizon), Barcelone–Madrid depuis deux points de Madrid distants de 3 km, Paris–Brest (aucune estimation du Travel Impact Model), La Rochelle–Dunkerque, Paris–Gap, Lyon–Turin. Le fichier garde ce que les sources ont répondu ; le test le rejoue sans Internet, en se plaçant au jour du relevé, et vérifie les modes proposés, la raison des modes absents, la distance, la durée, le prix, le CO₂, le niveau, la paire de calcul de l'avion, les jours d'étape de la marche et du vélo, le début des remarques et le classement, à 2 % près ; il échoue aussi si un mode au-delà de son plafond est demandé à la source ;
- ces valeurs sont produites par `scripts/relever_trajets_reference.py`, à relancer quand l'équipe change un facteur, un barème ou un réglage (le test échoue alors, c'est voulu). Elles disent ce que le site calcule, **pas que ce calcul est juste** : elles héritent des facteurs et barèmes « à valider ».

## Méthode retenue pour l'avion (décision du 24 novembre 2026)

**Le CO₂ de l'avion est calculé avec les facteurs ADEME (Impact CO2), comme les autres modes.** La valeur du Travel Impact Model reste affichée à titre indicatif, avec sa source, mais ne sert ni au niveau A–E ni au classement.

Raison : une comparaison homogène. Avec le Travel Impact Model pour le seul avion, l'avion ressortait deux à trois fois plus bas que par le calcul ADEME, et parfois sous la voiture (Paris–Barcelone : 85 kg en avion contre 115 kg en voiture).

Tableau du 24 novembre 2026, calculé depuis Orly. Depuis le chantier 1, la paire de calcul part de Roissy (Paris–Lyon : 412 km, 92 kg) et le Travel Impact Model a changé de version (Paris–Lyon : 73 kg le 9 décembre).

| Vol | Calcul ADEME (retenu) | Travel Impact Model (indicatif) |
|---|---|---|
| Paris–Lyon, 392 km | 88 kg, niveau E | 62 kg |
| Paris–Barcelone, 827 km | 185 kg, niveau E | 85 kg |
| Paris–Bangkok, 9 441 km | 1 677 kg, niveau D | 665 kg (Google Flights affichait 616 kg dans le portfolio) |

Pourquoi Google Flights affiche moins, en termes simples :

1. **Les traînées de condensation** : le facteur ADEME les compte (45 % du total), le Travel Impact Model non.
2. **Avion moyen contre avion précis** : l'ADEME donne un facteur moyen par longueur de vol ; le Travel Impact Model part des avions, des sièges, du remplissage et du fret de chaque ligne. Sans les traînées, le calcul ADEME donnerait encore 921 kg pour Paris–Bangkok.
3. **Valeur « typique »** : un seul chiffre pour les vols directs et avec escale d'un trajet.

La page « Méthode et limites » l'explique aux utilisateurs.

## Avion de ville à ville (chantier 1, décisions du 9 décembre 2026)

Le site ne sait pas de quel aéroport partent les vols, ni s'il en existe. La carte s'intitule « Avion · Paris → New York ». Réglages dans `backend/donnees/disponibilites.json` (`avion`), **tous « à valider »**.

- **Pas d'avion en dessous de 300 km** à vol d'oiseau entre les deux villes (Paris–Bruxelles, Lyon–Turin, Lyon–Marseille).
- **Aéroports proches** : jusqu'à 5, grands ou moyens, à moins de 100 km ; seulement les grands au-delà de 3 000 km.
- **Aéroports possibles** (listés sur la carte, avec leur distance au centre) : ceux pour lesquels le Travel Impact Model a au moins une estimation avec un aéroport de l'autre ville. S'il n'a aucune estimation : tous les aéroports proches, la remarque « Aucune estimation du Travel Impact Model : vol à vérifier », et pas de valeur indicative. Seule exception : aucune estimation **et** rien que des aéroports moyens des deux côtés, alors pas d'avion.
- **Paire de calcul** (distance, CO₂, durée) : de chaque côté, parmi les aéroports possibles qui ne sont pas à plus de 30 km de plus que le plus proche, celui qui a la plus longue piste. C'est un indice de l'aéroport principal, pas une mesure du trafic. Donne Roissy, JFK, Suvarnabhumi, Heathrow, et Ajaccio plutôt que Figari. Les sources de l'option nomment la « paire de calcul ».
- **Temps ville–aéroport** : OpenRouteService en voiture, pour la paire de calcul seulement (2 appels par segment, en cache par couple ville–aéroport ; rayon d'accroche de 2 000 m côté aéroport).
- **Remarques** : « Vol direct non vérifié » par défaut ; « Peu de lignes depuis cet aéroport : vol à vérifier » si tous les aéroports possibles d'un côté sont moyens ; « Probablement avec escale » si la valeur du Travel Impact Model par km dépasse 2 fois le facteur ADEME sans traînées.
- **Lien Google Flights** de ville à ville, tous aéroports possibles : `https://www.google.com/travel/flights/search?tfs=…&hl=fr`. Format **non documenté par Google**, vérifié dans Edge le 9 décembre 2026 sur quatre cas (jusqu'à 3 aéroports au départ et 4 à l'arrivée). Aucun changement de la politique de sécurité de contenu.

## Carte interactive (chantier 2)

Trois sous-étapes : 2a données et 2b affichage (**faites le 9 décembre 2026**), 2c construire le voyage sur la carte (**ne pas commencer sans l'accord de l'utilisateur**). Contraintes : le navigateur ne contacte aucun autre site (ni tuiles, ni police, ni script externe), la politique de sécurité de contenu reste `default-src 'self'` (s'arrêter et expliquer avant de l'assouplir), tout reste faisable sans la carte, au clavier, et aucune information ne passe par la seule couleur.

### Données (2a)

Réglages dans `backend/donnees/carte.json`, **tous « à valider »**.

- **Fond de carte** : `frontend/donnees/fond_de_carte.json`, contours des pays de Natural Earth (`ne_50m_admin_0_countries`, fichier de la branche principale du dépôt, annoncé « 5.2.0-pre », téléchargé le 9 décembre 2026, **domaine public**, attribution non obligatoire). Produit par `scripts/preparer_fond_de_carte.py` : anneau extérieur de chaque polygone, simplifié à 0,05°, 2 décimales, îlots de moins de 0,02 degré carré retirés, nom français du pays. **207 pays, 28 615 points, 442 Ko** (144 Ko une fois compressé, mais le serveur ne compresse pas). Chargé seulement quand la carte est dépliée (décision du 9 décembre 2026).
- **Tracés** (`backend/geometrie.py`) : polyligne encodée d'OpenRouteService (précision 5) pour la voiture, la marche et le vélo ; `legGeometry` de Transitous (**précision 6**, lue dans la réponse) pour le train et le car, de centre à centre ; arc de grand cercle de 33 points entre les aéroports de la paire de calcul pour l'avion ; ligne droite `approximatif` quand aucune source ne donne de tracé (barème, grille SNCF).
- **Trous** : Transitous renvoie parfois la marche vers la gare sans point. Le serveur rattache alors le tracé au centre de la ville par un trait droit (au-delà de 50 m d'écart, `transitous.TROU_MAX_KM`).
- **Allègement** : Douglas-Peucker, tolérance = un millième de la longueur (20 m au moins), 4 décimales. Voiture Paris–Lyon : 3 162 points → 87 ; vélo : 8 875 → 138. **Le tracé allégé est plus court que le vrai** (vélo 553 → 514 km) : il ne sert à mesurer aucune distance.
- **`/comparer` répond en JSON compact** (décision du 9 décembre 2026) : Paris–Lyon pèse 19,5 Ko avec ses cinq tracés (11,6 Ko avant la carte).

### Distance du train et du car (décision du 9 décembre 2026)

**La distance est la longueur du tracé de Transitous**, mesurée sur le tracé complet (pas le tracé allégé), sur les seules étapes en train (ou en car) du trajet retenu : `distance_mesuree_km` dans les données gardées, source « Transitous, longueur du tracé ». Le métro ou le bus pris pour rejoindre la gare n'est pas compté. **Repli sur le barème** (vol d'oiseau × détour) si une étape n'a pas de tracé ou si son tracé est plus court que 98 % de la ligne droite entre ses deux arrêts (tracé incomplet), et bien sûr quand Transitous est en panne ou que le train vient de la grille SNCF. Le CO₂ et le prix au kilomètre suivent.

Effet relevé le 9 décembre 2026 (voyage le 16), distance et CO₂ :

| Trajet | Train, barème | Train, tracé | Car, barème | Car, tracé |
|---|---|---|---|---|
| Paris–Lyon | 433 km, 1,00 kg | 436 km, 1,00 kg | 472 km, 15,6 kg | 464 km, 15,4 kg |
| Lyon–Turin | 256 km, 0,59 kg | 311 km, 0,71 kg | 279 km, 9,3 kg | 301 km, 10,0 kg |
| Paris–Barcelone | 912 km, 2,10 kg | 1 074 km, 2,47 kg | 995 km, 33,0 kg | 1 031 km, 34,2 kg |
| Lyon–Grenoble | 103 km, 0,24 kg | 131 km, 0,30 kg | 112 km, 3,7 kg | 104 km, 3,5 kg |

Le barème sous-estimait le train presque partout (Madrid–Lisbonne : 552 → 818 km, non examiné). Les trajets de référence gardent la distance mesurée dans `releve` (`distance_km` du train et du car, `null` si barème) ; le test refabrique un tracé de cette longueur.

### Affichage (2b)

- **Leaflet 1.9.4**, hébergé dans `frontend/leaflet/` (`leaflet.js` 148 Ko, `leaflet.css` 15 Ko, `LICENSE`), **licence BSD à deux clauses**, sans étape de construction. Vérifié dans Edge : **aucune violation de `default-src 'self'`** (pas de tuiles, pas de contrôle d'attribution de Leaflet, dont le drapeau porte un style en ligne ; les images de marqueurs de Leaflet ne sont ni copiées ni demandées).
- `frontend/carte.js` (chargé avant `app.js`). **Depuis le 10 décembre 2026, la carte est un petit complément dans la colonne de droite** (décisions de l'utilisateur ; le bloc « Carte du voyage » en tête des résultats, son bouton « Afficher la carte » et la liste « Mode tracé sur la carte » n'existent plus) :
  - **petite carte** (`#carte-vignette`), à partir de 64 rem de large : seule occupante de la colonne de droite (17 rem), en haut, `position: sticky` (elle reste visible quand la page défile), 272 × 256 px, sans cadre ni fond. Mer transparente ; pays du voyage en blanc avec un contour net, les autres en contours pâles ; étapes numérotées ; tracé. Posés dessus, quatre boutons de 28 px : « Zoom avant », « Zoom arrière », « Revenir à la vue de départ », « Agrandir la carte du voyage … ». On la déplace à la souris ou au doigt ; **la molette ne zoome qu'après un clic sur la carte** et cesse dès que le pointeur en sort ; au clavier, flèches et touches + et − quand elle a le focus ;
  - **vue de départ** (les deux cartes) : le pays entier quand toutes les étapes sont dans le même pays, sinon l'ensemble des pays du voyage (ceux des étapes et ceux que traversent les tracés affichés, sauf l'arc de l'avion). Le pays d'un point est cherché dans le fond de carte (`terreEn`). Trois conventions **« à valider »**, en tête de `carte.js` : une île compte si elle est à moins de 3° du morceau où se trouve la ville (la Corse oui, la Guyane non) ; un pays large de plus de 60° de longitude (Russie, Canada) n'est pas montré en entier ; une ville côtière tombée dans la mer du fond simplifié est rattachée à la terre voisine (0,3° au plus). Un changement de mode ne recadre plus la carte, sauf si les pays traversés changent ;
  - **en dessous de 64 rem**, pas de petite carte : bouton « Voir la carte » en bas de page, qui ouvre la carte agrandie. Leaflet et le fond ne sont alors chargés qu'à son premier usage (sur grand écran, ils le sont d'office) ;
  - **carte agrandie** : un `<dialog>` ouvert par `showModal()` (bouton d'agrandissement ou « Voir la carte » ; Échap ou « Fermer » pour revenir ; le navigateur rend le focus au bouton qui l'a ouverte). C'est là seulement que sont la légende, l'aide clavier, la liste des segments avec ses liens, les pictogrammes cliquables et les mentions.
- **Ce qui est tracé** : les étapes (pastille numérotée, avec le nom dans la carte agrandie) et, pour chaque segment, **le mode choisi** (bouton radio, raccourcis) dans un voyage à étapes ; **sans choix, donc pour un trajet simple, la première ligne de la liste**, dans l'ordre du tri (le train sur Paris–Lyon). Ouvrir un détail ne change pas le tracé. Petits cercles pour les gares, arrêts et aéroports (`positions`), dans la carte agrandie seulement.
- **Style de trait par mode** dans `modes.json` (champ `trait` : `couleur`, `tirets`, `nom`), contrôlé par `modes.py`, qui refuse deux modes au même dessin : train continu, car tirets longs, voiture tirets courts, avion tiret-point, vélo tiret-deux points, marche petits tirets serrés. Tracé approximatif et raccord étape–gare ou étape–aéroport : points espacés. Pictogramme du mode au milieu du segment, légende sous la carte. Couleurs à 4,5:1 au moins sur la terre et la mer (calculé).
- **Survol ou focus** : le texte sous la carte donne le segment, le mode, la distance, la durée et le CO₂ (pas d'infobulle flottante). Zone sensible de 24 px autour du trait. **Clic sur le trait, ou Entrée sur le pictogramme** (un vrai lien de 32 px) : focus sur le titre du segment.
- **Clavier** : boutons au-dessus de la carte (zoom, quatre directions, vue d'ensemble, 44 px), qui servent aussi d'alternative au glisser ; flèches et touches + et − quand la carte a le focus ; le focus n'est pas piégé.
- **Équivalent textuel** : liste « Segment 1 : Paris → Lyon, train, 436 km, 2 h 21, 1 kg CO₂e », mise à jour avec le tracé. Deux copies : l'une dans la page, sous le titre, **non affichée mais lue par les lecteurs d'écran** (`#carte-liste-texte`, du texte sans lien) ; l'autre visible dans la carte agrandie, avec un lien vers chaque segment (le lien ferme la fenêtre).
- **Vérifié le 10 décembre 2026** dans Edge piloté par programme, à 1 280, 768 et 320 px : axe 4.14 sur les sept états, plus deux détails ouverts et la carte agrandie (trajet et voyage), aucune violation ; ordre de tabulation : options, lien du bas de page, carte, +, −, vue de départ, agrandir, pied de page ; touches + et −, flèches, boutons, molette avant et après un clic, glisser à la souris, Échap qui rend le focus ; aucune violation de la politique de sécurité. Captures dans `diagnostic/captures/detail_et_carte/`. **Non vérifié** : le déplacement au doigt (pas d'écran tactile), un lecteur d'écran.
- **Méridien 180°** : `carte.js` déroule les longitudes et coupe le tracé en deux morceaux au bord de la carte (vérifié sur Tokyo → Los Angeles).
- **Mentions** sous la carte : Natural Earth, OpenRouteService, Transitous, © les contributeurs d'OpenStreetMap, Leaflet.
- **Vérifié le 9 décembre 2026 dans Edge piloté par programme** : audit axe 4.14 sur les sept états, carte dépliée (aucune violation) ; parcours au clavier avec de vraies touches ; survol et clic à la souris ; 320, 768 et 1 280 px sans défilement horizontal (captures dans `diagnostic/captures/`).
- **Poids** : voir le tableau du rapport ; Leaflet et le fond ajoutent 605 Ko, seulement au dépliage.

Faiblesses connues :

- le fond ne montre que des contours de pays : ni villes, ni routes, ni relief ; frontières « de fait » de Natural Earth, lacs et enclaves retirés, 35 très petits pays ou territoires absents, voisins simplifiés séparément ;
- le fond est une image (canvas) sans description : un lecteur d'écran n'en tire rien, d'où la liste ; **aucun essai avec un lecteur d'écran** ;
- l'arc de l'avion n'est pas la route d'un vol ; le raccord centre–aéroport ou centre–gare est un trait droit ;
- petite carte : terre et mer ne se distinguent que par le blanc des pays du voyage ; dans un trajet simple, elle ne peut montrer que la première ligne de la liste (il faut trier pour voir un autre mode) ; dans un voyage à étapes, le mode coché au départ est « le moins émetteur », donc souvent le vélo ; un voyage vers un pays très large (Russie, Canada) ou qui passe le méridien 180° n'a pas de vue « pays entier » ; l'ordre de tabulation place la carte après toutes les options alors qu'elle est en haut à droite à l'écran ;
- noms de villes qui peuvent se chevaucher quand deux étapes sont proches (non regardé sur Paris–Versailles) ;
- trois des six dessins de trait sont des tirets de longueurs différentes : la légende et le pictogramme lèvent le doute, pas le trait seul sur un court segment ;
- aucun test automatique de `carte.js` (comme le reste du JavaScript) ; vérifié seulement dans Edge, pas sur un vrai téléphone ni au toucher ;
- les trajets de référence ne contrôlent pas les tracés ; deux trajets seulement ont servi à vérifier que Transitous suit la voie.

## Refonte de la page de résultats (chantier 4)

Cible : `DA/maquette_resultats_bureau.png`. **Seul le front change.** Principe : moins d'informations sur la page, les plus importantes d'abord ; le reste à la demande, jamais supprimé. Trois sous-étapes : 4a recherche et lignes d'options (**faite le 10 décembre 2026**), 4b carte, tri et bas de page (**petite carte à droite et bas de page faits le 10 décembre 2026**, voir « Affichage (2b) » ; tri et cases des modes à gauche : pas commencés), 4c vérifications (**pas commencée**).

À ne pas reproduire de la maquette (décision de l'utilisateur) : le sélecteur « FR · € », le tri « Meilleur équilibre », la part du budget carbone tant que sa valeur manque, les horaires précis de vol, le lien « À propos ». Le site s'appelle Ecotravel. Le champ « Voyageurs », d'abord écarté, existe depuis l'étape B (10 décembre 2026).

4a, ce qui est fait (`app.js`, `index.html`, `style.css`) :

- **Barre de recherche compacte** : après une recherche réussie, le formulaire est masqué et une barre d'une ligne rappelle départ, étapes, arrivée et date ; le bouton « Modifier » (`aria-expanded`) rouvre le formulaire et y place le focus. Avant la recherche, et en cas d'erreur ou de question entre homonymes, le formulaire reste complet.
- **Une ligne par option** (`construireOption`) : pictogramme, nom du mode, badges, précision courte (`precisionCourte` : gares et correspondances pour le train et le car, paire de calcul pour l'avion, jours d'étape pour la marche et le vélo, sinon distance et note du mode), alertes, puis prix, durée et CO₂ dans trois colonnes de largeur fixe, donc alignées. Sur téléphone, les trois valeurs passent sous le nom, avec leur intitulé.
- **Prix** : toujours la fourchette (« 16 à 115 € ») avec « indicatif » dessous ; « Gratuit » pour 0 à 0.
- **CO₂ sur la ligne** : lettre, kg, « CO₂e » dessous ; à 0 kg, « Aucune / émission à l'usage ».
- **Badge « Le moins cher »** ajouté (milieu des fourchettes, égalité admise comme pour le CO₂ : marche et vélo le portent tous deux). Convention à valider.
- **Alertes courtes** (`ALERTES` dans `app.js`) : le serveur n'envoie que des phrases ; le front reconnaît les plus importantes à leur début et les résume (« Précision dégradée », « Horaires pas encore publiés », « Horaires non trouvés », « Probablement avec escale », « Vol à vérifier », « Comprend un ferry »). **Une nouvelle remarque du serveur qui n'est pas dans cette liste n'apparaît que dans le détail** : penser à compléter la liste.
- **Détail à la demande** (refait le 10 décembre 2026, décision de l'utilisateur : plus de panneau « Comprendre l'impact » à droite) : bouton « Détail » par ligne (`aria-expanded`, `aria-controls`, flèche qui change de sens). À toutes les largeurs, il déplie une zone **sous la ligne, dans la carte de l'option**, qui repousse les suivantes ; **plusieurs détails peuvent rester ouverts** ; aucune zone n'a sa propre barre de défilement ; le focus reste sur le bouton (la zone le suit dans la page). Contenu en trois blocs (`construireDetail`) que le style range en 1, 2 ou 3 colonnes selon la place : le CO₂ (en grand, échelle A–E, phrase de comparaison, classement, fourchette, budget si fourni, valeur indicative de l'avion) ; la durée, le trajet retenu, les remarques complètes, les aéroports possibles et le lien Google Flights ; « mesuré ou estimé » pour chaque valeur et la date du facteur. Plus aucun détail n'est ouvert d'office.
- **Sources** : plus de nom de source sous chaque valeur ni de bloc « Sources des valeurs ». Un lien « Sources et méthode » sous le titre, un autre dans le détail. **Conséquence pour la règle de fiabilité n° 1** : la page de résultats ne nomme plus la source de chaque valeur, elle dit seulement « mesuré » ou « estimé » (`natureDesValeurs`, déduit du texte des sources) ; les noms sont sur la page Méthode. Les textes complets restent dans la réponse de `/comparer`.
- **Plusieurs segments** : un bloc par segment avec ses lignes et un bouton radio « Choisir » par ligne (mode choisi : filet épais à gauche), puis le total du voyage et les trois raccourcis, désormais **après** les segments.

Vérifié le 10 décembre 2026 dans Edge piloté par programme, à 1 280 et 320 px : aucune erreur ni violation de la politique de sécurité, pas de défilement horizontal, barre et détail au clavier. **Pas encore refait** : audit axe, parcours complet, captures avant/après (4c).

Faiblesses connues de la 4a :

- hauteurs à 1 280 px, sans détail ouvert (10 décembre 2026) : Paris–Lyon 2 131 px (3 269 après la 4a, 2 275 avec la vignette fixe), Paris–Barcelone–Madrid 3 869 px (5 264, puis 4 143). Un détail ajoute 340 px (train) à 1 050 px (avion, à cause de la liste des aéroports). Sur 1 280 × 800 les options ne tiennent pas encore sans défiler (la dernière finit à 1 111 px) : reste de la 4b ;
- dans un voyage à étapes, la colonne du nom est étroite sur grand écran : la précision courte passe sur quatre ou cinq lignes ;
- « mesuré » pour la durée du train veut dire « tirée des horaires », pas chronométrée ;
- les noms de gares sont ceux de la source, parfois en capitales.

## Fiche de voyage (étape A, 10 décembre 2026)

Trois étapes : A fiche de voyage et B nombre de voyageurs (**faites le 10 décembre 2026**), C page « Pour les professionnels » (**faite le 10 décembre 2026**, voir la section de ce nom).

- **Lien partageable** : après une recherche, `app.js` réécrit l'adresse de la page (`history.replaceState`) avec les villes, leur position (`_point`), la date, `voyageurs` et `mode1` à `mode6` (le mode choisi par segment). Rien d'autre : aucune donnée personnelle.
- **Un mode par segment, y compris sur un trajet simple** (correction du 10 décembre 2026) : chaque ligne a son bouton radio « Choisir ». Voyage à étapes : le mode coché au départ est le moins émetteur. **Trajet simple : aucun mode n'est retenu au départ** ; la carte « Votre choix » le dit, et la petite carte trace alors la première ligne de la liste.
- **`/comparer` accepte `mode1` à `mode6`** (facultatifs) et renvoie `plus_emetteur` (total fait de l'option la plus émettrice de chaque segment) et `selection` (`modes`, `modes_refuses`, `total`, `ecart`). Un mode demandé qui n'est pas proposé : le défaut est gardé (aucun mode sur un trajet simple) et `modes_refuses` porte une phrase, affichée en tête des résultats (`#avis-lien`). Un identifiant inconnu n'est jamais recopié dans la phrase.
- **Phrase d'écart** (`voyage.phrase_d_ecart`, mêmes seuils que `reperes.py`) : le voyage sélectionné est comparé au plus émetteur ; le plus émetteur au moins émetteur ; 0 kg donne « N'émet pas de CO₂ à l'usage. » ; face à un voyage à 0 kg, pas de rapport calculé ; `None` si une seule combinaison existe. Sur un trajet simple, elle parle d'« option » et non de « voyage ». **Calculée par le serveur seulement** : quand l'utilisateur change de mode, la page redemande `/comparer` avec les modes (réponse depuis le cache, environ 0,6 s mesuré en local) et garde les phrases déjà reçues. **Si le serveur ne répond pas**, un message le dit (`#ecart-indisponible`, `role="status"`) ; le total, recalculé dans la page, reste affiché.
- **« Copier le lien »** : `navigator.clipboard`, confirmation dans `#etat-lien` (`role="status"`). Si le navigateur refuse (site ouvert sans HTTPS ailleurs que sur `localhost`), le lien s'affiche dans un champ étiqueté, sélectionné.
- **Fiche imprimable** : bouton « Imprimer ou enregistrer en PDF » (`window.print()`). La fiche est un bloc à part, `#fiche`, rempli par `construireFiche` et montré seulement par `@media print`. Contenu : itinéraire ; pour un voyage à étapes, le mode choisi de chaque segment et le total ; par segment, **un tableau compact de toutes les options** (mode, prix, durée, CO₂, niveau en lettre et en mots) ; **le détail complet du seul mode choisi**, avec la source de chaque valeur en toutes lettres ; sans mode choisi (trajet simple), le tableau et les sources de chaque option en petit ; phrase d'écart, date des facteurs, mises en garde, date d'édition, lien. Noir sur blanc.
- **Nombre de pages** (PDF produit par Edge, A4, 10 décembre 2026) : Paris–Lyon sans mode choisi 1 page ; avec l'avion choisi (le détail le plus long) 2 pages ; Paris–Barcelone–Madrid (train puis avion) 3 pages.
- Vérifié le 10 décembre 2026 dans Edge piloté par programme : lien rouvert (modes et voyageurs rétablis), mode refusé, copie et copie refusée, serveur coupé puis rétabli, PDF, rendu « impression » en couleurs et en niveaux de gris, 320, 768 et 1 280 px, axe 4.14 sans violation. Captures dans `diagnostic/captures/fiche/`.

Faiblesses connues : un lien dont la date est passée rouvre le formulaire en erreur (« Cette date est déjà passée ») ; le lien ne fige aucune valeur (les sources sont réinterrogées) ; l'impression n'a été vue que par le rendu d'Edge, pas sur papier ; un mode choisi sur un trajet simple ne peut plus être « déchoisi » sans relancer la recherche ; dans la fiche, seul le mode choisi a ses sources (les autres options renvoient à la page Méthode).

## Nombre de voyageurs (étape B, 10 décembre 2026)

Champ « Voyageurs » du formulaire (1 à 9, 1 par défaut), paramètre `voyageurs` de `/comparer`, repris dans le lien partageable. Calcul dans `backend/groupe.py`, réglages dans `bareme.json` (`groupe` : `voyageurs_max`, `places_par_vehicule`), **« à valider »**.

- **Aucun appel de plus aux sources** : les options sont calculées pour une personne comme avant (même cache), puis `groupe.appliquer` en déduit les valeurs du groupe, avant les repères.
- **Avion, train, car, vélo, marche** : groupe = valeur d'une personne × nombre de voyageurs. La valeur par personne ne change pas.
- **Voiture : comptée par véhicule.** Vérifié dans `facteurs_emission.json` (« Voiture thermique, une personne à bord », 110,56 g/km) et `bareme_prix.json` (« Une seule personne dans la voiture : elle paie tout ») : le facteur et le prix sont ceux du véhicule entier. Nombre de véhicules = voyageurs ÷ places, arrondi au supérieur ; groupe = un véhicule × nombre de véhicules ; par personne = groupe ÷ voyageurs. **5 places par voiture, conducteur compris : décision de l'équipe du 10 décembre 2026, sans source.**
- **Le niveau A à E reste par personne.** En voiture il peut changer : Paris–Lyon (465 km, 51 kg par voiture) donne 110,6 g/km et C seul, 55,3 g/km et C à deux, 22,1 g/km et B à cinq ; à six, deux voitures, 36,9 g/km et B.
- **Champs touchés** : `prix_min`, `prix_max`, `co2_kg`, `intensite_g_pkm`, `niveau`, `incertitude` de la voiture (par personne) ; ses textes `source.co2` et `source.prix` (complétés par « 1 véhicule pour 5 voyageurs… ») ; une remarque de plus sur la voiture ; `groupe` sur toutes les options (dont `co2_indicatif_kg` pour l'avion) ; `groupe` dans chaque total (`totaliser`, raccourcis, `plus_emetteur`, `selection`) ; un avertissement de plus dans la réponse. La part du budget carbone annuel reste par personne.
- **Cohérence** : classement, phrases de comparaison, raccourcis, badges, tri et phrase d'écart portent sur les valeurs par personne ; le total d'un groupe valant toujours la part d'une personne × le nombre de voyageurs, l'ordre est le même pour le groupe. À cinq, la voiture passe devant le car sur Paris–Lyon (10 kg par personne contre 15).
- **Affichage** : à plusieurs, le total du groupe en grand et la valeur par personne dessous (ligne, détail, total du voyage, fiche, carte) ; la note « Une personne à bord » de la voiture est remplacée par « 5 voyageurs dans 1 véhicule ». **Avec un seul voyageur, rien ne change** : les tests qui existaient avant l'étape B passent sans modification.
- Valeur fausse (0, 10, « deux », « 2,5 ») : le formulaire affiche « Indiquez un nombre de voyageurs entre 1 et 9, en chiffres. » ; le serveur répond 400 avant d'interroger une source.
- Tests : `backend/tests/test_groupe.py` (un, deux, cinq et six voyageurs, sources simulées).

Faiblesses connues : ni tarif de groupe, ni réduction, ni carte de transport ; pas de voiture de plus de cinq places ni de minibus ; le poids des passagers sur la consommation n'est pas compté ; tous les voyageurs prennent le même mode ; la phrase de comparaison d'une option dit toujours « sur ce trajet » sans rappeler qu'elle vaut par personne ; à deux, la précision sous chaque chiffre passe sur trois lignes dans les colonnes étroites.

## Page « Pour les professionnels » (étape C, 10 décembre 2026)

`frontend/pro.html` et `frontend/pro.js`, dans le menu des trois pages. **Seul le front change** : aucune route nouvelle, aucun calcul.

- **Mention visible en tête** : « Démonstrateur réalisé dans le cadre d'un projet de fin d'études. Les prix sont indicatifs. Le site n'est pas destiné à un usage commercial en l'état. »
- **Contenu** : ce que l'outil permet (comparer, calculer pour un groupe, lien partageable, fiche imprimable, écart avec le plus émetteur), lien vers la page Méthode, conditions d'usage des données, description de `/comparer`, limites à connaître. **Ni formulaire de contact, ni inscription, ni collecte.**
- **Description de `/comparer`** : paramètres, trois cas de réponse (comparaison, question entre homonymes `a_preciser`, erreur avec son code), clés de la réponse, champs d'une option. **C'est une documentation, pas une API ouverte** : la page écrit que la route n'est pas garantie et que rien ne protège les quotas des sources.
- **La description suit le code** : `backend/tests/test_pro.py` compare les noms écrits dans la page (`<code>…</code>`) aux clés d'une vraie réponse, aux champs d'une option, à `SEGMENTS_MAX`, à `LONGUEUR_MAXIMUM` et au plafond de voyageurs. **Ajouter une clé à la réponse fait échouer ce test tant que la page n'en parle pas.**
- **Pas de liste de modes dans la page** : le tableau des identifiants et le plafond de voyageurs sont lus dans `/reference` par `pro.js`.
- **Conditions d'usage** : « Transitous, un service réservé aux usages non lucratifs » (formule donnée par l'utilisateur ; la page Méthode disait « libre pour un usage non commercial » et a été alignée). **Les conditions de Transitous n'ont pas été relues à cette occasion : à vérifier par l'équipe.**
- **Note du facteur voiture** (`facteurs_emission.json`, `a_verifier`) : elle disait que le nombre de passagers n'était pas pris en compte ; corrigée. `actualiser_facteurs.py` **ne réécrit pas** ce champ, il le recopie (testé).
- Vérifié le 10 décembre 2026 dans Edge piloté par programme : axe 4.14 sans violation sur la page et sur tous les autres états ; parcours au clavier (contour de focus partout, tableaux atteignables) ; 320, 360, 768 et 1 280 px sans défilement horizontal ; aucune violation de la politique de sécurité. Captures dans `diagnostic/captures/pro/`.

Faiblesses connues : le texte des tableaux est écrit à la main (le test contrôle que chaque nom y figure, pas que sa description est juste) ; le nombre d'étapes et de caractères est écrit dans la page et contrôlé par le test, pas lu dans le code ; sur téléphone, les tableaux défilent dans leur cadre ; pas d'essai avec un lecteur d'écran.

## Réglages d'affichage et page Accessibilité (10 décembre 2026)

Un **complément de confort** : la bulle ne remplace aucune règle d'accessibilité du code. Sans elle, le site suit déjà l'appareil : taille de texte du navigateur (tout est en rem), `prefers-contrast: more` et `prefers-reduced-motion: reduce` (blocs `@media` de `style.css`). **Aucune page ne dit que le site est « conforme »** (un test le vérifie) : on écrit ce qui a été testé.

- **`frontend/reglages.js`**, chargé dans l'en-tête des quatre pages. Chaque réglage pose une **classe sur `<html>`** ; tout le reste est dans `style.css` (aucun style écrit dans la page, la politique de sécurité de contenu reste `default-src 'self'`). Préférences gardées dans `localStorage` (clé `reglages-affichage`), **jamais envoyées au serveur** ; si le navigateur refuse, elles valent pour la page en cours et le panneau le dit.
- **Réglages** : taille du texte 100, 125, 150, 200 % (`texte-125`…) ; contraste renforcé (`contraste-renforce`) ; espacement du texte aux valeurs du critère WCAG 1.4.12 (`espacement-texte` : interligne 1,5, paragraphes 2, lettres 0,12, mots 0,16) ; liens soulignés (`liens-soulignes`) ; animations réduites (`animations-reduites`, lue aussi par `carte.js` pour Leaflet) ; « Réinitialiser » ; « Masquer la bulle ».
- **Panneau** : boutons radio et cases à cocher étiquetés, annonce de chaque changement (`#reglages-etat`, `role="status"`), ouverture au clavier, Échap ferme et rend le focus à la bulle, focus sur le titre à l'ouverture. Une case dont le réglage est déjà demandé par l'appareil le dit dans sa phrase d'aide.
- **Place de la bulle** (décision prise en codant, **à valider**) : **fixe en bas à droite seulement sur grand écran** (64 rem de large et 25 rem de haut au moins, texte pas trop agrandi), où elle tient dans la marge ou sous la petite carte ; une bande de 72 px est réservée en bas de page et `scroll-padding` garde l'élément actif au-dessus d'elle. **Ailleurs (téléphone, tablette, zoom fort), elle ne flotte pas** : une bulle fixe passait au-dessus des lignes d'options (constaté à 768 et 320 px). Elle est rangée à la fin de la page, après le pied. Bouton de 48 px, nom « Réglages d'affichage » (`aria-label`, pictogramme seul à l'écran).
- **Lien « Réglages d'affichage » du pied de page** (`a[data-reglages]`) : fait revenir une bulle masquée et ouvre le panneau ; sans JavaScript, il mène à `accessibilite.html#bulle`.
- **Texte agrandi et mise en page** : les requêtes `@media` en rem ne suivent pas la taille choisie dans la bulle. `reglages.js` pose donc `etroit-44` et `etroit-64` quand la fenêtre est trop étroite pour le texte agrandi, et les règles « grand écran » de `style.css` sont écrites `html:not(.etroit-44) …` : la page garde alors sa mise en page de téléphone, comme avec le zoom du navigateur. La petite carte demande 72 rem × la taille (et non 64) : à 125 % sur 1 280 px, la colonne du nom devenait trop étroite. Classe `serre` sous 24 rem × la taille (200 % sur téléphone) : marges réduites, tout sur une colonne, mots longs coupés. **Toute nouvelle règle « grand écran » doit porter ce préfixe** (un test le vérifie).
- **Contraste renforcé** : variables de couleur redéfinies, **deux blocs identiques** dans `style.css` (la case et `prefers-contrast`, un test les compare) ; fond blanc, contour autour des cartes, contour forêt sur les boutons vert clair.
- **Impression** : la bulle est cachée et la taille du texte revient à 100 % (la fiche est réglée en points).
- **Page `accessibilite.html`**, liée dans le pied des quatre pages : vérifié, non vérifié, limites connues, rôle de la bulle, mesures. La section « Accessibilité » de la page Méthode n'est plus qu'un renvoi.
- **Corrections faites au passage dans `style.css`**, utiles sans la bulle : un champ ne peut plus élargir la page (`.champs`, `.champ`), un mot trop long est coupé (`overflow-wrap: break-word`), les colonnes prix, durée, CO₂ peuvent rétrécir.
- Tests : `backend/tests/test_reglages.py` (présence sur toutes les pages, rien d'envoyé, stockage protégé, classes connues du style, contrastes **calculés** depuis les couleurs de `style.css`, préfixe des règles « grand écran », aucune page « conforme »).

Vérifié le 10 décembre 2026 dans Edge piloté par programme (captures dans `diagnostic/captures/reglages/`) :

- chaque réglage puis tous ensemble, à 320 et 1 280 px, sur un trajet simple et un voyage à étapes (détails ouverts), Méthode, Professionnels et Accessibilité (90 combinaisons) : pas de défilement horizontal, aucun texte coupé par son cadre, aucune colonne superposée, aucun mot perdu ;
- contrastes mesurés à l'écran avec le contraste renforcé : textes 10:1 au moins ; lettres A 10,3, B 11,7, C 13,7, D 10,6, E 10,6 (4,5 ; 6,9 ; 9,3 ; 6,4 ; 4,8 sans) ; contour des boutons vert clair 12,9:1 (sans : pas de contour, fond à 1,2 ou 1,3:1) ; contour des champs 10,1 (4,4 sans). Mêmes valeurs en simulant le réglage de l'appareil ;
- zoom à 400 % (fenêtre de 320 × 200 px) sur les cinq pages, détail ouvert au clavier ; recherche complète au clavier avec le texte à 200 %, à 1 280 et 320 px ;
- axe 4.14, bulle fermée puis ouverte, sans réglage, avec tous, avec le contraste : aucune violation (30 états) ;
- clavier avec de vraies touches : la bulle est le dernier arrêt, contour visible partout, aucun élément actif sous la bulle ; panneau, Échap, « Masquer », lien du pied ; stockage refusé à l'écriture puis à la lecture : aucune erreur ;
- sur grand écran (1 280, 1 024 px), la bulle ne recouvre ni la petite carte, ni une ligne d'option, ni un bouton, à cinq hauteurs de défilement.

Faiblesses connues : la bulle est le **dernier** élément atteint au clavier ; elle ne flotte pas sur téléphone (il faut aller en bas de page) ; son nom n'est pas écrit à l'écran (pictogramme, `aria-label` et infobulle) ; avec 200 % sur un téléphone, des mots sont coupés en deux ; le fond de la carte et les couleurs des tracés ne changent pas avec le contraste renforcé ; l'animation de zoom de Leaflet est réglée à la création de la carte (un changement du réglage vaut pleinement après rechargement) ; la fiche imprimée garde sa taille de texte ; `prefers-contrast` et `prefers-reduced-motion` n'ont été essayés qu'en les simulant ; le mode « couleurs forcées » de Windows n'a pas été regardé ; aucun essai avec un lecteur d'écran (l'annonce des changements repose sur `role="status"`, non entendue).

## Marche et vélo (chantier 3b, décisions du 9 décembre 2026)

Pour des voyageurs au long cours : randonnée, voyage à vélo sur plusieurs jours. Réglages dans `backend/donnees/disponibilites.json` (`marche_et_velo`), **tous « à valider »**. Fonction : `ors.option_marche_ou_velo`.

- **Source** : OpenRouteService, profils `foot-walking` et `cycling-regular`, même traitement que la voiture (cache de 30 jours, repli sur le barème avec « Précision dégradée », « pas d'itinéraire »). Clés de cache `ors:marche:…` et `ors:velo:…`.
- **Plafonds** à vol d'oiseau entre les deux villes : **100 km pour la marche** (d'abord 300, ramené à 100 le 9 décembre 2026), **1 500 km pour le vélo**. Au-delà, la source n'est pas interrogée et le mode est annoncé absent, avec le plafond. Conséquence : ni Paris–Lyon (393 km) ni Lyon–Turin (233 km) ne sont proposés à pied.
- **Durée** : le temps d'effort d'OpenRouteService (`duree_min`), traduit aussi en jours d'étape quand il dépasse une journée d'effort (**6 h par jour à pied, 5 h à vélo**) : jours = temps d'effort ÷ heures par jour, arrondi. Ni les pauses, ni les nuits, ni le dénivelé ne sont comptés.
- **CO₂** : facteurs Impact CO2, marche (identifiant 30) et vélo mécanique (identifiant 7), récupérés par `actualiser_facteurs.py` : **0 g** avec nos options (0,17 g pour le vélo si l'on comptait la construction). Niveau A, libellé « aucune émission à l'usage ».
- **Prix** : gratuit (`bareme_prix.json`, 0 € par km, source « Aucun billet ni carburant à payer »). Remarques : « Gratuit avec votre propre vélo… » pour le vélo, « Trajet de plusieurs jours : prix hors hébergement et repas. » à partir de 2 jours d'étape.
- **Ferry** : OpenRouteService fait prendre le ferry aux piétons et aux cyclistes (Marseille–Ajaccio « à pied » : 348 km dont 343 de ferry). La part de ferry est lue dans la réponse (`extra_info: ["waytype"]`, valeur 9). Au-delà de **10 % de la distance**, le mode n'est pas proposé (Paris–Londres à vélo : 27 %) ; en dessous, l'option porte une remarque. Seuil choisi sans mesure.
- **Barème de repli** (`bareme.json`) : marche × 1,25 à 5 km/h, vélo × 1,4 à 17 km/h, calés sur trois itinéraires mesurés (Paris–Versailles, Paris–Lyon, Paris–Barcelone).
- **Appels ajoutés** : au plus 2 itinéraires par segment (marche et vélo sous 100 km, vélo seul jusqu'à 1 500 km, aucun au-delà). Avec la voiture et les 2 accès aux aéroports (au-dessus de 300 km seulement), un segment demande **au plus 4 itinéraires**, un voyage de 6 segments au plus 24, sous la limite par minute.
- **Pictogrammes** : dessinés pour le projet, dans `modes.json`, vérifiés à l'écran dans Edge.

Faiblesses connues :

- les plafonds et les heures par jour sont des conventions, pas des mesures ; le site ne sait rien du relief, de la saison ni de l'état des chemins ;
- le dénivelé : la documentation d'OpenRouteService n'a pas été lue sur ce point, on ne sait pas si ses durées à vélo en tiennent compte ;
- Paris–Barcelone à vélo ressort à 1 310 km (détour de 1,58), bien plus que la route : l'itinéraire n'a pas été examiné ;
- la durée totale d'un voyage additionne des heures d'effort et des heures de train : elle ne dit pas combien de jours dure le voyage ;
- gratuits et à 0 kg, ces deux modes prennent « le moins émetteur » et « le moins cher » partout où ils existent, et portent tous deux les badges « Le moins émetteur » et « Le moins cher » (égalité exacte ; « Le plus rapide » reste réservé à une option strictement meilleure) quand ils sont à égalité ;
- un petit ferry (moins de 10 %) reste compté dans le temps d'effort, sans CO₂ ni prix ;
- la limite par minute est un compteur en mémoire : il repart de zéro au redémarrage et ne voit pas les autres serveurs ;
- la voiture, elle, garde son défaut de ferry (aucun contrôle de la part de ferry).

## Où en est le projet (9 décembre 2026)

Les étapes 1 à 8 de `PLAN_SUITE.md` sont faites, ainsi qu'une étape 8 bis de corrections (menu de villes et choix entre homonymes, durée de vie du cache pour les réponses « rien trouvé », serveur qui ne se bloque plus) , **l'étape 10** (méthode de l'avion) , **l'étape 11** (repères de lecture du CO₂, sauf le budget carbone annuel, en attente de la valeur de l'équipe), **l'étape 12** (voyage en plusieurs segments, vérifié sur Paris → Barcelone → Madrid) **l'étape 13** (robustesse, douze trajets de référence, tri des options par CO₂, durée ou prix ; faite le 9 décembre 2026) et **l'étape 14** (accessibilité et page « Méthode et limites » ; faite le 9 décembre 2026, sauf les essais avec un lecteur d'écran). **L'étape 15 (mise en ligne) est préparée mais pas terminée** : le site n'est pas en ligne, l'hébergeur reste à choisir par l'équipe (détail ci-dessous). **L'étape 9 est faite en version allégée** : un script récupère les facteurs sur l'API Impact CO2 et réécrit le fichier JSON ; le site continue de lire ce fichier (pas d'adaptateur `impact_co2.py`, pas d'appel à l'API pendant une recherche).

**Chantier 1 (fiabilité des disponibilités), fait le 9 décembre 2026** : train et car (journée entière, horizon des horaires, second avis de la grille SNCF), avion de ville à ville, quatre modes interrogés en même temps (Paris–Lyon, cache vide : environ 5 s au lieu de 7 à 8 s), contrôles de `valider_sources.py`, dix-huit trajets de référence.

**Chantier 3 (nouveaux modes), fait le 9 décembre 2026** : liste centrale des modes (3a), puis marche et vélo (3b).

**Chantier 2 (carte interactive), 2a et 2b faites le 9 décembre 2026** : fond de carte, tracés de chaque option, carte du voyage avec Leaflet hébergé sur le site, distance du train et du car mesurée sur le tracé, cache refait (voir « Carte interactive » et « Cache »). La 2c attend l'accord de l'utilisateur.

**Fiche de voyage et nombre de voyageurs (étapes A et B), faites le 10 décembre 2026** : lien partageable, écart avec le voyage le plus émetteur, fiche imprimable, calcul pour un groupe de 1 à 9 voyageurs (voir les deux sections de ce nom). **Étape C faite le 10 décembre 2026** : page « Pour les professionnels » (`frontend/pro.html`).

Ce qui fonctionne : recherche d'un trajet, six modes (la marche et le vélo sous leur plafond), prix, durée, kg de CO₂e, niveau A–E, source de chaque valeur, page « Méthode et limites ».

Ce qui manque par rapport aux « Must have » du portfolio :

- la part d'un budget carbone annuel : le code est prêt, il manque la valeur et sa source (`budget_carbone.json`) ;
- la conformité WCAG 2.2 AA **ne peut pas encore être déclarée** : l'audit automatique et le parcours au clavier sont passés (étape 14, détail ci-dessous), mais aucun essai avec un lecteur d'écran ni avec des personnes concernées n'a été fait.

Accessibilité, état au 9 décembre 2026 (étape 14) :

- audit refait le 9 décembre 2026 avec la carte du voyage et les six modes : aucune erreur (détail dans « Carte interactive ») ;
- audit automatique avec axe 4.14 sur sept états (accueil, formulaire en erreur, question entre homonymes, ville introuvable, résultats d'un trajet, résultats d'un voyage, page Méthode) : **aucune erreur**. Un seul défaut trouvé et corrigé : pas de titre de niveau 1 quand les résultats s'affichent. Depuis, le trajet est le `h1`, les blocs des `h2`, les cartes des `h3` ;
- parcours complet au clavier, avec de vraies touches dans Edge piloté par programme : recherche, choix entre homonymes, tri, ajout d'une étape, choix d'un mode par segment, page Méthode. Contour de focus visible partout ;
- contrastes mesurés : textes ≥ 4,5:1 (le plus faible : lettre A sur son vert, 4,54), contour des champs 4,4:1, contour de focus ≥ 4,5:1 ;
- pas de défilement horizontal à 320 px de large ; cases à cocher et boutons radio de 24 px ;
- **non vérifié** : lecteur d'écran (NVDA, VoiceOver, TalkBack), autres navigateurs qu'Edge, vrai téléphone, agrandissement du texte seul et espacements ;
- limites connues : le menu de villes est un `<datalist>` du navigateur, inégalement restitué par les lecteurs d'écran (jamais obligatoire) ; les boutons lime se détachent peu du fond (1,3:1), c'est leur texte qui les signale ;
- axe n'est pas dans le dépôt (aucune dépendance). Pour refaire un audit sans rien installer : outils de développement d'Edge ou de Chrome (F12), onglet « Lighthouse », catégorie « Accessibilité », sur l'accueil, une page de résultats et la page Méthode ;
- depuis le 10 décembre 2026, ce bilan est sur la page « Accessibilité » (`accessibilite.html`, voir « Réglages d'affichage et page Accessibilité ») ; la page « Méthode et limites » y renvoie et garde les trajets de contrôle et la date de chaque donnée.

Mise en ligne, état au 9 décembre 2026 (étape 15) :

- fait : le serveur lit `HOTE` et `PORT` dans l'environnement (par défaut 127.0.0.1:8000, fermé à Internet) ; clés lues dans l'environnement ; journal du serveur **sans adresse IP** ; en-têtes de sécurité (`Content-Security-Policy: default-src 'self'`, donc aucun script ni style écrit dans les pages HTML) ; connexion muette fermée après 30 s ; noms de ville limités à 100 caractères ; `README.md` (installation, lancement, tests, déploiement, vie privée) ;
- **à décider par l'équipe : l'hébergeur.** Trois propositions dans `README.md` (Render, Koyeb, alwaysdata), conditions relevées le 9 décembre 2026 sur des sites tiers, à vérifier à l'inscription ;
- reste à faire après ce choix : procédure exacte dans `README.md`, clés saisies chez l'hébergeur, vérification sur ordinateur et téléphone, relevé de ce que l'hébergeur garde dans ses journaux (contenu, durée, pays) pour `README.md` et le portfolio ;
- avant d'ouvrir au public : retirer le PDF du portfolio du dépôt s'il devient public ; rien ne protège les quotas d'OpenRouteService contre un abus.

Défauts connus, non corrigés :

- un train et un bus peuvent être proposés là où il n'en existe pas quand Transitous est en panne (le barème ne sait pas si un trajet existe) ; depuis l'étape 13, l'option le dit ;
- la position d'une ville peut changer le résultat de Transitous. Le cas de Madrid (deux points à 3 km, l'un sans train ni car) est réglé depuis que le site laisse 45 min pour rejoindre la gare, et il est dans les trajets de référence ; les durées diffèrent encore (train 3 h 29 contre 3 h 59). D'autres villes n'ont pas été vérifiées ;
- OpenRouteService fait prendre le ferry à la voiture (Marseille–Ajaccio : 745 km, 13 h 50) : le CO₂ est alors calculé comme si toute la distance était roulée ;
- **le site ne sait ni si un vol existe, ni de quel aéroport il part** : l'avion est proposé de ville à ville (voir « Avion de ville à ville » plus haut). Il peut être proposé entre deux villes qu'aucun vol ne relie (La Rochelle–Dunkerque) ; l'option le signale et donne un lien Google Flights ;
- le trajet vers et depuis l'aéroport est une estimation : temps en voiture d'OpenRouteService jusqu'à l'aéroport de la paire de calcul, sans embouteillage ; forfait de 45 min (« à valider ») si la source ne trouve pas de route (cas de l'aéroport d'Istanbul) ;
- le facteur du train est celui du TGV français, appliqué partout ;
- les modes d'un segment sont interrogés en même temps ; la limite par minute d'OpenRouteService est protégée par un compteur (voir plus haut), mais pas son quota du jour (2 000 itinéraires), ni les quotas des autres sources ;
- aucun test du JavaScript de l'interface ;
- la liste des jours fériés (`disponibilites.json`) a été écrite de mémoire : à relire par l'équipe ;
- le classement « grand » ou « moyen » d'OurAirports est discutable (Figari est « grand », Ajaccio « moyen ») ;
- Paris–Brest en car : Transitous retient un car qui arrive à Quimper (constaté le 9 décembre 2026, cause non cherchée) ;
- marche et vélo : faiblesses listées dans « Marche et vélo » ci-dessous ;
- carte du voyage : faiblesses listées dans « Carte interactive » ;
- quand les sources ne répondent pas, un trajet transocéanique peut se voir proposer train, car et voiture par barème (vu une fois sur Tokyo–Los Angeles le 9 décembre 2026 pendant les essais, cause non cherchée, non reproduit).

## Secrets

- Les clés sont dans `.env` à la racine, **jamais dans le code ni dans Git**. Chez un hébergeur, elles sont dans ses variables d'environnement (mêmes noms) : `serveur.lire_env` lit les deux, l'environnement l'emporte.
- Variables attendues : `TIM_API_Key`, `ORS_API_Key`, `IMPACT_API_Key`, `TRANSITOUS_CONTACT` (une adresse de contact de l'équipe, envoyée à Transitous dans le User-Agent).
- `.gitignore` est un **fichier** à la racine qui contient au minimum `.env`.
- Ne jamais afficher, journaliser ou committer le contenu de `.env`.

## Structure du projet

```
backend/
  moteur_co2.py        # calcul local : distance × facteur, niveau A–E, incertitude
  modes.py             # liste centrale des modes (lit donnees/modes.json), envoyée aux pages
  modeles.py           # Option (format commun) ; forme d'un voyage et d'un segment
  geometrie.py         # tracés de la carte : décodage des polylignes, simplification, arc de l'avion
  comparateur.py       # pour chaque segment d'un voyage, assemble une option par mode actif ; villes homonymes
  reperes.py           # repères de lecture du CO2 : libellés, classement, phrase de comparaison, budget
  voyage.py            # voyage en plusieurs segments : totaux, attente, raccourcis, voyage sélectionné et phrase d'écart
  groupe.py            # nombre de voyageurs : valeurs du groupe, voiture comptée par véhicule
  serveur.py           # serveur web (local ou hébergé) : /comparer, /lieux, /reference et les fichiers du site
  adaptateurs/
    commun.py          # appel HTTP, cache, repli, barèmes, fabrication d'une Option
    ors.py             # OpenRouteService : villes ; distance et durée en voiture, à pied et à vélo ; limite par minute
    tim.py             # option avion ; Travel Impact Model pour la valeur indicative
    transitous.py      # Transitous : durée en train et en bus
    sncf.py            # fichier des tarifs SNCF
    aeroports.py       # fichier OurAirports : aéroports proches d'une ville
  donnees/             # modes.json (liste centrale des modes), methode.json (choix de méthode de l'équipe), facteurs_emission.json,
                       # niveaux_co2.json, budget_carbone.json, bareme.json, bareme_prix.json,
                       # trajets_reference.json, tarifs_sncf.csv, aeroports.csv,
                       # carte.json (réglages des tracés et du fond de carte, « à valider »),
                       # disponibilites.json (réglages de Transitous, de l'avion, de la marche et du vélo, limite par minute
                       # d'OpenRouteService, tous « à valider »)
  cache/               # réponses des sources (ignoré par Git)
  tests/               # un fichier de tests par module, sources toujours simulées ; conftest.py coupe la limite par minute ;
                       # test_marche_velo.py tourne avec les six modes, les tests plus anciens avec les quatre premiers
frontend/
  index.html, app.js   # recherche et comparaison, lien partageable, fiche imprimable
  carte.js             # carte du voyage (Leaflet chargé à la demande), liste des segments, légende
  leaflet/             # Leaflet 1.9.4 (BSD 2 clauses) : leaflet.js, leaflet.css, LICENSE
  methode.html, methode.js  # page « Méthode et limites », tableaux lus dans /reference
  pro.html, pro.js     # page « Pour les professionnels » : usages, conditions, description de /comparer
  accessibilite.html   # page « Accessibilité » : ce qui a été testé, ce qui ne l'a pas été, limites, rôle de la bulle
  reglages.js          # bulle « Réglages d'affichage », chargée dans l'en-tête de toutes les pages
  style.css, polices/  # styles de la DA, police Manrope (licence OFL)
  donnees/fond_de_carte.json  # contours des pays (Natural Earth, domaine public), chargé quand la carte est dépliée
scripts/
  valider_sources.py   # contrôle en réel Travel Impact Model, OpenRouteService (voiture, marche, vélo, distance maximale), Impact CO2 et l'horizon de Transitous
  actualiser_facteurs.py  # récupère les facteurs sur l'API Impact CO2 et réécrit le fichier JSON
  relever_trajets_reference.py  # relève en réel les dix-neuf trajets de référence et réécrit le fichier JSON
  preparer_aeroports.py  # réduit airports.csv d'OurAirports et y ajoute la longueur de piste (runways.csv)
  preparer_fond_de_carte.py  # réduit les pays de Natural Earth en fond de carte léger (frontend/donnees/fond_de_carte.json)
HYPOTHESES.md          # document interne : toutes les conventions du projet, leur origine, sourcées ou non
DA/                    # direction artistique (PDF)
```

## Commandes utiles

```
python -m pytest backend/tests -q     # tous les tests, sans Internet
python scripts/valider_sources.py     # vérifie les sources en réel
python scripts/actualiser_facteurs.py # rafraîchit les facteurs ADEME (--essai : sans écrire)
python scripts/relever_trajets_reference.py # refait les valeurs de référence (--essai : sans écrire)
python -m backend.serveur             # site sur http://localhost:8000/
```

## Tâches

Les quatre premières tâches (structure, moteur, validation des sources, écran de comparaison) sont faites. La suite est dans `PLAN_SUITE.md` : étape restante : la fin de la 15 (choix de l'hébergeur, puis mise en ligne), **une étape à la fois**. Critère de fin de l'étape 11 encore à vérifier par l'équipe : une personne extérieure classe correctement les quatre options en regardant l'écran.

## Façon de travailler

- Répondre et commenter le code en français.
- Expliquer simplement : une partie de l'équipe débute en développement.
- Rester au plus simple : pas de dépendance ni d'abstraction qui ne sert pas le premier incrément.
- Signaler toute valeur estimée ou non vérifiée plutôt que de la présenter comme sûre.
