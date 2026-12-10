# Hypothèses et conventions du projet Ecotravel

Document interne à l'équipe. Il n'est pas servi par le site.

Le 10 décembre 2026, l'équipe a adopté telles quelles les valeurs de configuration du site comme **conventions du projet**. Ce document en fait la liste et dit, pour chacune, d'où elle vient et ce qu'il faudrait pour l'appuyer sur une source.

À lire ainsi :

- **Donnée de source** : valeur reprise telle quelle d'un organisme ou d'un service (ADEME, SNCF, OpenRouteService, Transitous, OurAirports). Le site ne la modifie pas.
- **Convention du projet** : valeur ou règle choisie par l'équipe. « Adoptée » veut dire que l'équipe a décidé de s'en servir, pas qu'elle a été vérifiée.
- **Sourcée** : « oui » si la valeur vient d'une source que l'on peut citer ; « en partie » si elle s'appuie sur une mesure ou un essai limité ; « non » si elle a été choisie sans mesure.

Changer une valeur de ce document demande de relancer `python scripts/relever_trajets_reference.py` : le test des trajets de référence échoue sinon, c'est voulu.

## Décisions de l'équipe du 10 décembre 2026

| Décision | Valeur | Fichier |
|---|---|---|
| Nom du site | Ecotravel | pages du site, `transitous.py` (User-Agent) |
| Traînées de condensation de l'avion | comptées | `backend/donnees/methode.json` |
| Places par voiture | 5, conducteur compris | `backend/donnees/bareme.json` (`groupe`) |
| Budget carbone annuel | non fourni : le repère reste désactivé, le site n'en parle pas | `backend/donnees/budget_carbone.json` |
| Toutes les autres valeurs de configuration | adoptées telles quelles | fichiers de `backend/donnees/` |

## Données de source

| Donnée | Valeur | Fichier | Source |
|---|---|---|---|
| Facteurs d'émission (g CO₂e par passager·km) | avion 224,2 / 184,3 / 166,5 / 177,6 selon la distance ; train (TGV) 2,3 ; autocar 33,14 ; voiture 110,56 ; vélo 0 ; marche 0 | `facteurs_emission.json` | API Impact CO2 (ADEME), relevé du 9 décembre 2026 |
| Part des traînées dans le facteur de l'avion | 101 / 83 / 75 / 80 g | `facteurs_emission.json` | API Impact CO2 (ADEME) |
| Prix des trains TGV INOUI et OUIGO | fourchette par liaison | `tarifs_sncf.csv` | jeu SNCF « Tarifs TGV INOUI et OUIGO », version du 17 mars 2026, licence ODbL |
| Position des villes ; distance et durée en voiture, à pied, à vélo | par recherche | cache | OpenRouteService |
| Durée et tracé en train et en car | par recherche | cache | Transitous |
| Aéroports : position, taille, longueur de piste | 3 244 aéroports | `aeroports.csv` | OurAirports, fichiers du 9 décembre 2026, domaine public |
| Seconde estimation du CO₂ d'un vol (indicative) | par recherche | cache | Travel Impact Model (Google) |
| Distance maximale d'un itinéraire | 6 000 km | `disponibilites.json` (`openrouteservice.distance_max_km`) | documentation d'OpenRouteService, constaté le 9 décembre 2026 |
| Prix du carburant | 2,00 à 2,20 €/L | `bareme_prix.json` | data.economie.gouv.fr (prix-carburants), relevé du 12 novembre 2026 |
| Contours des pays | 207 pays | `frontend/donnees/fond_de_carte.json` | Natural Earth, domaine public |

## Conventions du projet

### Calcul du CO₂

| Convention | Valeur | Fichier | Origine | Sourcée | Pour la sourcer |
|---|---|---|---|---|---|
| Méthode de l'avion | distance × facteur ADEME ; Travel Impact Model à titre indicatif | `methode.json` (`co2_avion`) | décision de l'équipe du 24 novembre 2026, pour une comparaison homogène | oui pour le facteur ; le choix est celui de l'équipe | rien : c'est un choix de méthode, à expliquer |
| Traînées de condensation | comptées | `methode.json` (`options_ademe`) | réglage par défaut d'Impact CO2 ; décision du 10 décembre 2026 | oui (facteur ADEME) | citer la note méthodologique de l'ADEME sur les traînées |
| Fabrication des véhicules | non comptée | `methode.json` (`options_ademe`) | réglage choisi au début du projet, le même pour tous les modes | oui (réglage de l'API) | rien |
| Une personne par voiture pour le facteur | 110,56 g/km = le véhicule entier | `facteurs_emission.json` | réglage de l'API | oui | rien |
| Facteur du TGV appliqué à tous les trains | 2,3 g | `facteurs_emission.json` | choix du projet | non (le facteur est sourcé, pas son emploi partout) | savoir quel train circule (Transitous donne le type de ligne) et prendre le facteur ADEME correspondant ; facteur par pays hors de France |
| Fourchette de l'avion | 145 à 290 g | `facteurs_emission.json` | ordre de grandeur ADEME cité dans le Portfolio (partie 1.3.2) | en partie | retrouver la référence ADEME exacte |
| Fourchette du train | 2 à 30 g | `facteurs_emission.json` | du TGV au TER, d'après l'API et le Portfolio | en partie | idem |
| Fourchette de la voiture | 100 à 220 g | `facteurs_emission.json` | ordre de grandeur ADEME cité dans le Portfolio | en partie | idem |
| Fourchette du car | 33,1 à 37,6 g | `facteurs_emission.json` | écart entre « sans » et « avec » fabrication : un choix de périmètre, pas une incertitude mesurée | non | une incertitude publiée par l'ADEME pour l'autocar |
| Seuils des niveaux A à E | 10, 50, 120, 200 g par passager·km | `niveaux_co2.json` | choisis par l'équipe en novembre 2026 | non | une échelle publiée par un organisme, ou un essai auprès de voyageurs |
| Libellés des niveaux | très faible, faible, moyen, élevé, très élevé ; « aucune émission à l'usage » à 0 kg | `niveaux_co2.json` | direction artistique pour les deux extrêmes, équipe pour le reste | non | essai de compréhension avec des personnes extérieures |
| Phrase de comparaison | « N fois moins » à partir du double ; pourcentage en dessous ; « à peu près autant » sous 5 % | `backend/reperes.py` | choix de l'équipe (étape 11) | non | essai de compréhension |
| Budget carbone annuel | aucune valeur : repère désactivé | `budget_carbone.json` | décision du 10 décembre 2026 | — | une valeur en kg par personne et par an, avec organisme, document, année et lien |

### Avion de ville à ville

| Convention | Valeur | Fichier | Origine | Sourcée | Pour la sourcer |
|---|---|---|---|---|---|
| Pas d'avion sur un trajet court | moins de 300 km à vol d'oiseau | `disponibilites.json` (`avion.distance_min_km`) | choix de l'équipe du 9 décembre 2026 | non | une source d'horaires de vols |
| Rayon des aéroports d'une ville | 100 km | `disponibilites.json` (`avion.rayon_km`) | choix de l'équipe | non | idem |
| Nombre d'aéroports regardés | 5 | `disponibilites.json` (`avion.nombre_max`) | essai : avec 3, Stansted et Luton manquaient à Londres | en partie | idem |
| Grands aéroports seulement | au-delà de 3 000 km | `disponibilites.json` | choix de l'équipe | non | idem |
| Paire de calcul | plus longue piste parmi les aéroports à 30 km de plus, au maximum, que le plus proche | `disponibilites.json` (`avion.paire_de_calcul_ecart_km`) | indice de l'aéroport principal ; vérifié sur Paris, New York, Bangkok, Londres, Ajaccio | en partie | le trafic de chaque aéroport (OurAirports ne le donne pas) |
| « Probablement avec escale » | Travel Impact Model > 2 × facteur ADEME sans traînées | `disponibilites.json` (`avion.rapport_escale`) | calé sur cinq trajets relevés le 9 décembre 2026 | en partie | une source qui dit si un vol direct existe |
| Durée du vol | 40 min + distance à 880 km/h | `bareme.json` (`modes.avion`) | calé sur deux durées citées de mémoire (Paris–Nice, Paris–Bangkok) | non | durées publiées par des compagnies sur une dizaine de lignes |
| Temps d'aéroport | 150 min | `bareme.json` | 2 h avant le départ, 30 min à l'arrivée | non | recommandations d'aéroports ou de compagnies |
| Forfait d'accès à l'aéroport | 45 min, quand OpenRouteService ne trouve pas de route | `bareme.json` | choix de l'équipe | non | temps mesurés sur une dizaine d'aéroports |
| Rayon d'accroche à la route | 350 m côté ville, 2 000 m côté aéroport | `disponibilites.json` | essai du 10 décembre 2026 sur cinq aéroports | en partie | rien |
| Durée de vie d'une valeur du Travel Impact Model | 7 jours | `disponibilites.json` (`avion.cache_tim_jours`) | les valeurs bougent d'une version à l'autre | non | rien |
| Plausibilité du Travel Impact Model | 40 à 300 g par passager·km | `trajets_reference.json` | bornes de contrôle de `valider_sources.py` | non | rien (simple garde-fou) |

### Train et car

| Convention | Valeur | Fichier | Origine | Sourcée | Pour la sourcer |
|---|---|---|---|---|---|
| Horizon des horaires | 23 jours | `disponibilites.json` (`transitous.horizon_jours`) | mesuré le 9 décembre 2026 sur Paris–Lyon en train seulement | en partie | le mesurer sur d'autres lignes et d'autres pays (`valider_sources.py` le remesure) |
| Marge avant la fin de l'horizon | 3 jours | `disponibilites.json` | choix de prudence | non | rien |
| Écart qui trahit des horaires partiels | 5 % | `disponibilites.json` | choix de l'équipe | non | mesures sur plusieurs lignes |
| Temps pour rejoindre la gare | 45 min au plus | `disponibilites.json` (`transitous.approche_max_min`) | essai du 9 décembre 2026 sur Madrid | en partie | essais sur d'autres villes |
| Trajet appelé « train » ou « car » | plus de la moitié du temps en véhicule | `disponibilites.json` (`transitous.part_minimale_du_mode`) | choix de l'équipe | non | rien |
| Départs regardés | toute la journée (24 h) | `disponibilites.json` | choix de l'équipe | — | rien |
| Demandes simultanées à Transitous | 2, nouvel essai après 2 s | `disponibilites.json` | refus de la quatrième demande constaté le 10 décembre 2026 | en partie | la limite n'est pas documentée |
| Jours fériés | 12 dates, France métropolitaine, jusqu'à décembre 2027 | `disponibilites.json` | liste écrite à la main | non | la relire avec un calendrier public et la prolonger chaque année |
| Tracé jugé incomplet | plus court que 98 % de la ligne droite entre deux arrêts | `backend/adaptateurs/transitous.py` | choix de l'équipe | non | rien |
| Raccord du tracé au centre de la ville | au-delà de 50 m d'écart | `transitous.py` (`TROU_MAX_KM`) | choix de l'équipe | non | rien |

### Marche et vélo

| Convention | Valeur | Fichier | Origine | Sourcée | Pour la sourcer |
|---|---|---|---|---|---|
| Distance maximale à pied | 100 km à vol d'oiseau | `disponibilites.json` (`marche_et_velo`) | choix de l'équipe du 9 décembre 2026 (d'abord 300 km) | non | avis de randonneurs, ou usage constaté |
| Distance maximale à vélo | 1 500 km à vol d'oiseau | `disponibilites.json` | choix de l'équipe du 9 décembre 2026 | non | idem |
| Heures d'effort par jour | 6 h à pied, 5 h à vélo | `disponibilites.json` | choix de l'équipe | non | repères de fédérations de randonnée ou de cyclotourisme |
| Part de ferry tolérée | 10 % de la distance | `disponibilites.json` (`part_ferry_max`) | choix sans mesure ; Paris–Londres à vélo est à 27 % | non | compter le CO₂ et le prix du ferry rendrait le seuil inutile |
| Prix | gratuit | `bareme_prix.json` | aucun billet ni carburant ; ni équipement ni hébergement comptés | — | rien |

### Barèmes de repli (distance et durée)

Utilisés seulement quand une source ne répond pas et qu'il n'y a rien en cache.

| Convention | Valeur | Fichier | Origine | Sourcée | Pour la sourcer |
|---|---|---|---|---|---|
| Voiture | vol d'oiseau × 1,2 à 100 km/h | `bareme.json` | calé sur le seul Paris–Lyon (OpenRouteService : 465 km en 4 h 33) | en partie | le recaler sur les dix-neuf trajets de référence |
| Train | × 1,1 à 185 km/h | `bareme.json` | calé sur Paris–Lyon (Transitous : 2 h 20) ; distance par le rail estimée | en partie | idem ; la vitesse est trop optimiste hors ligne à grande vitesse |
| Car | × 1,2 à 70 km/h | `bareme.json` | calé sur Paris–Lyon (Transitous : 6 h 28) | en partie | idem |
| Marche | × 1,25 à 5 km/h | `bareme.json` | trois itinéraires d'OpenRouteService mesurés le 9 décembre 2026 | en partie | plus d'itinéraires, avec du relief |
| Vélo | × 1,4 à 17 km/h | `bareme.json` | idem | en partie | idem |

### Barème de prix (toujours indicatif)

| Convention | Valeur | Fichier | Origine | Sourcée | Pour la sourcer |
|---|---|---|---|---|---|
| Voiture | 0,10 à 0,28 €/km par véhicule | `bareme_prix.json` | carburant relevé ; consommation de 5 à 8 L/100 km et péages de 0 à 0,10 €/km sans relevé | en partie | consommation moyenne (ADEME) et tarifs de péage publiés |
| Train hors grille SNCF | 0,04 à 0,27 €/km | `bareme_prix.json` | calé sur le seul Paris–Lyon de la grille SNCF | en partie | d'autres liaisons de la grille ; rien pour l'étranger |
| Car | 0,02 à 0,08 €/km | `bareme_prix.json` | ordre de grandeur, sans relevé | non | relevé de prix sur quelques liaisons |
| Avion | 0,06–0,30 ; 0,04–0,15 ; 0,03–0,10 €/km selon la distance | `bareme_prix.json` | ordres de grandeur, sans relevé ; le barème le plus fragile | non | une source de prix (Travelpayouts n'est pas branché) |

### Voyage, groupe, affichage

| Convention | Valeur | Fichier | Origine | Sourcée | Pour la sourcer |
|---|---|---|---|---|---|
| Attente entre deux segments | 60 min | `bareme.json` (`voyage`) | choix de l'équipe | non | rien : dépend de chaque voyage |
| Places par voiture | 5, conducteur compris | `bareme.json` (`groupe`) | décision du 10 décembre 2026 | non | taux d'occupation ou nombre de places moyen publié |
| Voyageurs au maximum | 9 | `bareme.json` (`groupe`) | choix de l'équipe | — | rien |
| « Le moins cher » | compare le milieu des fourchettes | `backend/voyage.py`, `frontend/app.js` | choix de l'équipe | non | des prix réels |
| Tolérance des trajets de référence | 2 % | `trajets_reference.json` | choix de l'équipe | — | rien |

### Cache et protection des sources

| Convention | Valeur | Fichier | Origine | Sourcée | Pour la sourcer |
|---|---|---|---|---|---|
| Durée de vie d'une réponse | 30 jours | `backend/adaptateurs/commun.py` | choix de l'équipe | non | rien |
| Réponse gardée en secours | jusqu'à 90 jours | `commun.py` (`SECOURS_CACHE_JOURS`) | choix de l'équipe | non | rien |
| Réponse « rien trouvé » | 24 heures | `commun.py` | choix de l'équipe | non | rien |
| Itinéraires par minute | 40, dont 10 réservés à la voiture et aux aéroports | `disponibilites.json` (`openrouteservice`) | refus constaté vers 45 demandes par minute, limite non documentée | en partie | la limite exacte, à demander au service |

### Carte

| Convention | Valeur | Fichier | Origine | Sourcée | Pour la sourcer |
|---|---|---|---|---|---|
| Allègement des tracés | un millième de la longueur, 20 m au moins, 4 décimales | `carte.json` | choix de l'équipe | — | rien (n'entre dans aucun calcul) |
| Arc de l'avion | 33 points | `carte.json` | choix de l'équipe | — | rien |
| Fond de carte | simplifié à 0,05°, îlots de moins de 0,02 degré carré retirés | `carte.json` | choix de l'équipe | — | rien |
| Vue de départ | île à moins de 3° ; pays de plus de 60° de large non montré en entier ; ville côtière rattachée à 0,3° au plus | `frontend/carte.js` | choix sans mesure | non | rien |

## Points repris des fichiers de configuration

Les champs `a_verifier`, `a_decider`, `piste_non_verifiee` et les avertissements ont été retirés des fichiers JSON le 10 décembre 2026. Ce qu'ils disaient d'utile est ici.

**Facteurs d'émission**

- Avion : les facteurs incluent les traînées de condensation (101 g sur 224,2 pour un vol court, soit 45 %). Le Portfolio annonçait les exclure ; l'équipe a décidé le 10 décembre 2026 de les compter. Le Portfolio est donc à corriger sur ce point.
- Avion : le facteur change d'un coup à 1 000, 2 000 et 5 000 km. Un vol de 1 001 km ressort avec moins de CO₂ qu'un vol de 1 000 km.
- Avion : la fourchette 145 à 290 est un ordre de grandeur du Portfolio, pas une incertitude publiée par l'ADEME. Elle n'a de sens qu'avec les traînées : sans elles (facteurs de 91,5 à 123,2), aucune fourchette n'est affichée.
- Train : l'API distingue TGV 2,3 ; Intercités 5,8 ; RER ou Transilien 6,6 ; TER 22,9 (relevé du 24 novembre 2026). La question « faut-il les distinguer dans l'outil ? » est close par la décision du 10 décembre : le TGV partout.
- Train : facteurs valables pour la France. Un train à l'étranger peut émettre nettement plus.
- Car : le Portfolio ne donne pas d'ordre de grandeur ; la fourchette est l'écart « sans » et « avec » fabrication. Il s'agit de l'autocar longue distance (bus urbain : 113,5 dans le même relevé).
- Voiture : avec la fabrication, le même relevé donne 142,3. Voiture thermique seulement (électrique : 12,1).
- Vélo : 0,17 g par km si l'on comptait la fabrication. Vélo mécanique seulement. L'alimentation du cycliste et du marcheur n'est pas comptée.
- L'ancien avertissement demandait de vérifier chaque facteur dans la Base Empreinte ADEME. Cela n'a pas été fait : les facteurs viennent de l'API Impact CO2, qui s'appuie sur cette base, mais personne n'a comparé les deux.

**Barèmes**

- Le barème de repli est calé sur un seul trajet (Paris–Lyon, relevé du 12 novembre 2026). Il n'a pas été comparé aux trajets de référence.
- La vitesse du train (185 km/h) vient d'une ligne à grande vitesse : trop optimiste pour un train classique.
- Le barème ne sait pas si le trajet existe (pas de route ni de train entre deux continents).

**Budget carbone**

- La maquette de la direction artistique affiche « 5,2 % du budget carbone annuel » pour 104 kg, soit 2 000 kg par an. Ce chiffre n'a pas de source : il n'a pas été repris.

## Ce qui reste non vérifié malgré l'adoption

- Les conditions d'usage de Transitous (« réservé aux usages non lucratifs ») n'ont pas été relues.
- Le code HTTP d'un quota dépassé (429 supposé) n'a jamais été constaté en réel.
- Le lien Google Flights de ville à ville a un format que Google ne documente pas.
- Le classement « grand » ou « moyen » d'OurAirports est discutable (Figari « grand », Ajaccio « moyen »).
- Aucun essai avec un lecteur d'écran.
