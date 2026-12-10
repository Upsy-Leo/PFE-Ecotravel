# Ecotravel — comparateur d'itinéraires (PFE ECE, PFE27-P-3523)

Ecotravel est un site web qui compare, pour un trajet ou un voyage en plusieurs étapes, le **prix**, la **durée** et l'**empreinte carbone** de six modes de transport : train, car, voiture, avion, vélo et marche (ces deux derniers pour les voyageurs au long cours, sous un plafond de distance).

Le site ne vend rien, ne crée pas de compte et n'enregistre aucune donnée personnelle. Les chiffres sont des ordres de grandeur ; la page « Méthode et limites » du site explique d'où ils viennent.

Les facteurs d'émission viennent de l'ADEME ; les seuils A à E, les barèmes et les autres réglages sont des conventions du projet, listées dans `HYPOTHESES.md`.

## Ce qu'il faut

- **Python 3.10 ou plus récent** (le projet est développé avec Python 3.12).
- Rien d'autre pour faire tourner le site : il n'utilise que ce qui est fourni avec Python.
- `pytest`, seulement pour lancer les tests.
- Trois clés d'API gratuites et une adresse de contact (voir « Les clés »).

## Installation

```
git clone git@github.com:Upsy-Leo/PFE-Ecotravel.git
cd PFE-Ecotravel
python -m pip install pytest
```

## Les clés

Créez un fichier nommé `.env` à la racine du projet. Il est ignoré par Git : **ne le partagez jamais et ne le mettez jamais dans le dépôt.**

```
ORS_API_Key=...
TIM_API_Key=...
IMPACT_API_Key=...
TRANSITOUS_CONTACT=...
```

| Variable | À quoi elle sert | Sans elle |
|---|---|---|
| `ORS_API_Key` | OpenRouteService : situer les villes, distance et durée en voiture, à pied et à vélo | Aucune recherche possible |
| `TRANSITOUS_CONTACT` | Adresse de contact de l'équipe, demandée par Transitous (durées en train et en car) | Durées estimées par barème, et le site le signale |
| `TIM_API_Key` | Travel Impact Model : seconde estimation du CO₂ des vols, à titre indicatif | La valeur indicative manque, le calcul retenu ne change pas |
| `IMPACT_API_Key` | Impact CO2 (ADEME) : sert seulement au script qui actualise les facteurs | Le site fonctionne, le script non |

Les noms doivent être écrits exactement ainsi, majuscules et minuscules comprises.

## Lancer le site en local

```
python -m backend.serveur
```

Puis ouvrez <http://localhost:8000/> dans un navigateur. `Ctrl+C` arrête le serveur.

Après une modification du site, rechargez la page avec `Ctrl+F5`.

## Les tests

```
python -m pytest backend/tests -q
```

Les tests n'utilisent ni Internet ni les clés : toutes les sources sont simulées. Ils doivent tous passer avant chaque commit.

Pour contrôler les vraies sources (cela consomme un peu de quota) :

```
python scripts/valider_sources.py
```

## Les scripts

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/valider_sources.py` | Vérifie en réel que les sources répondent comme prévu, et mesure l'horizon des horaires de Transitous |
| `python scripts/actualiser_facteurs.py` | Récupère les facteurs d'émission ADEME et réécrit le fichier du site (`--essai` : sans écrire) |
| `python scripts/relever_trajets_reference.py` | Refait les valeurs des dix-neuf trajets de référence (`--essai` : sans écrire) |
| `python scripts/preparer_aeroports.py` | Réduit les fichiers d'aéroports et de pistes d'OurAirports |
| `python scripts/preparer_fond_de_carte.py` | Réduit les contours de pays de Natural Earth en fond de carte léger |

## Où sont les choses

```
backend/
  serveur.py           le serveur web : /comparer, /lieux, /reference et les fichiers du site
  comparateur.py       assemble une option par mode pour chaque segment
  moteur_co2.py        distance × facteur d'émission, niveau A à E
  reperes.py, voyage.py, groupe.py   repères de lecture, voyage à étapes, nombre de voyageurs
  geometrie.py         tracés de la carte
  adaptateurs/         un fichier par source (OpenRouteService, Transitous, Travel Impact Model, SNCF, OurAirports)
  donnees/             les fichiers de configuration (JSON) et les données embarquées (CSV)
  tests/               les tests, sources toujours simulées
frontend/              les pages du site (comparaison, Méthode, Professionnels, Accessibilité),
                       leur JavaScript, les styles, la police, la carte (Leaflet) et son fond
scripts/               les outils ci-dessus
docs/DA/               la direction artistique
docs/historique/       anciens bilans et ancien plan du projet, datés
```

- `HYPOTHESES.md` : toutes les conventions du projet, leur origine, et si elles s'appuient sur une source.
- `CLAUDE.md` : description détaillée du site (décisions, sources, format des données, limites connues).

Les valeurs que l'équipe peut changer sont dans `backend/donnees/` (fichiers JSON), jamais dans le code. Après un changement, relancez `python scripts/relever_trajets_reference.py` : le test des trajets de référence échoue sinon, c'est voulu.

## Les sources

| Donnée | Source |
|---|---|
| Facteurs d'émission | Impact CO2 (ADEME), gardés dans `backend/donnees/facteurs_emission.json` |
| Villes ; distance et durée en voiture, à pied, à vélo | OpenRouteService |
| Durée et distance en train et en car | Transitous |
| Prix des trains TGV INOUI et OUIGO | Grille des tarifs SNCF, embarquée |
| Aéroports | OurAirports, embarqué |
| Seconde estimation du CO₂ des vols, indicative | Travel Impact Model (Google) |
| Autres prix, durée de l'avion | Barèmes du projet (estimations) |

Quand une source ne répond pas, le site utilise sa dernière réponse gardée en cache, sinon un barème, et l'écrit sur l'option.

## Mise en ligne

### L'hébergeur reste à choisir

Trois hébergements gratuits conviennent à ce projet. Leurs conditions ont été relevées le 9 décembre 2026, surtout sur des sites qui les résument : **à vérifier sur le site de l'hébergeur au moment de l'inscription.**

| | Render | Koyeb | alwaysdata |
|---|---|---|---|
| Pays de l'entreprise | États-Unis (serveurs possibles en Europe) | France (serveurs à Francfort) | France (serveurs en France) |
| Mise en veille | Après 15 minutes sans visite ; la visite suivante attend environ une minute | Après une heure sans visite ; réveil en quelques secondes | Pas de mise en veille annoncée |
| Limite principale | 750 heures par mois ; fichiers effacés à chaque redémarrage | Un seul service gratuit, 512 Mo de mémoire, peu de puissance ; fichiers effacés à chaque redémarrage | 100 Mo d'espace (le projet en occupe 15) |
| Carte bancaire | Non demandée | Sources contradictoires : à vérifier | Non demandée |
| Mise à jour du site | Automatique à chaque `git push` | Automatique à chaque `git push` | À la main (SSH ou Git sur le serveur) |

« Fichiers effacés à chaque redémarrage » ne gêne que le cache des réponses : il repart de zéro, et les premières recherches interrogent de nouveau les sources.

Écarté : PythonAnywhere. Son offre gratuite n'autorise les appels sortants que vers une liste de sites, et le projet en appelle quatre qui n'y figurent pas forcément.

### Réglages, quel que soit l'hébergeur

| Réglage | Valeur |
|---|---|
| Commande de démarrage | `python -m backend.serveur` |
| Commande d'installation | Aucune (pas de dépendance) |
| Version de Python | 3.12 |
| Variable `HOTE` | `0.0.0.0` (sans elle, le site n'écoute que sur sa propre machine) |
| Variable `PORT` | Fournie par la plupart des hébergeurs ; sinon, le port qu'ils indiquent |
| Variables `ORS_API_Key`, `TIM_API_Key`, `TRANSITOUS_CONTACT` | Les mêmes valeurs que dans `.env`, saisies dans l'interface de l'hébergeur |

**Les clés se saisissent dans l'interface de l'hébergeur (« variables d'environnement » ou « secrets »). Le fichier `.env` ne part jamais en ligne.** `IMPACT_API_Key` n'est pas utile en ligne.

Au démarrage, le serveur écrit dans son journal le nom des variables manquantes, jamais leur valeur.

### Avant d'ouvrir le site au public

- **Le dépôt.** Le PDF du portfolio (noms, comptes rendus d'entretiens) n'est plus suivi par Git, mais il reste dans l'historique : si le dépôt devient public, il faut d'abord l'en retirer ou publier un dépôt neuf.
- **Les quotas.** N'importe quel visiteur consomme les quotas gratuits d'OpenRouteService (3 000 recherches de villes et 2 000 itinéraires par jour). Le cache limite la dépense, mais rien n'empêche un abus. En cas de dépassement, le site continue de répondre avec des estimations et le signale.
- **La charge.** Le serveur web est celui fourni avec Python : il suffit pour des tests utilisateurs et une soutenance, pas pour un site très fréquenté.

### Après la mise en ligne

À vérifier sur un ordinateur **et** sur un téléphone :

1. la page d'accueil s'affiche, avec sa police ;
2. taper « gren » propose Grenoble ;
3. Paris → Lyon donne cinq options (train, car, voiture, avion, vélo ; la marche n'est pas proposée au-delà de 100 km), sans mention « Précision dégradée » ;
4. un voyage avec une étape affiche un total ;
5. la page « Méthode et limites » remplit tous ses tableaux.

Faites aussi faire une recherche à une personne extérieure à l'équipe, depuis son téléphone.

## Vie privée

### Ce que le site enregistre

- **Aucun compte, aucun cookie, aucun traceur.** Le navigateur ne charge rien d'un autre site : la police est hébergée ici, et le serveur l'interdit par un en-tête de sécurité.
- **Le journal du serveur** contient l'heure et la demande reçue (par exemple les villes et la date d'une recherche), **sans l'adresse IP du visiteur**. Il note aussi les pannes des sources.
- **Le cache** (`backend/cache/reponses.json`) garde les réponses des sources : des villes, des distances, des durées, des tracés. Une réponse est réutilisée 30 jours, sert encore de secours en cas de panne jusqu'à 90 jours, puis est effacée. Rien ne les relie à une personne.

### Ce que voient les sources

Les appels à OpenRouteService, à Transitous et au Travel Impact Model partent du serveur, pas du navigateur. Ces services reçoivent les villes ou les aéroports recherchés et l'adresse du serveur, jamais celle du visiteur.

### Ce que l'hébergeur enregistre

**À compléter une fois l'hébergeur choisi.** Un hébergeur garde en général son propre journal des visites, avec l'adresse IP, l'heure et la page demandée, pendant une durée qu'il fixe. L'équipe ne maîtrise pas ce journal. Il faudra relever, dans la documentation et la politique de confidentialité de l'hébergeur retenu :

- ce que contient ce journal ;
- combien de temps il est gardé ;
- dans quel pays il est stocké.

Ces trois réponses iront ici et dans la section « vie privée » du portfolio.

## Licences des données

Facteurs d'émission : Impact CO2 (ADEME). Tarifs des trains : SNCF Voyageurs, licence ODbL. Aéroports : OurAirports, domaine public. Itinéraires : OpenRouteService, d'après © les contributeurs d'OpenStreetMap. Horaires : Transitous. Police Manrope : licence SIL Open Font License. Le détail est sur la page « Méthode et limites ».
