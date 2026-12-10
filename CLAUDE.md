# Ecotravel — comparateur d'itinéraires (PFE ECE, PFE27-P-3523)

Ce fichier donne à Claude Code le contexte du projet. Il est lu automatiquement à chaque session. Il décrit le site **tel qu'il est**.

Documents voisins :

- `README.md` : installation, lancement, tests, mise en ligne, vie privée ;
- `HYPOTHESES.md` : toutes les conventions du projet (valeur, fichier, origine, sourcée ou non, ce qu'il faudrait pour la sourcer). **Toute nouvelle convention doit y être ajoutée** ;
- `docs/historique/` : anciens bilans et ancien plan d'étapes, datés, **à ne pas modifier** ;
- `docs/DA/` : direction artistique (trois PDF et la maquette `maquette_resultats_bureau.png`).

## Le projet

Site web qui aide un voyageur à arbitrer entre **prix, durée et empreinte carbone** quand il construit son itinéraire. L'enjeu n'est pas seulement d'afficher des kg de CO₂, mais de les rendre **compréhensibles** (repères de lecture) et **comparables côte à côte**.

- Équipe de cinq étudiants, livraison en décembre 2026, budget nul.
- Cible : voyageurs réguliers, longs voyages en plusieurs étapes, conscience écologique déjà présente.
- Pas de compte utilisateur, pas de donnée personnelle, pas de réservation.

## Décisions

- **Nom du site : Ecotravel** (titres, logo, pieds de page, fiche imprimable, User-Agent envoyé à Transitous).
- **Backend : Python, bibliothèque standard uniquement**, y compris le serveur web (`http.server`). `pytest` sert seulement à lancer les tests. Rôle du backend : garder les clés d'API, calculer le CO₂, ramener toutes les sources à un format commun.
- **Front : HTML, CSS, JavaScript sans framework**, responsive, visant **WCAG 2.2 niveau AA** (la couleur n'est jamais le seul porteur d'information, contrastes 4,5:1, champs étiquetés, navigation clavier).
- **Six modes** : train, car (identifiant `bus`), voiture, avion, vélo, marche. Le bateau est abandonné.
- **Modèle multi-segments** (Voyage → Segments → Options) : jusqu'à 5 étapes entre le départ et l'arrivée, soit 6 segments. `Option` est une classe ; le voyage et ses segments sont les dictionnaires renvoyés par `comparateur.comparer_voyage` (décrits dans `modeles.py`).
- **Liste centrale des modes** : `backend/donnees/modes.json` (identifiant, nom, article, ordre d'affichage, actif ou non, précision sur la durée, pictogramme, dessin du trait sur la carte), lue par `backend/modes.py` et envoyée aux pages dans `/comparer` et `/reference` (clé `modes`). Ni le front, ni les scripts, ni les pages n'ont de liste à eux. Un mode actif doit aussi avoir un facteur d'émission, un barème de prix et une fonction de recherche dans `comparateur.py` : sinon le serveur refuse de comparer et dit ce qui manque.
- **Toutes les valeurs réglables sont dans `backend/donnees/` (JSON), jamais dans le code.**
- **Décisions de l'équipe du 10 décembre 2026** : traînées de condensation de l'avion comptées ; 5 places par voiture, conducteur compris ; budget carbone annuel non fourni (repère désactivé, le site n'en parle pas) ; toutes les autres valeurs de configuration adoptées telles quelles comme **conventions du projet**. Adoptée ne veut pas dire vérifiée : voir `HYPOTHESES.md`.
- **Interface d'après la direction artistique** (`docs/DA/`) : une ligne par option, police Manrope hébergée sur le site. Non repris de la maquette : le sélecteur « FR · € », le tri « Meilleur équilibre », la part du budget carbone, les horaires précis de vol, le lien « À propos ».
- **Construire le voyage sur la carte** (cliquer la carte pour ajouter des étapes) : pas fait. **Ne pas commencer sans l'accord de l'utilisateur.**
- Pas faits non plus : filtres, pondération des critères, prix réels.

## Textes du site

- **Aucune mention de statut ni d'avancement du projet** dans ce que le site sert. Une valeur estimée est dite « estimation » ou « indicatif » ; une règle est énoncée simplement (« le site ne propose pas la marche au-delà de 100 km. »).
- **Interdits, contrôlés par `backend/tests/test_textes.py`** dans les pages, les scripts, `/reference` et une réponse de `/comparer` : « à valider », « provisoire », « non vérifié » (seule exception : « Vol direct non vérifié », information au voyageur), « à trancher », « à fournir », « à décider », « [NOM] », et « validé », « certifié », « officiel », « conforme ». Conséquence : un texte de configuration ne peut pas employer ces mots, même dans un autre sens.
- **Tout texte affiché sur une option est calculé**, aucune phrase n'est écrite à la main.
- Les sources par barème s'écrivent « Barème (estimation)… » : le front reconnaît une valeur estimée au mot « Barème » ou « repli » (`estEstimee` dans `app.js`).
- **Valeurs nulles** : un prix de 0 à 0 s'affiche « Gratuit », 0 kg s'affiche « Aucune émission à l'usage », sans fourchette ; le libellé du niveau A devient alors « aucune émission à l'usage » (`libelle_sans_emission` dans `niveaux_co2.json`), y compris pour le total d'un voyage ; la phrase de comparaison d'une option à 0 kg est « N'émet pas de CO₂ à l'usage. » et les autres options se comparent entre elles. Une valeur entre 0 et 0,05 kg s'écrit « moins de 0,1 kg », jamais « 0 kg ».
- **Fichiers de configuration** : `statut: "convention du projet"` et `decision: "2026-12-10"` ; chaque facteur d'émission porte `statut: "donnée de source"` et un champ `notes` ; les barèmes ont `explication` et `limites`.

## Format commun d'une option

Chaque option de transport, quelle que soit sa source, contient :

| Champ | Contenu |
|---|---|
| mode | identifiant d'un mode de `modes.json` : avion, train, bus, voiture, velo, marche |
| distance_km | distance du segment |
| duree_min | durée estimée |
| prix_min, prix_max | fourchette en euros, jamais une valeur unique si le prix est indicatif |
| type_prix | `reel` ou `indicatif` ; vaut toujours `indicatif` (aucune source de prix réel) |
| co2_kg | émissions totales par passager (en voiture à plusieurs : la part d'un voyageur) |
| intensite_g_pkm | g CO₂e par passager·km |
| niveau | lettre A à E déduite de l'intensité |
| incertitude | fourchette autour du CO₂ |
| source | origine de chaque valeur (API, fichier, barème) : un texte par valeur, sous les clés `distance`, `duree`, `prix`, `co2` |
| co2_indicatif | seconde estimation du CO₂ par une autre méthode, avec sa source ; affichée pour information, **ne sert ni au niveau, ni au classement, ni aux totaux** (vide s'il n'y en a pas) |
| remarques | mises en garde à afficher sur l'option (par exemple : vol direct non vérifié ; « Horaires pas encore publiés » ; « Précision dégradée : … » quand une source est en panne et que le barème la remplace) |
| trajet | train et car : gares de départ et d'arrivée, correspondances, heure du trajet retenu, jour dont les horaires ont servi, `longueur_mode_km` (longueur du tracé en train ou en car) et `longueur_trace_km` (tout l'itinéraire, marche comprise) (vide sinon) |
| aeroports | avion : aéroports possibles de chaque ville (`depart`, `arrivee`), `paire_de_calcul`, `avec_estimation` (vide sinon) |
| verification | avion : lien Google Flights de ville à ville (`nom`, `url`) |
| reperes | repères de lecture du CO₂, ajoutés par `backend/reperes.py` quand les options d'un trajet sont réunies : `niveau_libelle`, `rang_co2` et `classement`, `comparaison` (phrase calculée), `part_budget_pct` (vide : le budget n'est pas fourni) |
| effort | marche et vélo : temps d'effort traduit en jours d'étape (`jours`, `heures_par_jour`, `texte` : « 98 h de marche, soit environ 16 jours à 6 h par jour ») ; `jours` et `texte` vides si le trajet tient dans une journée d'effort ; vide pour les autres modes |
| trace | tracé du segment pour la carte : `points` (liste de `[longitude, latitude]`, allégée), `nature` (`itineraire`, `arc` pour l'avion, `ligne_droite` en repli), `approximatif` (vrai pour une ligne droite), `source`. **Jamais vide** : sans tracé d'une source, ligne droite entre les deux villes. Ne sert à aucun calcul |
| groupe | valeurs pour tout le groupe de voyageurs (`backend/groupe.py`) : `voyageurs`, `vehicules` (voiture seulement), `places_par_vehicule`, `prix_min`, `prix_max`, `co2_kg`, `incertitude`, `co2_indicatif_kg`. **Tous les autres champs restent des valeurs par personne.** Avec un seul voyageur, `groupe` répète les valeurs de l'option |
| positions | points utiles à la carte : gares ou arrêts de départ et d'arrivée (train, car), aéroports de la paire de calcul (avion) ; chacun avec `role`, `sorte`, `nom`, `lon`, `lat` (vide sinon) |

Le prix, la durée et le CO₂ s'additionnent d'un segment à l'autre.

## Voyage en plusieurs segments (`backend/voyage.py`)

- L'utilisateur choisit un mode par segment ; le total additionne prix, durée et CO₂ des modes choisis.
- La durée ajoute une attente entre deux segments : `voyage.attente_entre_segments_min` dans `bareme.json`, 60 min, convention du projet sans source.
- Le niveau A–E du voyage vient de l'intensité moyenne (CO₂ total ÷ distance totale).
- Trois raccourcis (« le moins émetteur », « le plus rapide », « le moins cher ») prennent la meilleure option de chaque segment ; « le moins cher » compare le milieu des fourchettes de prix (convention du projet).
- Une seule date pour tout le voyage.
- Un segment à pied ou à vélo compte pour son **temps d'effort** (la seule durée mesurée ; aucun mode ne compte les nuits), dans le total comme pour « le plus rapide » ; le total donne à part `jours_d_etape` et l'écran rappelle que la durée totale n'est pas un nombre de jours de voyage.
- La marche et le vélo, gratuits et à 0 kg, gagnent toujours « le moins émetteur » et « le moins cher » là où ils sont proposés.
- Route : `/comparer?depart=Paris&etape1=Barcelone&arrivee=Madrid&date=…` (étapes `etape1` à `etape5`, chacune avec son `_point` facultatif ; `mode1` à `mode6` et `voyageurs`, facultatifs). La réponse contient toujours `etapes`, `segments`, `raccourcis`, `plus_emetteur`, `selection`, `voyageurs` et `places_par_vehicule`, même pour un trajet simple.
- Les segments sont calculés trois à la fois (fils d'exécution), les modes d'un segment en même temps ; toutes les réponses passent par le cache.
- Tri des options par CO₂, durée ou prix dans `app.js` (le tri par prix compare le milieu des fourchettes).

## Calcul et lecture du CO₂

- Formule unique pour tous les modes : **distance × facteur d'émission ADEME**.
- **Facteurs** (`backend/donnees/facteurs_emission.json`) : récupérés sur l'API Impact CO2 par `scripts/actualiser_facteurs.py`, qui réécrit le fichier avec la date de récupération et recopie les champs `notes`. **Le site lit toujours ce fichier, jamais l'API.** La date s'affiche dans le détail de chaque option et sur la page Méthode. Ce sont des données de source ; personne ne les a comparées à la Base Empreinte elle-même. **Ne jamais inventer de facteur.**
- Trains distingués par l'API (g/passager·km, relevé du 24 novembre 2026) : TGV 2,3 ; Intercités 5,8 ; RER ou Transilien 6,6 ; TER 22,9. Le site applique le TGV à tous les trains (convention du projet).
- Options ADEME, les mêmes pour tous les modes (`methode.json`, `options_ademe`) : **fabrication des véhicules non comptée** ; **traînées de condensation de l'avion comptées** ; une personne par voiture ; TGV pour le train.
- **Traînées** : le facteur ADEME de l'avion = carburant + traînées (224,2 g/km sur un vol court, dont 101 g de traînées, soit 45 %). C'est le réglage par défaut d'Impact CO2. Passer `trainees_de_condensation` à `false` les retirerait (Paris–Bangkok : 1 677 kg → 921 kg) ; il faudrait alors refaire `trajets_reference.json`. Le portfolio annonçait les exclure : il est à corriger.
- **Niveaux** (g CO₂e/passager·km, `niveaux_co2.json`) : A < 10, B 10–50, C 50–120, D 120–200, E > 200, avec un libellé en mots (très faible, faible, moyen, élevé, très élevé). Une valeur pile sur un seuil passe au niveau le plus émetteur (200 donne E). Convention du projet, sans source.
- **Repères de lecture** sur chaque option (`backend/reperes.py`) : lettre et libellé du niveau, petite échelle A–E, phrase de comparaison, classement de la moins à la plus émettrice, fourchette d'incertitude.
- **Phrase de comparaison** : chaque option est comparée à la plus émettrice du trajet, la plus émettrice à la moins émettrice. « N fois moins » à partir du double, un pourcentage en dessous, « à peu près autant » sous 5 % d'écart.
- **Budget carbone annuel : non fourni.** Le code est prêt (`budget_carbone.json`, `valeur_kg_par_an` et `source`) ; tant que l'un des deux manque, rien ne s'affiche et la ligne de la page Méthode reste cachée. Ne pas inventer la valeur : la maquette suppose 2 000 kg, sans source.
- Les barèmes (`bareme.json`, `bareme_prix.json`) sont des conventions du projet, calées sur très peu de trajets, souvent le seul Paris–Lyon.

### Méthode de l'avion

**Le CO₂ de l'avion est calculé avec les facteurs ADEME, comme les autres modes** (décision de l'équipe du 24 novembre 2026). La valeur du Travel Impact Model reste affichée à titre indicatif, avec sa source, mais ne sert ni au niveau ni au classement. Le choix est dans `methode.json` (`co2_avion.methode` : `ademe` ou `tim`), pas dans le code.

Raison : une comparaison homogène. Avec le Travel Impact Model pour le seul avion, l'avion ressortait deux à trois fois plus bas, et parfois sous la voiture (Paris–Barcelone : 85 kg en avion contre 115 kg en voiture).

| Vol (relevé du 24 novembre 2026, depuis Orly) | Calcul ADEME (retenu) | Travel Impact Model (indicatif) |
|---|---|---|
| Paris–Lyon, 392 km | 88 kg, niveau E | 62 kg |
| Paris–Barcelone, 827 km | 185 kg, niveau E | 85 kg |
| Paris–Bangkok, 9 441 km | 1 677 kg, niveau D | 665 kg |

Aujourd'hui la paire de calcul part de Roissy (Paris–Lyon : 412 km, 92 kg) et le Travel Impact Model a changé de version (Paris–Lyon : 73 kg le 9 décembre 2026).

Pourquoi Google Flights affiche moins : les traînées (comptées par l'ADEME, pas par le Travel Impact Model) ; un facteur moyen par longueur de vol contre les avions, sièges, remplissage et fret de chaque ligne ; une valeur « typique » unique pour les vols directs et avec escale. La page Méthode l'explique.

## Sources de données

| Besoin | Source | Fichier ou adaptateur |
|---|---|---|
| CO₂ tous modes | Facteurs Impact CO2 (ADEME) embarqués en JSON | `facteurs_emission.json`, rafraîchi à la main (clé `IMPACT_API_Key`). L'API accepte n'importe quelle clé sans le dire : une réponse correcte ne prouve pas que la clé est valide |
| CO₂ indicatif des vols | Travel Impact Model (Google) | `adaptateurs/tim.py`, clé `TIM_API_Key` |
| Villes ; distance et durée en voiture, à pied, à vélo | OpenRouteService | `adaptateurs/ors.py`, profils `driving-car`, `foot-walking`, `cycling-regular`, clé `ORS_API_Key` |
| Durée et distance en train et en car | Transitous (API MOTIS) | `adaptateurs/transitous.py` ; contact `TRANSITOUS_CONTACT` envoyé dans le User-Agent, sans lui la source n'est pas interrogée |
| Prix train France | Jeu SNCF « Tarifs TGV INOUI et OUIGO » (ODbL) | `donnees/tarifs_sncf.csv` (version du 17 mars 2026), `adaptateurs/sncf.py` |
| Aéroports (position, IATA, longueur de piste) | OurAirports (domaine public) | `donnees/aeroports.csv`, 3 244 aéroports (fichiers du 9 décembre 2026), `adaptateurs/aeroports.py` |
| Prix car, voiture, avion, train hors grille | Barème du projet | `donnees/bareme_prix.json` |
| Durée de l'avion | Estimation : distance ÷ vitesse + temps d'aéroport | `donnees/bareme.json` |
| Fond de carte | Natural Earth (domaine public) | `frontend/donnees/fond_de_carte.json` |

Écartés : Google Routes (payant), Amadeus Self-Service (fermé en juillet 2026), Travelpayouts (non branché), extraction automatique de Kayak ou Google Flights.

Ce qui reste une estimation même quand toutes les sources répondent : tous les prix, la durée de l'avion.

### Travel Impact Model

- Service : `https://travelimpactmodel.googleapis.com`, clé passée en `?key=`.
- Méthode utilisée : `POST /v1/flights:computeTypicalFlightEmissions`, corps `{"markets": [{"origin": "CDG", "destination": "BKK"}]}` (jusqu'à 1 000 paires), réponse dans `typicalFlightEmissions[0].emissionsGramsPerPax.economy`. `computeFlightEmissions` exige un vol précis : pas adapté sans horaires de vols.
- Un trajet inconnu revient sans émissions (ce n'est pas une erreur).
- La valeur « typique » couvre les vols **directs et avec escale**, et les aéroports voisins à moins de 150 km : **une réponse ne prouve pas qu'un vol direct existe**. L'option avion porte donc toujours une remarque de doute.
- **Une absence d'estimation ne prouve pas l'absence de vol** (constat du 9 décembre 2026 : rien pour CDG–BES alors que Google Flights affichait un vol direct). Le Travel Impact Model ne sert donc pas à décider si l'avion est proposé.
- Elle ne compte pas les traînées de condensation.
- Les valeurs changent dans le temps (ORY–DMK : 665 puis 768 kg avec la version 4 du modèle). `valider_sources.py` vérifie seulement que la source répond et que la valeur est plausible (entre 40 et 300 g par passager·km, bornes dans `trajets_reference.json`). Une valeur est gardée 7 jours en cache.

### OpenRouteService

- **Adresse : `https://api.heigit.org`** (`/pelias/v1/search` et `/pelias/v1/autocomplete` pour les villes, `/openrouteservice/v2/directions/<profil>` pour les itinéraires). L'ancienne adresse `api.openrouteservice.org` est fermée (« 410 Gone »).
- Plan gratuit : 2 000 itinéraires et 3 000 géocodages par jour (en-têtes relevés le 8 décembre 2026).
- **Limite par minute** : non documentée ; refus 429 constaté après environ 45 itinéraires en une minute. Le serveur compte ses demandes sur 60 secondes et s'arrête à 40, dont 10 réservées à la voiture et aux accès aux aéroports : la marche et le vélo s'arrêtent à 30 (`disponibilites.json`, `openrouteservice`). Une demande non envoyée est traitée comme un quota atteint (cache ancien, sinon barème, et l'option le dit). Le compteur est en mémoire : il ne protège ni le quota du jour, ni plusieurs serveurs à la fois.
- **Distance maximale d'un itinéraire : 6 000 km, tous profils** (documentation, page « hosted-api-restrictions », et constaté le 9 décembre 2026). La limite porte sur une distance approchée, pas sur la longueur réelle.
- Coordonnées dans l'ordre `[longitude, latitude]`.
- Codes d'erreur 2004 (plus de 6 000 km), 2009 (aucune route) et 2010 (point loin de toute route) : « pas d'itinéraire », pas une panne ; aucune option n'est proposée pour ce mode.
- **Géocodage** : on demande 10 villes (`layers=locality`, `lang=fr`). Presque toutes les grandes villes ont des homonymes et le premier résultat n'est pas toujours le bon (« Brest » donnait la Biélorussie). **Le site ne garde jamais le premier résultat en silence** :
  - pendant la frappe, à partir de 3 lettres, un menu propose des villes avec leur région et leur pays (route `/lieux`, méthode `autocomplete`) ;
  - si l'utilisateur tape un nom sans choisir dans le menu et que ce nom désigne plusieurs villes, le site pose la question avant de comparer ;
  - la ville choisie repart avec son nom complet et sa position (`depart_point`, `arrivee_point` au format « longitude,latitude »), ce qui évite un nouveau géocodage.
- L'autocomplétion consomme le quota de géocodage : le site attend une pause dans la frappe et le serveur met les réponses en cache.

### Transitous

- `GET https://api.transitous.org/api/v6/plan`, coordonnées en « latitude,longitude » (l'inverse d'OpenRouteService).
- Durée retenue : le trajet le plus rapide parmi tous les départs du jour demandé (24 h), de centre à centre, avec jusqu'à 45 min pour rejoindre la gare. Un trajet n'est un « train » que si plus de la moitié du temps en véhicule est en train (idem pour le car). C'est le seul endroit où la date du voyage sert.
- **Distance** : longueur du tracé (`legGeometry`, précision 6), mesurée sur le tracé complet, sur les seules étapes en train (ou en car) : `distance_mesuree_km`, source « Transitous, longueur du tracé ». Le métro ou le bus pris pour rejoindre la gare n'est pas compté. **Repli sur le barème** (vol d'oiseau × détour) si une étape n'a pas de tracé ou si son tracé est plus court que 98 % de la ligne droite entre ses deux arrêts. Le CO₂ et le prix au kilomètre suivent. Le barème sous-estimait le train presque partout (Paris–Barcelone : 912 km par barème, 1 074 km mesurés).
- **Horizon** : les horaires complets ne sont publiés qu'environ 23 jours à l'avance (mesuré le 9 décembre 2026 sur Paris–Lyon). Pour une date plus lointaine, le site compare avec le même jour de la semaine à une date plus proche, hors jours fériés, et l'option dit « Horaires pas encore publiés ». `valider_sources.py` mesure cet horizon et alerte s'il passe sous le réglage.
- Transitous refuse la quatrième demande simultanée (HTTP 429) : deux demandes à la fois au plus, un nouvel essai après 2 s.
- Second avis pour le train en France : si Transitous ne trouve rien mais que la grille SNCF contient la liaison, le train est proposé avec une durée par barème et la remarque « Liaison existante selon la grille SNCF, horaires non trouvés ».
- Aucun itinéraire trouvé = pas d'option pour ce mode (ce n'est pas une panne).
- Réglages dans `disponibilites.json` (`transitous`).

### Cache (`backend/adaptateurs/commun.py`)

- Un fichier JSON, `backend/cache/reponses.json`, ignoré par Git, sans clé d'API.
- Gardé **en mémoire**, lu une fois (relu seulement si le fichier a changé sans le serveur), écrit **sans indentation** à chaque nouvelle réponse, d'un seul geste : fichier `reponses.json.provisoire`, `fsync`, puis `os.replace`. Un arrêt brutal laisse l'ancien fichier entier. Si l'écriture échoue, le site continue avec la mémoire.
- Une vraie réponse est réutilisée 30 jours (7 pour le Travel Impact Model) ; au-delà, la source est réinterrogée et l'ancienne réponse ne sert que de secours, jusqu'à 90 jours (`SECOURS_CACHE_JOURS`).
- Une réponse « rien trouvé » (marquée `absence`) n'est gardée que 24 heures et ne sert jamais de secours.
- **Ménage** à la lecture, puis une fois par jour : clés d'anciens formats (`CLES_ABANDONNEES`), absences de plus de 24 h, réponses de plus de 90 jours. Clés actuelles : `ors:v2:…`, `ors:lieux:…`, `ors:suggestions:…`, `ors:acces:…`, `tim:…`, `transitous:v4:…`.
- Limite : deux programmes qui écrivent en même temps (serveur et script) peuvent perdre la dernière réponse de l'un ; rien n'est abîmé.

## Règles de fiabilité

1. Chaque valeur porte sa provenance. La page de résultats dit « mesuré » ou « estimé » dans le détail de l'option (`natureDesValeurs`, déduit du texte des sources) ; les noms des sources sont sur la page Méthode et dans la fiche imprimable ; les textes complets sont dans la réponse de `/comparer`.
2. Les prix indicatifs sont toujours des fourchettes.
3. Repli à trois niveaux : source en direct → cache de la même requête → estimation par barème. Le site ne plante pas : il dégrade la précision et le dit.
4. La page « Méthode et limites » détaille sources, formules, hypothèses et exclusions.
5. Dix-neuf trajets de référence servent de test de non-régression.

Règle 3, en détail :

- quand le barème remplace une source, l'option porte une remarque « Précision dégradée : … » qui dit quelle source manque, pourquoi (`commun.decrire_panne`) et ce qui n'est plus vérifié (existence d'un train, d'un car, d'une route) ;
- chaque panne est écrite dans la console du serveur (« [source en panne] … ») ;
- pas de repli pour le géocodage : si OpenRouteService est en panne et la ville absente du cache, la recherche échoue avec un message qui dit pourquoi ; le menu de villes affiche « propositions indisponibles, tapez le nom en entier » ;
- une erreur imprévue dans un mode ne fait pas perdre les autres : le mode passe dans « sans option » ;
- jamais constaté en réel : le code HTTP d'un quota dépassé (429 supposé ; un 403 est annoncé comme « clé invalide ou quota épuisé »).

Règle 5, en détail (`backend/donnees/trajets_reference.json`) :

- « trajets » : trois vols, contrôlés à 2 % près pour le calcul ADEME ;
- « tous_modes » : dix-neuf trajets courts, moyens et longs (relevé du 9 décembre 2026 pour un voyage le 16), dont Paris–Versailles, Paris–Londres et Marseille–Ajaccio (vélo écarté à cause du ferry), Paris–Lyon à J+45, Barcelone–Madrid depuis deux points de Madrid, Paris–Brest, La Rochelle–Dunkerque, Paris–Gap, Lyon–Turin. Le fichier garde ce que les sources ont répondu ; le test le rejoue sans Internet, en se plaçant au jour du relevé, et vérifie les modes proposés, la raison des modes absents, la distance, la durée, le prix, le CO₂, le niveau, la paire de calcul de l'avion, les jours d'étape, le début des remarques et le classement, à 2 % près ;
- ces valeurs sont produites par `scripts/relever_trajets_reference.py`, **à relancer quand un facteur, un barème ou un réglage change** (le test échoue alors, c'est voulu). Elles disent ce que le site calcule, pas que ce calcul est juste.

## Avion de ville à ville

Le site ne sait pas de quel aéroport partent les vols, ni s'il en existe. Réglages dans `disponibilites.json` (`avion`), conventions du projet.

- **Pas d'avion en dessous de 300 km** à vol d'oiseau entre les deux villes.
- **Aéroports proches** : jusqu'à 5, grands ou moyens, à moins de 100 km ; seulement les grands au-delà de 3 000 km.
- **Aéroports possibles** (listés dans le détail, avec leur distance au centre) : ceux pour lesquels le Travel Impact Model a au moins une estimation avec un aéroport de l'autre ville. S'il n'a aucune estimation : tous les aéroports proches, la remarque « Aucune estimation du Travel Impact Model : vol à vérifier », et pas de valeur indicative. Seule exception : aucune estimation **et** rien que des aéroports moyens des deux côtés, alors pas d'avion.
- **Paire de calcul** (distance, CO₂, durée) : de chaque côté, parmi les aéroports possibles qui ne sont pas à plus de 30 km de plus que le plus proche, celui qui a la plus longue piste. C'est un indice de l'aéroport principal, pas une mesure du trafic. Donne Roissy, JFK, Suvarnabhumi, Heathrow, et Ajaccio plutôt que Figari.
- **Temps ville–aéroport** : OpenRouteService en voiture, pour la paire de calcul seulement (2 appels par segment, en cache ; rayon d'accroche de 2 000 m côté aéroport) ; forfait de 45 min si la source ne trouve pas de route.
- **Remarques** : « Vol direct non vérifié » par défaut ; « Peu de lignes depuis cet aéroport : vol à vérifier » si tous les aéroports possibles d'un côté sont moyens ; « Probablement avec escale » si la valeur du Travel Impact Model par km dépasse 2 fois le facteur ADEME sans traînées.
- **Lien Google Flights** de ville à ville, tous aéroports possibles : `https://www.google.com/travel/flights/search?tfs=…&hl=fr`. Format que Google ne documente pas, essayé dans Edge le 9 décembre 2026 sur quatre cas.

## Marche et vélo

Pour des voyageurs au long cours. Réglages dans `disponibilites.json` (`marche_et_velo`), conventions du projet. Fonction : `ors.option_marche_ou_velo`.

- **Plafonds** à vol d'oiseau : **100 km pour la marche, 1 500 km pour le vélo**. Au-delà, la source n'est pas interrogée et le mode est annoncé absent.
- **Durée** : le temps d'effort d'OpenRouteService, traduit aussi en jours d'étape quand il dépasse une journée d'effort (**6 h par jour à pied, 5 h à vélo**). Ni les pauses, ni les nuits, ni le dénivelé ne sont comptés.
- **CO₂** : facteurs Impact CO2, marche (identifiant 30) et vélo mécanique (identifiant 7) : **0 g** avec nos options. Niveau A, libellé « aucune émission à l'usage ».
- **Prix** : gratuit. Remarques : « Gratuit avec votre propre vélo… », « Trajet de plusieurs jours : prix hors hébergement et repas. » à partir de 2 jours d'étape.
- **Ferry** : OpenRouteService fait prendre le ferry aux piétons et aux cyclistes. La part de ferry est lue dans la réponse (`extra_info: ["waytype"]`, valeur 9). Au-delà de **10 % de la distance**, le mode n'est pas proposé ; en dessous, l'option porte une remarque.
- **Barème de repli** : marche × 1,25 à 5 km/h, vélo × 1,4 à 17 km/h.
- Un segment demande au plus 4 itinéraires (voiture, marche ou vélo, 2 accès aux aéroports), un voyage de 6 segments au plus 24.

## Nombre de voyageurs (`backend/groupe.py`)

Champ « Voyageurs » (1 à 9), paramètre `voyageurs`. Réglages dans `bareme.json` (`groupe`).

- **Aucun appel de plus aux sources** : les options sont calculées pour une personne, puis `groupe.appliquer` en déduit les valeurs du groupe, avant les repères.
- **Avion, train, car, vélo, marche** : groupe = valeur d'une personne × nombre de voyageurs.
- **Voiture : comptée par véhicule.** Le facteur (110,56 g/km) et le prix sont ceux du véhicule entier. Nombre de véhicules = voyageurs ÷ 5 places, arrondi au supérieur ; groupe = un véhicule × nombre de véhicules ; par personne = groupe ÷ voyageurs.
- **Le niveau A à E reste par personne.** En voiture il peut changer : Paris–Lyon donne C seul, B à cinq.
- Classement, phrases, raccourcis, badges, tri et phrase d'écart portent sur les valeurs par personne.
- Affichage à plusieurs : le total du groupe en grand, la valeur par personne dessous. **Avec un seul voyageur, rien ne change.**
- Valeur fausse : le formulaire affiche « Indiquez un nombre de voyageurs entre 1 et 9, en chiffres. » ; le serveur répond 400 avant d'interroger une source.

## Interface

### Page de résultats (`index.html`, `app.js`, `style.css`)

- **Barre de recherche compacte** après une recherche réussie ; « Modifier » (`aria-expanded`) rouvre le formulaire.
- **Une ligne par option** (`construireOption`) : pictogramme, nom du mode, badges, précision courte (`precisionCourte`), alertes, puis prix, durée et CO₂ dans trois colonnes alignées. Sur téléphone, les trois valeurs passent sous le nom, avec leur intitulé.
- **Badges** : « Le moins émetteur », « Le plus rapide » (réservé à une option strictement meilleure), « Le moins cher » (milieu des fourchettes, égalité admise).
- **Alertes courtes** (`ALERTES` dans `app.js`) : le serveur n'envoie que des phrases ; le front reconnaît les plus importantes à leur début et les résume. **Une nouvelle remarque du serveur qui n'est pas dans cette liste n'apparaît que dans le détail** : penser à compléter la liste.
- **Détail à la demande** : bouton « Détail » par ligne (`aria-expanded`, `aria-controls`), qui déplie une zone sous la ligne ; plusieurs détails peuvent rester ouverts. Trois blocs (`construireDetail`) : le CO₂ et ses repères ; la durée, le trajet, les remarques, les aéroports et le lien Google Flights ; « mesuré ou estimé » pour chaque valeur et la date du facteur.
- **Un mode par segment, y compris sur un trajet simple** : chaque ligne a son bouton radio « Choisir ». Voyage à étapes : le mode coché au départ est le moins émetteur. Trajet simple : aucun mode retenu au départ.
- Titres : le trajet est le `h1`, les blocs des `h2`, les cartes des `h3`.

### Lien partageable et fiche imprimable

- Après une recherche, `app.js` réécrit l'adresse (`history.replaceState`) avec les villes, leur position, la date, `voyageurs` et `mode1` à `mode6`. **Aucune donnée personnelle dans l'adresse.**
- `/comparer` renvoie `plus_emetteur` et `selection` (`modes`, `modes_refuses`, `total`, `ecart`). Un mode demandé qui n'est pas proposé : le défaut est gardé et `modes_refuses` porte une phrase (`#avis-lien`). Un identifiant inconnu n'est jamais recopié dans la phrase.
- **Phrase d'écart** (`voyage.phrase_d_ecart`) : calculée par le serveur seulement. Quand l'utilisateur change de mode, la page redemande `/comparer` ; si le serveur ne répond pas, un message le dit (`#ecart-indisponible`) et le total recalculé dans la page reste affiché.
- **« Copier le lien »** : `navigator.clipboard` ; si le navigateur refuse, le lien s'affiche dans un champ étiqueté.
- **Fiche imprimable** : `window.print()` ; bloc `#fiche` rempli par `construireFiche`, montré seulement par `@media print` : itinéraire, tableau de toutes les options par segment, détail complet du mode choisi avec la source de chaque valeur, phrase d'écart, date des facteurs, mises en garde, date d'édition, lien.

### Carte (`carte.js`, Leaflet 1.9.4 hébergé dans `frontend/leaflet/`, licence BSD à deux clauses)

Contraintes : **le navigateur ne contacte aucun autre site** (ni tuiles, ni police, ni script externe), la politique de sécurité de contenu reste `default-src 'self'` (**s'arrêter et expliquer avant de l'assouplir**), tout reste faisable sans la carte, au clavier, et aucune information ne passe par la seule couleur.

- **Fond** : contours des pays de Natural Earth (`ne_50m_admin_0_countries`), réduit par `scripts/preparer_fond_de_carte.py` : 207 pays, 442 Ko. Réglages dans `carte.json`.
- **Tracés** (`backend/geometrie.py`) : polyligne d'OpenRouteService (précision 5) ; `legGeometry` de Transitous (précision 6) ; arc de grand cercle de 33 points pour l'avion ; ligne droite `approximatif` sinon. Allégés par Douglas-Peucker (un millième de la longueur, 20 m au moins) : **le tracé allégé est plus court que le vrai, il ne sert à mesurer aucune distance**.
- **Petite carte** (`#carte-vignette`), à partir de 64 rem de large : colonne de droite, `position: sticky`, 272 × 256 px, quatre boutons (zoom avant, zoom arrière, vue de départ, agrandir). La molette ne zoome qu'après un clic sur la carte. En dessous de 64 rem : bouton « Voir la carte » en bas de page ; Leaflet et le fond ne sont alors chargés qu'à son premier usage.
- **Carte agrandie** : un `<dialog>` (`showModal()`), avec la légende, l'aide clavier, la liste des segments avec ses liens et les mentions.
- **Ce qui est tracé** : les étapes numérotées et, pour chaque segment, le mode choisi ; sans choix, la première ligne de la liste dans l'ordre du tri.
- **Style de trait par mode** dans `modes.json` (`trait`), contrôlé par `modes.py`, qui refuse deux modes au même dessin. Tracé approximatif et raccords : points espacés.
- **Vue de départ** : le pays entier quand toutes les étapes sont dans le même pays, sinon l'ensemble des pays du voyage. Trois conventions en tête de `carte.js` (île à moins de 3°, pays de plus de 60° de large, ville côtière rattachée à 0,3° au plus).
- **Équivalent textuel** : liste « Segment 1 : Paris → Lyon, train, 436 km, 2 h 21, 1 kg CO₂e », en double : `#carte-liste-texte` (non affichée, lue par les lecteurs d'écran) et dans la carte agrandie, avec liens.
- **Méridien 180°** : `carte.js` déroule les longitudes et coupe le tracé en deux.
- `/comparer` répond en JSON compact.

### Pages Méthode, Professionnels, Accessibilité

- **`methode.html`, `methode.js`** : tableaux lus dans `/reference`. Section « Données de source et hypothèses du projet » : le tableau des hypothèses est construit dans `methode.js` (valeurs lues dans la configuration, raison et appui écrits dans le script : **à compléter quand une convention s'ajoute**).
- **`pro.html`, `pro.js`** : mention « Démonstrateur réalisé dans le cadre d'un projet de fin d'études… », usages, conditions d'usage des données, description de `/comparer`. **C'est une documentation, pas une API ouverte.** Ni formulaire de contact, ni inscription, ni collecte. `backend/tests/test_pro.py` compare les noms écrits dans la page (`<code>…</code>`) aux clés d'une vraie réponse : **ajouter une clé à la réponse fait échouer ce test tant que la page n'en parle pas**. Les conditions de Transitous (« réservé aux usages non lucratifs ») n'ont pas été relues.
- **`accessibilite.html`** : ce qui a été testé, ce qui ne l'a pas été, limites, rôle de la bulle. **Aucune page ne dit que le site est « conforme »** (un test le vérifie).

### Réglages d'affichage (`reglages.js`)

Un complément de confort : sans la bulle, le site suit déjà l'appareil (texte en rem, `prefers-contrast: more`, `prefers-reduced-motion: reduce`).

- Chargé dans l'en-tête de toutes les pages. Chaque réglage pose une **classe sur `<html>`** ; tout le style est dans `style.css` (aucun style écrit dans la page). Préférences dans `localStorage` (clé `reglages-affichage`), **jamais envoyées au serveur**.
- Réglages : taille du texte 100, 125, 150, 200 % (`texte-125`…) ; `contraste-renforce` ; `espacement-texte` (valeurs du critère WCAG 1.4.12) ; `liens-soulignes` ; `animations-reduites` (lue aussi par `carte.js`) ; « Réinitialiser » ; « Masquer la bulle ».
- **Place de la bulle** : fixe en bas à droite seulement sur grand écran (64 rem de large et 25 rem de haut au moins) ; ailleurs elle est rangée à la fin de la page, pour ne pas passer au-dessus des options. Lien « Réglages d'affichage » dans le pied (`a[data-reglages]`).
- **Texte agrandi et mise en page** : les requêtes `@media` en rem ne suivent pas la taille choisie dans la bulle. `reglages.js` pose donc `etroit-44`, `etroit-64` et `serre`, et les règles « grand écran » de `style.css` sont écrites `html:not(.etroit-44) …`. **Toute nouvelle règle « grand écran » doit porter ce préfixe** (un test le vérifie).
- **Contraste renforcé** : deux blocs identiques dans `style.css` (la classe et `prefers-contrast`), comparés par un test.
- Impression : bulle cachée, texte à 100 %.
- Tests : `backend/tests/test_reglages.py`.

### Accessibilité : ce qui a été vérifié

Dans Edge piloté par programme, les 9 et 10 décembre 2026 :

- axe 4.14 sans violation sur tous les états (accueil, erreurs, homonymes, résultats, voyage, détails ouverts, carte agrandie, toutes les pages, bulle fermée et ouverte, avec et sans réglages) ;
- parcours complets au clavier avec de vraies touches, contour de focus visible partout ;
- contrastes mesurés (textes ≥ 4,5:1 ; le plus faible : lettre A, 4,54) ;
- 320, 768 et 1 280 px sans défilement horizontal ; zoom à 400 % ; texte à 200 %.

**Jamais essayé** : lecteur d'écran, autres navigateurs qu'Edge, vrai téléphone, écran tactile, couleurs forcées de Windows, impression sur papier. La conformité WCAG 2.2 AA ne peut donc pas être déclarée. axe n'est pas dans le dépôt ; pour refaire un audit sans rien installer : outils de développement d'Edge ou de Chrome, onglet « Lighthouse », catégorie « Accessibilité ».

## Mise en ligne

Le site n'est pas en ligne : l'hébergeur reste à choisir par l'équipe (trois propositions dans `README.md`).

- Le serveur lit `HOTE` et `PORT` dans l'environnement (par défaut 127.0.0.1:8000, fermé à Internet).
- Journal du serveur **sans adresse IP**.
- En-têtes de sécurité : `Content-Security-Policy: default-src 'self'`, donc aucun script ni style écrit dans les pages HTML.
- Connexion muette fermée après 30 s ; noms de ville limités à 100 caractères.
- Avant d'ouvrir au public : rien ne protège les quotas d'OpenRouteService contre un abus ; le PDF du portfolio (noms, comptes rendus d'entretiens) n'est plus suivi par Git mais reste dans l'historique du dépôt.

## Limites connues

Données et calcul :

- le site ne sait ni si un vol existe, ni de quel aéroport il part ; l'avion peut être proposé entre deux villes qu'aucun vol ne relie (La Rochelle–Dunkerque) ; l'option le signale et donne un lien Google Flights ;
- le trajet vers l'aéroport est une estimation sans embouteillage ; le classement « grand » ou « moyen » d'OurAirports est discutable (Figari « grand », Ajaccio « moyen ») ;
- le facteur du train est celui du TGV français, appliqué partout ;
- un train et un car peuvent être proposés là où il n'en existe pas quand Transitous est en panne (l'option le dit) ; quand aucune source ne répond, un trajet transocéanique peut se voir proposer train, car et voiture par barème (vu une fois, non reproduit) ;
- la position d'une ville peut changer le résultat de Transitous (Madrid : 3 h 29 ou 3 h 59 selon le point) ; Paris–Brest en car : Transitous retient un car qui arrive à Quimper ;
- OpenRouteService fait prendre le ferry à la voiture (Marseille–Ajaccio : 745 km) : le CO₂ est calculé comme si toute la distance était roulée ;
- marche et vélo : ni relief, ni saison, ni état des chemins ; on ne sait pas si les durées à vélo tiennent compte du dénivelé ; Paris–Barcelone à vélo ressort à 1 310 km, itinéraire non examiné ; un petit ferry reste compté dans le temps d'effort, sans CO₂ ni prix ;
- la durée totale d'un voyage additionne des heures d'effort et des heures de train : elle ne dit pas combien de jours dure le voyage ;
- groupe : ni tarif de groupe, ni réduction, ni voiture de plus de cinq places ; tous les voyageurs prennent le même mode ;
- la liste des jours fériés (`disponibilites.json`) a été écrite de mémoire ;
- le quota du jour d'OpenRouteService et les quotas des autres sources ne sont pas protégés.

Interface :

- aucun test automatique du JavaScript ;
- un lien dont la date est passée rouvre le formulaire en erreur ; le lien ne fige aucune valeur ; un mode choisi sur un trajet simple ne peut plus être « déchoisi » sans relancer la recherche ;
- sur 1 280 × 800 les options ne tiennent pas sans défiler ; dans un voyage à étapes, la colonne du nom est étroite ; les noms de gares sont ceux de la source, parfois en capitales ; « mesuré » pour la durée du train veut dire « tirée des horaires » ;
- carte : contours de pays seulement ; image sans description (d'où la liste) ; l'arc de l'avion n'est pas la route d'un vol ; trois des six dessins de trait sont des tirets de longueurs différentes ; la carte vient après toutes les options dans l'ordre de tabulation ; les couleurs ne changent pas avec le contraste renforcé ;
- bulle : dernier élément atteint au clavier ; ne flotte pas sur téléphone ; avec 200 % sur un téléphone, des mots sont coupés en deux ;
- le menu de villes est un `<datalist>` du navigateur, inégalement restitué par les lecteurs d'écran (jamais obligatoire) ; les boutons vert clair se détachent peu du fond (1,3:1), c'est leur texte qui les signale ;
- pages Méthode et Professionnels : les textes des tableaux sont écrits à la main (les tests contrôlent que chaque nom y figure, pas que sa description est juste).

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
  voyage.py            # voyage en plusieurs segments : totaux, attente, raccourcis, sélection et phrase d'écart
  groupe.py            # nombre de voyageurs : valeurs du groupe, voiture comptée par véhicule
  serveur.py           # serveur web : /comparer, /lieux, /reference et les fichiers du site
  adaptateurs/
    commun.py          # appel HTTP, cache, repli, barèmes, fabrication d'une Option
    ors.py             # OpenRouteService : villes ; voiture, marche, vélo ; limite par minute
    tim.py             # option avion ; Travel Impact Model pour la valeur indicative
    transitous.py      # Transitous : durée et distance en train et en car
    sncf.py            # fichier des tarifs SNCF
    aeroports.py       # fichier OurAirports : aéroports proches d'une ville
  donnees/             # modes.json, methode.json, facteurs_emission.json, niveaux_co2.json,
                       # budget_carbone.json, bareme.json, bareme_prix.json, disponibilites.json,
                       # carte.json, trajets_reference.json, tarifs_sncf.csv, aeroports.csv
  cache/               # réponses des sources (ignoré par Git)
  tests/               # un fichier de tests par module, sources toujours simulées ; conftest.py coupe la
                       # limite par minute ; test_textes.py contrôle les textes servis
frontend/
  index.html, app.js   # recherche et comparaison, lien partageable, fiche imprimable
  carte.js             # carte du voyage, liste des segments, légende
  leaflet/             # Leaflet 1.9.4 : leaflet.js, leaflet.css, LICENSE
  methode.html, methode.js  # page « Méthode et limites »
  pro.html, pro.js     # page « Pour les professionnels »
  accessibilite.html   # page « Accessibilité »
  reglages.js          # bulle « Réglages d'affichage »
  style.css, polices/  # styles, police Manrope (licence OFL)
  donnees/fond_de_carte.json  # contours des pays (Natural Earth)
scripts/
  valider_sources.py            # contrôle en réel des sources et de l'horizon de Transitous
  actualiser_facteurs.py        # récupère les facteurs sur l'API Impact CO2 et réécrit le fichier JSON
  relever_trajets_reference.py  # relève en réel les dix-neuf trajets de référence
  preparer_aeroports.py         # réduit les fichiers d'OurAirports
  preparer_fond_de_carte.py     # réduit les pays de Natural Earth en fond de carte léger
docs/
  DA/                  # direction artistique (PDF, maquette)
  historique/          # anciens bilans et plan d'étapes, datés, à ne pas modifier
HYPOTHESES.md          # conventions du projet : valeur, fichier, origine, sourcée ou non
README.md              # installation, lancement, tests, mise en ligne, vie privée
```

Non suivis par Git, présents sur le poste : `.env`, `backend/cache/`, `diagnostic/` (réponses brutes des sources et captures d'écran des vérifications), le PDF du portfolio.

## Commandes utiles

```
python -m pytest backend/tests -q            # tous les tests, sans Internet
python -m backend.serveur                    # site sur http://localhost:8000/
python scripts/valider_sources.py            # vérifie les sources en réel
python scripts/actualiser_facteurs.py        # rafraîchit les facteurs ADEME (--essai : sans écrire)
python scripts/relever_trajets_reference.py  # refait les valeurs de référence (--essai : sans écrire)
```

## Façon de travailler

- Répondre et commenter le code en français.
- Expliquer simplement : une partie de l'équipe débute en développement.
- Rester au plus simple : pas de dépendance ni d'abstraction inutile.
- Ne jamais inventer une valeur. Signaler toute valeur estimée ou sans source plutôt que de la présenter comme sûre, et l'inscrire dans `HYPOTHESES.md`.
- Ne pas écrire qu'une valeur est « validée », « certifiée », « officielle » ou « conforme » si elle ne vient pas d'une source.
