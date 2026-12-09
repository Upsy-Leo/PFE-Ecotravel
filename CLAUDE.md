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
- Ferry, vélo, marche, filtres, pondération des critères : plus tard.
- **Aucune dépendance** : bibliothèque standard de Python uniquement, y compris pour le serveur web (`http.server`). `pytest` sert seulement à lancer les tests.
- **Interface d'après la direction artistique** du dossier `DA/` : une carte par mode, police Manrope hébergée sur le site. Le nom du site est encore « [NOM] ». Le mode `bus` s'affiche « Car ».

## Format commun d'une option

Chaque option de transport, quelle que soit sa source, contient :

| Champ | Contenu |
|---|---|
| mode | avion, train, bus, voiture |
| distance_km | distance du segment |
| duree_min | durée estimée |
| prix_min, prix_max | fourchette en euros, jamais une valeur unique si le prix est indicatif |
| type_prix | `reel` ou `indicatif` |
| co2_kg | émissions totales par passager |
| intensite_g_pkm | g CO₂e par passager·km |
| niveau | lettre A à E déduite de l'intensité |
| incertitude | fourchette autour du CO₂ |
| source | origine de chaque valeur (API, fichier, barème) : un texte par valeur, sous les clés `distance`, `duree`, `prix`, `co2` |
| co2_indicatif | seconde estimation du CO₂ par une autre méthode, avec sa source ; affichée pour information, **ne sert ni au niveau, ni au classement, ni aux totaux** (vide s'il n'y en a pas) |
| remarques | mises en garde à afficher sur l'option (par exemple : vol direct non vérifié ; « Horaires pas encore publiés » ; « Précision dégradée : … » quand une source est en panne et que le barème la remplace) |
| trajet | train et car : gares de départ et d'arrivée, correspondances, heure du trajet retenu, jour dont les horaires ont servi (vide sinon) |
| aeroports | avion : aéroports possibles de chaque ville (`depart`, `arrivee`), `paire_de_calcul`, `avec_estimation` (vide sinon) |
| verification | avion : lien Google Flights de ville à ville (`nom`, `url`) |
| reperes | repères de lecture du CO₂, ajoutés par `backend/reperes.py` quand les options d'un trajet sont réunies : `niveau_libelle` (le niveau en mots), `rang_co2` et `classement`, `comparaison` (phrase calculée), `part_budget_pct` (vide tant que le budget n'est pas fourni) |

Le prix, la durée et le CO₂ s'additionnent d'un segment à l'autre.

Voyage en plusieurs segments (étape 12, `backend/voyage.py`) :

- l'utilisateur choisit un mode par segment ; le total additionne prix, durée et CO₂ des modes choisis ;
- la durée ajoute une attente entre deux segments : `voyage.attente_entre_segments_min` dans `bareme.json`, **60 min, convention non vérifiée, « à valider »** ;
- le niveau A–E du voyage vient de l'intensité moyenne (CO₂ total ÷ distance totale) ;
- trois raccourcis (« le moins émetteur », « le plus rapide », « le moins cher ») prennent la meilleure option de chaque segment ; « le moins cher » compare le milieu des fourchettes de prix (convention à valider) ;
- une seule date pour tout le voyage ;
- route : `/comparer?depart=Paris&etape1=Barcelone&arrivee=Madrid&date=…` (étapes `etape1` à `etape5`, chacune avec son `_point` facultatif). La réponse contient toujours `etapes`, `segments` et `raccourcis`, même pour un trajet simple ;
- les segments sont calculés trois à la fois (fils d'exécution), toutes les réponses passent par le cache.

État réel : `type_prix` vaut toujours `indicatif` (aucune source de prix réel).

## Calcul et lecture du CO₂

- Formule unique pour tous les modes : **distance × facteur d'émission ADEME**.
- Vols : **calcul ADEME, comme les autres modes** (décision de l'équipe du 24 novembre 2026, étape 10). La valeur du Travel Impact Model est jointe à titre indicatif. Le choix est dans `backend/donnees/methode.json` (`co2_avion.methode` : `ademe` ou `tim`), pas dans le code.
- Niveaux provisoires (g CO₂e/passager·km) : A < 10, B 10–50, C 50–120, D 120–200, E > 200. **À garder en configuration, pas en dur.** Ils sont dans `backend/donnees/niveaux_co2.json`, avec un libellé en mots par niveau (très faible, faible, moyen, élevé, très élevé). Une valeur pile sur un seuil passe au niveau le plus émetteur (200 donne E). **Seuils et libellés restent à valider par l'équipe.**
- Repères de lecture affichés sur chaque option (étape 11, `backend/reperes.py`) : lettre et libellé du niveau, petite échelle A–E, phrase de comparaison, classement de la moins à la plus émettrice, fourchette d'incertitude, source courte de chaque valeur. **Tout est calculé, aucune phrase n'est écrite à la main.**
- Phrase de comparaison : chaque option est comparée à la plus émettrice du trajet, la plus émettrice à la moins émettrice. « N fois moins » à partir du double, un pourcentage en dessous, « à peu près autant » sous 5 % d'écart.
- **Budget carbone annuel : toujours à fournir par l'équipe.** Le paramètre est prêt dans `backend/donnees/budget_carbone.json` (`valeur_kg_par_an` et `source`). Tant que l'un des deux manque, le site n'affiche pas ce repère. Ne pas inventer la valeur : la maquette de la DA suppose 2 000 kg, sans source.
- Les facteurs d'émission doivent venir de la Base Empreinte ADEME et être **validés par l'équipe** avant d'être considérés comme définitifs. Ne pas inventer de facteur : mettre une valeur marquée « à valider » et le signaler.
- État réel des facteurs (`backend/donnees/facteurs_emission.json`) : récupérés sur l'API Impact CO2 par `scripts/actualiser_facteurs.py`, qui réécrit le fichier avec la date de récupération (dernière : 24 novembre 2026). **Le site lit toujours ce fichier, jamais l'API.** La date s'affiche sur chaque carte et dans « Méthode et limites ». **Tous encore « à valider »** : récupéré ne veut pas dire validé par l'équipe.
- Trains distingués par l'API (g/passager·km, relevé du 24 novembre 2026) : TGV 2,3 ; Intercités 5,8 ; RER ou Transilien 6,6 ; TER 22,9. Le site n'utilise que le TGV.
- Options ADEME actives, les mêmes pour tous les modes (`methode.json`, `options_ademe`) : **construction des véhicules non comptée** ; **traînées de condensation de l'avion comptées** ; une personne par voiture ; TGV pour le train.
- **À trancher en équipe : les traînées.** Le facteur ADEME de l'avion = carburant + traînées (224,2 g/km sur un vol court, dont 101 g de traînées, soit 45 %). C'est le réglage par défaut d'Impact CO2 et celui du code depuis le début, alors que le portfolio annonçait les exclure. Passer `trainees_de_condensation` à `false` les retire (Paris–Bangkok : 1 677 kg → 921 kg) ; il faut alors recalculer `trajets_reference.json`.
- Les barèmes (`bareme.json`, `bareme_prix.json`) sont eux aussi « à valider » : calés sur très peu de trajets, souvent le seul Paris–Lyon.

## Sources de données

| Besoin | Source | État au 24 novembre 2026 |
|---|---|---|
| CO₂ tous modes | API Impact CO2 (ADEME) ou facteurs embarqués en JSON | Facteurs embarqués en JSON, rafraîchis à la main par `scripts/actualiser_facteurs.py` (clé `IMPACT_API_Key`). L'API accepte n'importe quelle clé sans le dire : une réponse correcte ne prouve pas que la clé est valide |
| CO₂ vols | Travel Impact Model (Google) | Branché (`adaptateurs/tim.py`). Clé : `TIM_API_Key` |
| Géocodage, distance et durée voiture | OpenRouteService | Branché (`adaptateurs/ors.py`). Clé : `ORS_API_Key` |
| Durée train et bus | Transitous (API MOTIS) | Branché (`adaptateurs/transitous.py`). Contact : `TRANSITOUS_CONTACT`, envoyé dans le User-Agent ; sans lui, la source n'est pas interrogée. **Ne fournit pas la distance** : elle est estimée par barème |
| Prix train France | Jeu SNCF « Tarifs TGV INOUI et OUIGO » (CSV, licence ODbL) | Embarqué (`donnees/tarifs_sncf.csv`, version du 17 mars 2026), lu par `adaptateurs/sncf.py` |
| Aéroports (position, IATA, longueur de piste) | OurAirports `airports.csv` et `runways.csv` (domaine public) | Embarqué, réduit à 3 244 aéroports (`donnees/aeroports.csv`, fichiers du 9 décembre 2026), lu par `adaptateurs/aeroports.py` |
| Prix vols | Travelpayouts Data API, sinon barème | Barème (Travelpayouts non branché) |
| Prix bus, voiture | Barème maison (€/km ; carburant + péages) | Construit (`donnees/bareme_prix.json`), « à valider » |
| Durée avion | Estimation : distance ÷ vitesse moyenne + temps d'aéroport | Construite (`donnees/bareme.json`), « à valider » |

Écartés : Google Routes (payant), Amadeus Self-Service (fermé en juillet 2026), extraction automatique de Kayak ou Google Flights.

Ce qui reste une estimation même quand toutes les sources répondent : tous les prix, la distance du train et du bus, la durée de l'avion.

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
- Coordonnées dans l'ordre `[longitude, latitude]`.
- Géocodage : on demande 10 villes (`layers=locality`, `lang=fr`). Presque toutes les grandes villes ont des homonymes (7 « Paris », 10 « Londres ») et le premier résultat n'est pas toujours le bon (« Brest » donnait la Biélorussie). **Le site ne garde donc jamais le premier résultat en silence** :
  - pendant la frappe, à partir de 3 lettres, un menu propose des villes avec leur région et leur pays (route `/lieux`, méthode `autocomplete` de la source) ;
  - si l'utilisateur tape un nom sans choisir dans le menu et que ce nom désigne plusieurs villes, le site pose la question avant de comparer ;
  - la ville choisie repart avec son nom complet et sa position (`depart_point`, `arrivee_point` au format « longitude,latitude »), ce qui évite un nouveau géocodage.
- L'autocomplétion consomme le quota de géocodage : le site attend une pause dans la frappe et le serveur met les réponses en cache.
- Itinéraire : les codes d'erreur 2004 (plus de 6 000 km), 2009 (aucune route) et 2010 (point loin de toute route) signifient « pas d'itinéraire », pas une panne : aucune option voiture n'est proposée.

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
- Une vraie réponse est réutilisée pendant 30 jours (7 jours pour le Travel Impact Model, dont les valeurs bougent) ; au-delà, la source est réinterrogée et l'ancienne réponse ne sert que de secours.
- Une réponse « rien trouvé » (pas de trajet, pas de route, vol inconnu, ville inconnue) n'est gardée que 24 heures et ne sert jamais de secours.

## Règles de fiabilité

1. Chaque valeur porte sa provenance, et le site l'affiche.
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
- « tous_modes » : dix-huit trajets courts, moyens et longs, quatre modes, avec et sans train, car, route ou avion (relevé du 9 décembre 2026 pour un voyage le 16). Parmi eux : Paris–Lyon à J+45 (au-delà de l'horizon), Barcelone–Madrid depuis deux points de Madrid distants de 3 km, Paris–Brest (aucune estimation du Travel Impact Model), La Rochelle–Dunkerque, Paris–Gap, Lyon–Turin. Le fichier garde ce que les sources ont répondu ; le test le rejoue sans Internet, en se plaçant au jour du relevé, et vérifie les modes proposés, la raison des modes absents, la distance, la durée, le prix, le CO₂, le niveau, la paire de calcul de l'avion, le début des remarques et le classement, à 2 % près ;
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

## Où en est le projet (9 décembre 2026)

Les étapes 1 à 8 de `PLAN_SUITE.md` sont faites, ainsi qu'une étape 8 bis de corrections (menu de villes et choix entre homonymes, durée de vie du cache pour les réponses « rien trouvé », serveur qui ne se bloque plus) , **l'étape 10** (méthode de l'avion) , **l'étape 11** (repères de lecture du CO₂, sauf le budget carbone annuel, en attente de la valeur de l'équipe), **l'étape 12** (voyage en plusieurs segments, vérifié sur Paris → Barcelone → Madrid) **l'étape 13** (robustesse, douze trajets de référence, tri des options par CO₂, durée ou prix ; faite le 9 décembre 2026) et **l'étape 14** (accessibilité et page « Méthode et limites » ; faite le 9 décembre 2026, sauf les essais avec un lecteur d'écran). **L'étape 15 (mise en ligne) est préparée mais pas terminée** : le site n'est pas en ligne, l'hébergeur reste à choisir par l'équipe (détail ci-dessous). **L'étape 9 est faite en version allégée** : un script récupère les facteurs sur l'API Impact CO2 et réécrit le fichier JSON ; le site continue de lire ce fichier (pas d'adaptateur `impact_co2.py`, pas d'appel à l'API pendant une recherche).

**Chantier 1 (fiabilité des disponibilités), fait le 9 décembre 2026** : train et car (journée entière, horizon des horaires, second avis de la grille SNCF), avion de ville à ville, quatre modes interrogés en même temps (Paris–Lyon, cache vide : environ 5 s au lieu de 7 à 8 s), contrôles de `valider_sources.py`, dix-huit trajets de référence.

Ce qui fonctionne : recherche d'un trajet, quatre modes, prix, durée, kg de CO₂e, niveau A–E, source de chaque valeur, page « Méthode et limites ».

Ce qui manque par rapport aux « Must have » du portfolio :

- la part d'un budget carbone annuel : le code est prêt, il manque la valeur et sa source (`budget_carbone.json`) ;
- la conformité WCAG 2.2 AA **ne peut pas encore être déclarée** : l'audit automatique et le parcours au clavier sont passés (étape 14, détail ci-dessous), mais aucun essai avec un lecteur d'écran ni avec des personnes concernées n'a été fait.

Accessibilité, état au 9 décembre 2026 (étape 14) :

- audit automatique avec axe 4.14 sur sept états (accueil, formulaire en erreur, question entre homonymes, ville introuvable, résultats d'un trajet, résultats d'un voyage, page Méthode) : **aucune erreur**. Un seul défaut trouvé et corrigé : pas de titre de niveau 1 quand les résultats s'affichent. Depuis, le trajet est le `h1`, les blocs des `h2`, les cartes des `h3` ;
- parcours complet au clavier, avec de vraies touches dans Edge piloté par programme : recherche, choix entre homonymes, tri, ajout d'une étape, choix d'un mode par segment, page Méthode. Contour de focus visible partout ;
- contrastes mesurés : textes ≥ 4,5:1 (le plus faible : lettre A sur son vert, 4,54), contour des champs 4,4:1, contour de focus ≥ 4,5:1 ;
- pas de défilement horizontal à 320 px de large ; cases à cocher et boutons radio de 24 px ;
- **non vérifié** : lecteur d'écran (NVDA, VoiceOver, TalkBack), autres navigateurs qu'Edge, vrai téléphone, agrandissement du texte seul et espacements ;
- limites connues : le menu de villes est un `<datalist>` du navigateur, inégalement restitué par les lecteurs d'écran (jamais obligatoire) ; les boutons lime se détachent peu du fond (1,3:1), c'est leur texte qui les signale ;
- axe n'est pas dans le dépôt (aucune dépendance). Pour refaire un audit sans rien installer : outils de développement d'Edge ou de Chrome (F12), onglet « Lighthouse », catégorie « Accessibilité », sur l'accueil, une page de résultats et la page Méthode ;
- la page « Méthode et limites » porte ce bilan (section « Accessibilité »), ainsi que les trajets de contrôle et la date de chaque donnée.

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
- les quatre modes d'un segment sont interrogés en même temps, mais rien ne protège les quotas (OpenRouteService : 429 constaté après environ 45 appels en une minute) ;
- aucun test du JavaScript de l'interface ;
- la liste des jours fériés (`disponibilites.json`) a été écrite de mémoire : à relire par l'équipe ;
- le classement « grand » ou « moyen » d'OurAirports est discutable (Figari est « grand », Ajaccio « moyen ») ;
- Paris–Brest en car : Transitous retient un car qui arrive à Quimper (constaté le 9 décembre 2026, cause non cherchée).

## Secrets

- Les clés sont dans `.env` à la racine, **jamais dans le code ni dans Git**. Chez un hébergeur, elles sont dans ses variables d'environnement (mêmes noms) : `serveur.lire_env` lit les deux, l'environnement l'emporte.
- Variables attendues : `TIM_API_Key`, `ORS_API_Key`, `IMPACT_API_Key`, `TRANSITOUS_CONTACT` (une adresse de contact de l'équipe, envoyée à Transitous dans le User-Agent).
- `.gitignore` est un **fichier** à la racine qui contient au minimum `.env`.
- Ne jamais afficher, journaliser ou committer le contenu de `.env`.

## Structure du projet

```
backend/
  moteur_co2.py        # calcul local : distance × facteur, niveau A–E, incertitude
  modeles.py           # Option (format commun) ; forme d'un voyage et d'un segment
  comparateur.py       # pour chaque segment d'un voyage, assemble les quatre options ; villes homonymes
  reperes.py           # repères de lecture du CO2 : libellés, classement, phrase de comparaison, budget
  voyage.py            # voyage en plusieurs segments : totaux, attente, raccourcis
  serveur.py           # serveur web (local ou hébergé) : /comparer, /lieux, /reference et les fichiers du site
  adaptateurs/
    commun.py          # appel HTTP, cache, repli, barèmes, fabrication d'une Option
    ors.py             # OpenRouteService : villes, distance et durée en voiture
    tim.py             # option avion ; Travel Impact Model pour la valeur indicative
    transitous.py      # Transitous : durée en train et en bus
    sncf.py            # fichier des tarifs SNCF
    aeroports.py       # fichier OurAirports : aéroports proches d'une ville
  donnees/             # methode.json (choix de méthode de l'équipe), facteurs_emission.json,
                       # niveaux_co2.json, budget_carbone.json, bareme.json, bareme_prix.json,
                       # trajets_reference.json, tarifs_sncf.csv, aeroports.csv,
                       # disponibilites.json (réglages de Transitous et de l'avion, tous « à valider »)
  cache/               # réponses des sources (ignoré par Git)
  tests/               # un fichier de tests par module, sources toujours simulées
frontend/
  index.html, app.js   # recherche et comparaison
  methode.html, methode.js  # page « Méthode et limites », tableaux lus dans /reference
  style.css, polices/  # styles de la DA, police Manrope (licence OFL)
scripts/
  valider_sources.py   # contrôle en réel Travel Impact Model, OpenRouteService, Impact CO2 et l'horizon de Transitous
  actualiser_facteurs.py  # récupère les facteurs sur l'API Impact CO2 et réécrit le fichier JSON
  relever_trajets_reference.py  # relève en réel les dix-huit trajets de référence et réécrit le fichier JSON
  preparer_aeroports.py  # réduit airports.csv d'OurAirports et y ajoute la longueur de piste (runways.csv)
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
