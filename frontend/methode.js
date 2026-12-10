// Page « Méthode et limites » : remplit les tableaux à partir de /reference,
// c'est-à-dire des fichiers de configuration que le calcul utilise vraiment
// (facteurs d'émission, seuils des niveaux, barèmes). Rien n'est recopié ici.

// Nom affiché de chaque mode, dans l'ordre d'affichage. Rempli à partir de la liste centrale
// des modes envoyée par le serveur (modes.json) : cette page n'a pas de liste à elle.
let NOMS_MODES = {};
const NOMBRES_EN_LETTRES = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix"];

function creer(balise, texte) {
  const element = document.createElement(balise);
  if (texte !== undefined) element.textContent = texte;
  return element;
}

function nombre(valeur) {
  return valeur.toLocaleString("fr-FR", { maximumFractionDigits: 2 });
}

// Fabrique une ligne de tableau. La première cellule est l'en-tête de la ligne.
function ligne(cellules) {
  const tr = creer("tr");
  cellules.forEach((texte, rang) => {
    const cellule = creer(rang === 0 ? "th" : "td", texte);
    if (rang === 0) cellule.scope = "row";
    tr.append(cellule);
  });
  return tr;
}

// « jusqu'à 1 000 km », « de 1 000 à 2 000 km », « au-delà de 5 000 km », ou « toutes distances ».
function ecrireTranche(tranches, rang) {
  const limite = tranches[rang].jusqu_a_km;
  const debut = rang === 0 ? null : tranches[rang - 1].jusqu_a_km;
  if (debut === null && limite === null) return "Toutes distances";
  if (debut === null) return `Jusqu'à ${nombre(limite)} km`;
  if (limite === null) return `Au-delà de ${nombre(debut)} km`;
  return `De ${nombre(debut)} à ${nombre(limite)} km`;
}

function remplir(id, elements) {
  document.getElementById(id).replaceChildren(...elements);
}

function listeDe(textes) {
  return textes.map((texte) => creer("li", texte));
}

// « 2026-11-24 » -> « 24 novembre 2026 »
function ecrireJour(date) {
  return new Date(`${date}T12:00:00`).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
}

// 0,24 kg -> « 0,2 kg » ; 185,3 kg -> « 185 kg »
function ecrireKg(kg) {
  if (kg > 0 && kg < 0.05) return "Moins de 0,1 kg"; // « 0 kg » est réservé aux modes sans émission
  return `${kg.toLocaleString("fr-FR", { maximumFractionDigits: kg < 10 ? 1 : 0 })} kg`;
}

function afficher(reference) {
  NOMS_MODES = {};
  for (const mode of [...reference.modes].sort((a, b) => a.ordre - b.ordre)) NOMS_MODES[mode.id] = mode.nom;
  // « quatre modes : train, car, voiture et avion »
  const noms = Object.values(NOMS_MODES).map((nom) => nom.toLowerCase());
  const liste = noms.length > 1 ? `${noms.slice(0, -1).join(", ")} et ${noms[noms.length - 1]}` : noms[0];
  document.getElementById("liste-modes").textContent =
    `${NOMBRES_EN_LETTRES[noms.length] || noms.length} modes : ${liste}`;

  // Date de récupération des facteurs sur l'API Impact CO2
  const jour = ecrireJour(reference.facteurs_emission.releve.date);
  document.getElementById("date-facteurs").textContent = `Ils ont été récupérés le ${jour}.`;
  document.getElementById("date-facteurs-sources").textContent = `récupérés le ${jour}`;
  document.getElementById("date-facteurs-dates").textContent = `récupérés le ${jour}`;

  // Facteurs d'émission
  const facteurs = reference.facteurs_emission.modes;
  const lignesFacteurs = [];
  const notes = [];
  for (const mode of Object.keys(NOMS_MODES)) {
    const donnees = facteurs[mode];
    donnees.tranches.forEach((tranche, rang) => {
      lignesFacteurs.push(ligne([
        NOMS_MODES[mode],
        `${tranche.libelle} (${ecrireTranche(donnees.tranches, rang).toLowerCase()})`,
        nombre(tranche.facteur_g_pkm),
        // Marche et vélo : facteur nul, donc pas de fourchette.
        donnees.min_g_pkm === 0 && donnees.max_g_pkm === 0 ? "Pas de fourchette" : `${nombre(donnees.min_g_pkm)} à ${nombre(donnees.max_g_pkm)}`,
        donnees.source,
        donnees.statut.charAt(0).toUpperCase() + donnees.statut.slice(1),
      ]));
    });
    (donnees.notes || []).forEach((texte) => notes.push(`${NOMS_MODES[mode]} : ${texte}`));
  }
  remplir("tableau-facteurs", lignesFacteurs);
  remplir("facteurs-notes", listeDe(notes));

  // Réglages actifs du calcul ADEME et méthode de l'avion : lus dans methode.json.
  const methode = reference.methode;
  const options = methode.options_ademe;
  remplir("options-ademe", listeDe([
    options.construction_des_vehicules
      ? "la fabrication des véhicules est comptée ;"
      : "la fabrication des véhicules n'est pas comptée ;",
    options.trainees_de_condensation
      ? "les traînées de condensation de l'avion sont comptées."
      : "les traînées de condensation de l'avion ne sont pas comptées.",
  ]));
  document.getElementById("methode-avion-active").textContent =
    methode.co2_avion.methodes_possibles[methode.co2_avion.methode];

  // Vols de référence : les deux estimations côte à côte.
  remplir("tableau-reference", reference.trajets_reference.trajets.map((trajet) => ligne([
    `${trajet.nom} (${trajet.origine}–${trajet.destination})`,
    `${nombre(trajet.distance_km)} km`,
    `${nombre(Math.round(trajet.co2_ademe_kg))} kg (niveau ${trajet.niveau_attendu})`,
    `${nombre(Math.round(trajet.co2_tim_kg))} kg`,
  ])));

  document.getElementById("date-vols").textContent = `relevé du ${ecrireJour(reference.trajets_reference.releve_le)}`;

  // Trajets de contrôle, tous modes : CO2 et niveau de chaque mode, ou « pas d'option ».
  const controle = reference.trajets_reference.tous_modes;
  const categories = { court: "Court", moyen: "Moyen", long: "Long" };
  // En-tête : une colonne par mode de la liste centrale.
  remplir("entete-controle", ["Trajet", "Longueur", ...Object.values(NOMS_MODES)].map((texte) => {
    const cellule = creer("th", texte);
    cellule.scope = "col";
    return cellule;
  }));
  remplir("tableau-controle", controle.trajets.map((trajet) => ligne([
    trajet.nom.replace("-", " – "),
    categories[trajet.categorie] || trajet.categorie,
    ...Object.keys(NOMS_MODES).map((mode) => {
      const attendu = trajet.attendu[mode];
      if (!attendu) return "Pas d'option";
      return attendu.co2_kg === 0 ? `Aucune émission à l'usage (niveau ${attendu.niveau})` : `${ecrireKg(attendu.co2_kg)} (niveau ${attendu.niveau})`;
    }),
  ])));
  const relevesLe = `relevé du ${ecrireJour(controle.releve_le)}, pour un voyage le ${ecrireJour(controle.date_du_voyage)}`;
  document.getElementById("date-controle").textContent = relevesLe;
  document.getElementById("date-controle-dates").textContent = relevesLe;

  // Niveaux A à E
  const niveaux = reference.niveaux_co2.niveaux;
  remplir("tableau-niveaux", niveaux.map((niveau, rang) => {
    const mini = rang === 0 ? null : niveaux[rang - 1].en_dessous_de;
    let seuils = `${nombre(mini ?? 0)} et plus`;
    if (mini === null) seuils = `Moins de ${nombre(niveau.en_dessous_de)}`;
    else if (niveau.en_dessous_de !== null) seuils = `De ${nombre(mini)} à moins de ${nombre(niveau.en_dessous_de)}`;
    // Le libellé vient du fichier de configuration ; on lui met une majuscule pour le tableau.
    return ligne([niveau.lettre, niveau.libelle.charAt(0).toUpperCase() + niveau.libelle.slice(1), seuils]);
  }));

  document.getElementById("libelle-sans-emission").textContent = `« ${reference.niveaux_co2.libelle_sans_emission} »`;

  // Marche et vélo : plafonds et heures d'effort par jour, lus dans disponibilites.json.
  const reglages = reference.disponibilites.marche_et_velo;
  remplir("reglages-marche-velo", listeDe(Object.keys(NOMS_MODES).filter((mode) => reglages[mode] && reglages[mode].profil).map((mode) =>
    `${NOMS_MODES[mode]} : proposé${mode === "marche" ? "e" : ""} jusqu'à ${nombre(reglages[mode].plafond_vol_oiseau_km)} km à vol d'oiseau entre les deux villes ; jours d'étape comptés à ${nombre(reglages[mode].heures_par_jour)} h d'effort par jour.`)));
  document.getElementById("part-ferry").textContent = `${nombre(reglages.part_ferry_max * 100)} %`;

  // Attente comptée entre deux segments d'un voyage (bareme.json).
  const bareme = reference.bareme;
  document.getElementById("attente-segments").textContent =
    `${nombre(bareme.voyage.attente_entre_segments_min)} minutes par changement de segment`;
  // Voyage à plusieurs : plafond du formulaire et places par véhicule (bareme.json, conventions du projet).
  document.getElementById("voyageurs-max").textContent = nombre(bareme.groupe.voyageurs_max);
  document.getElementById("places-par-vehicule").textContent = Object.entries(bareme.groupe.places_par_vehicule)
    .map(([mode, places]) => `${nombre(places)} places par ${(NOMS_MODES[mode] || mode).toLowerCase()}, conducteur compris`).join(" ; ");

  // Budget carbone annuel : la ligne n'apparaît que si la configuration donne la valeur et sa source.
  const budget = reference.budget_carbone;
  if (typeof budget.valeur_kg_par_an === "number" && budget.source) {
    document.getElementById("budget-carbone").textContent =
      `le trajet est rapporté à un budget de ${nombre(budget.valeur_kg_par_an)} kg de CO₂e par personne et par an. Source : ${budget.source}`;
    document.getElementById("ligne-budget").hidden = false;
  }

  // Barème de distance et de durée
  // Les modes dont la distance et la durée ont un repli par barème (détour et vitesse), dans l'ordre du fichier.
  const avecBareme = Object.keys(bareme.modes).filter((mode) => NOMS_MODES[mode] && bareme.modes[mode].coefficient_detour !== undefined);
  remplir("tableau-bareme", avecBareme.map((mode) => ligne([
    NOMS_MODES[mode],
    `× ${nombre(bareme.modes[mode].coefficient_detour)}`,
    `${nombre(bareme.modes[mode].vitesse_km_h)} km/h`,
  ])));
  const avion = bareme.modes.avion;
  remplir("hypotheses-avion", listeDe([
    `Valeurs utilisées : le temps en voiture entre la ville et l'aéroport (OpenRouteService ; à défaut ${nombre(avion.temps_acces_aeroport_min)} min par trajet), ${nombre(avion.temps_aeroport_min)} min d'aéroport, ${nombre(avion.temps_decollage_atterrissage_min)} min de décollage et d'atterrissage, ${nombre(avion.vitesse_km_h)} km/h en vol.`,
    ...bareme.duree_avion.hypotheses,
  ]));

  // Hypothèses du projet : la valeur est lue dans la configuration, la raison et l'appui sont écrits ici.
  // Colonnes : hypothèse, valeur utilisée, raison du choix, appui (« Sans source » quand il n'y en a pas).
  const dispo = reference.disponibilites;
  const seuils = reference.niveaux_co2.niveaux.filter((niveau) => niveau.en_dessous_de !== null)
    .map((niveau) => nombre(niveau.en_dessous_de)).join(", ");
  const trains = facteurs.train.tranches.map((tranche) => `${tranche.libelle}, ${nombre(tranche.facteur_g_pkm)} g`).join(" ; ");
  const plafonds = Object.keys(NOMS_MODES).filter((mode) => reglages[mode] && reglages[mode].profil);
  remplir("tableau-hypotheses", [
    ["CO₂ de l'avion calculé comme les autres modes",
      methode.co2_avion.methode === "ademe" ? "Distance × facteur ADEME" : "Valeur du Travel Impact Model",
      "Une comparaison homogène : la même formule et la même source de facteurs pour tous les modes.",
      "Décision de l'équipe du 24 novembre 2026. Facteur : ADEME."],
    ["Traînées de condensation de l'avion",
      options.trainees_de_condensation ? "Comptées" : "Non comptées",
      "C'est le réglage par défaut du facteur de l'ADEME.",
      "Décision de l'équipe du 10 décembre 2026. Facteur : ADEME."],
    ["Fabrication des véhicules",
      options.construction_des_vehicules ? "Comptée" : "Non comptée",
      "Le même périmètre pour tous les modes : les émissions du trajet seulement.",
      "Réglage du service Impact CO2 (ADEME)."],
    ["Un seul facteur pour tous les trains",
      trains,
      "Le site ne sait pas quel train circule sur un trajet : il applique partout le même facteur.",
      "Facteur : ADEME. Choix du train : sans source."],
    ["Fourchette autour du CO₂",
      "Bornes du tableau des facteurs",
      "Rappeler que la valeur est une estimation.",
      "Ordres de grandeur de l'ADEME repris du dossier du projet ; pour le car, écart avec et sans fabrication."],
    ["Seuils des niveaux A à E",
      `${seuils} g par passager et par km`,
      "Séparer les ordres de grandeur des modes comparés.",
      "Sans source."],
    ["Phrase de comparaison",
      "« N fois moins » à partir du double ; « à peu près autant » sous 5 % d'écart",
      "Une phrase courte, qui n'exagère pas un petit écart.",
      "Sans source."],
    ["Avion non proposé sur un trajet court",
      `En dessous de ${nombre(dispo.avion.distance_min_km)} km à vol d'oiseau`,
      "Ne pas proposer un vol là où il n'en existe en général pas.",
      "Sans source."],
    ["Aéroports d'une ville",
      `Jusqu'à ${nombre(dispo.avion.nombre_max)}, à moins de ${nombre(dispo.avion.rayon_km)} km ; seulement les grands au-delà de ${nombre(dispo.avion.grands_seulement_au_dela_km)} km de vol`,
      "Le site ne sait pas de quel aéroport partent les vols : il liste ceux qui sont plausibles.",
      "Essais sur Londres et New York. Classement des aéroports : OurAirports."],
    ["Paire de calcul de l'avion",
      `La plus longue piste parmi les aéroports à ${nombre(dispo.avion.paire_de_calcul_ecart_km)} km de plus, au maximum, que le plus proche`,
      "La longueur de piste est un indice de l'aéroport principal, pas une mesure du trafic.",
      "Pistes : OurAirports. Règle : sans source."],
    ["« Probablement avec escale »",
      `Valeur du Travel Impact Model supérieure à ${nombre(dispo.avion.rapport_escale)} fois le facteur ADEME sans traînées`,
      "Une valeur très élevée pour la distance fait penser à un détour.",
      "Calé sur cinq trajets relevés le 9 décembre 2026."],
    ["Durée de l'avion",
      `${nombre(avion.temps_aeroport_min)} min d'aéroport, ${nombre(avion.temps_decollage_atterrissage_min)} min de décollage et d'atterrissage, ${nombre(avion.vitesse_km_h)} km/h en vol`,
      "Aucune source d'horaires de vols : la durée est une estimation, pour un vol direct.",
      "Calé sur deux durées de vol citées de mémoire. Sans source."],
    ["Temps pour rejoindre la gare ou l'arrêt",
      `${nombre(dispo.transitous.approche_max_min)} min au plus`,
      "Avec moins, un train pouvait manquer selon le point de départ dans la ville.",
      "Essai du 9 décembre 2026 sur Madrid."],
    ["Trajet appelé « train » ou « car »",
      `Plus de ${nombre(dispo.transitous.part_minimale_du_mode * 100)} % du temps passé dans des véhicules`,
      "Nommer le trajet d'après son mode principal.",
      "Sans source."],
    ["Horaires publiés à l'avance",
      `${nombre(dispo.transitous.horizon_jours)} jours`,
      "Au-delà, les horaires sont incomplets : le site prend le même jour de la semaine, à une date plus proche.",
      "Mesuré le 9 décembre 2026 sur Paris–Lyon, en train."],
    ...plafonds.map((mode) => [
      `${NOMS_MODES[mode]} : distance maximale`,
      `${nombre(reglages[mode].plafond_vol_oiseau_km)} km à vol d'oiseau`,
      "Garder ce mode pour les trajets qu'un voyageur au long cours peut envisager.",
      "Sans source."]),
    ...plafonds.map((mode) => [
      `${NOMS_MODES[mode]} : jours d'étape`,
      `${nombre(reglages[mode].heures_par_jour)} h d'effort par jour`,
      "Traduire un temps d'effort en journées ; ni les pauses, ni les nuits, ni le relief ne sont comptés.",
      "Sans source."]),
    ["Marche et vélo : part de ferry",
      `${nombre(reglages.part_ferry_max * 100)} % de la distance au plus`,
      "Le site ne compte ni le CO₂ ni le prix du ferry.",
      "Sans source."],
    ["Attente entre deux segments d'un voyage",
      `${nombre(bareme.voyage.attente_entre_segments_min)} min`,
      "Une seule valeur, pour rester simple.",
      "Sans source."],
    ["Places par voiture, conducteur compris",
      Object.values(bareme.groupe.places_par_vehicule).map((places) => nombre(places)).join(", "),
      "Répartir le prix et le CO₂ d'une voiture entre les voyageurs.",
      "Décision de l'équipe du 10 décembre 2026. Sans source."],
    ["« Le moins cher »",
      "Compare le milieu des fourchettes de prix",
      "Un prix indicatif est une fourchette : il faut un seul chiffre pour comparer.",
      "Sans source."],
    ["Barème de repli (distance, durée)",
      "Tableau « Barème de repli »",
      "Donner un ordre de grandeur quand une source ne répond pas ; l'option le dit.",
      "Calé sur Paris–Lyon ; marche et vélo sur trois itinéraires mesurés le 9 décembre 2026."],
    ["Barème de prix",
      "Tableau « Barème de prix »",
      "Aucune source de prix réels, hors grille SNCF : les prix sont des fourchettes indicatives.",
      "Carburant relevé le 12 novembre 2026 ; consommation et péages sans relevé ; train calé sur Paris–Lyon ; car et avion sans relevé."],
  ].map(ligne));

  // Barème de prix
  const prix = reference.bareme_prix.modes;
  const lignesPrix = [];
  const blocsHypotheses = [];
  for (const mode of Object.keys(NOMS_MODES)) {
    prix[mode].tranches.forEach((tranche, rang) => {
      lignesPrix.push(ligne([
        NOMS_MODES[mode],
        ecrireTranche(prix[mode].tranches, rang),
        tranche.prix_max_eur_km === 0 ? "Gratuit" : `${nombre(tranche.prix_min_eur_km)} € par km`,
        tranche.prix_max_eur_km === 0 ? "Gratuit" : `${nombre(tranche.prix_max_eur_km)} € par km`,
      ]));
    });
    const liste = creer("ul");
    liste.className = "liste";
    liste.append(...listeDe(prix[mode].hypotheses));
    blocsHypotheses.push(creer("h4", NOMS_MODES[mode]), liste);
  }
  remplir("tableau-prix", lignesPrix);
  remplir("hypotheses-prix", blocsHypotheses);
}

async function charger() {
  try {
    const reponse = await fetch("/reference");
    if (!reponse.ok) throw new Error(`HTTP ${reponse.status}`);
    afficher(await reponse.json());
  } catch (erreur) {
    // Le texte de la page reste lisible ; seuls les tableaux manquent, et on le dit.
    // Le détail part dans la console du navigateur (F12) : ce peut être le serveur arrêté,
    // ou une erreur de cette page (constaté le 2026-12-09 : deux tableaux restaient vides).
    console.error("Tableaux de la page Méthode non remplis :", erreur);
    document.querySelectorAll("tbody td[colspan]").forEach((cellule) => {
      cellule.textContent = "Valeurs indisponibles pour le moment. Rechargez la page dans une minute.";
    });
  }
}

charger();
