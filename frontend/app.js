// Page de comparaison : vérifie le formulaire, interroge /comparer et affiche les options.
//
// Fonctionnement : le formulaire recharge la page avec ?depart=…&arrivee=…&date=…
// (et etape1=…, etape2=… s'il y a des étapes). Au chargement, si ces paramètres sont
// dans l'adresse, on lance la comparaison.
//
// L'adresse de la page décrit tout le voyage affiché : après la recherche, elle est
// complétée par la position de chaque ville (depart_point…) et par le mode choisi pour
// chaque segment (mode1, mode2…). C'est le lien partageable : l'ouvrir relance la
// recherche et rétablit les modes. Elle ne contient aucune donnée personnelle.
//
// Un voyage est une suite de segments : Paris → Barcelone → Madrid en compte deux.
// Pour chaque segment, le serveur renvoie les options ; l'utilisateur en choisit une
// par segment et la page additionne le prix, la durée et le CO₂.
//
// Sécurité : les textes reçus du serveur sont toujours insérés avec « textContent »,
// jamais avec « innerHTML » (ils viennent de services extérieurs).

// Modes de transport : nom, article, précision sur la durée et pictogramme de chacun.
// Cette page n'a pas de liste à elle : le serveur envoie la liste centrale (modes.json)
// avec chaque réponse, dans l'ordre d'affichage. Voir enregistrerModes.
let MODES = {};
// Pictogrammes décoratifs (le nom du mode est toujours écrit à côté).
let PICTOS = {};

// Range la liste des modes reçue du serveur : MODES["train"] = { nom, article, note }.
// L'ordre des clés est l'ordre d'affichage des cartes.
function enregistrerModes(liste) {
  MODES = {};
  PICTOS = {};
  for (const mode of [...liste].sort((a, b) => a.ordre - b.ordre)) {
    MODES[mode.id] = { nom: mode.nom, article: mode.article, note: mode.note_duree, trait: mode.trait };
    PICTOS[mode.id] = mode.pictogramme;
  }
}

// Les trois raccourcis d'un voyage, dans l'ordre d'affichage (mêmes noms que le serveur).
const RACCOURCIS = { moins_emetteur: "Le moins émetteur", plus_rapide: "Le plus rapide", moins_cher: "Le moins cher" };

// 5 étapes au plus entre le départ et l'arrivée, soit 6 segments (même plafond que le serveur).
const ETAPES_MAX = 5;

const formulaire = document.getElementById("recherche");
// Tous les champs du formulaire, par nom. Les étapes (etape1, etape2…) s'y ajoutent.
const champs = {
  depart: document.getElementById("depart"),
  arrivee: document.getElementById("arrivee"),
  date: document.getElementById("date"),
  voyageurs: document.getElementById("voyageurs"),
};
const etat = document.getElementById("etat");
const encartErreur = document.getElementById("erreur");
// Zone du formulaire où l'on demande « quelle ville ? » quand un nom en désigne plusieurs.
const zoneChoix = document.getElementById("choix-lieux");
const boutonAjouter = document.getElementById("ajouter-etape");
const champArrivee = document.getElementById("champ-arrivee");
const choixDuTri = document.getElementById("tri");

// --- Petits outils ---

// Fabrique un élément : creer("p", "meta", "texte").
function creer(balise, classe, texte) {
  const element = document.createElement(balise);
  if (classe) element.className = classe;
  if (texte !== undefined) element.textContent = texte;
  return element;
}

// La date du jour au format AAAA-MM-JJ, à l'heure de l'utilisateur.
function aujourdhui() {
  const jour = new Date();
  const deux = (nombre) => String(nombre).padStart(2, "0");
  return `${jour.getFullYear()}-${deux(jour.getMonth() + 1)}-${deux(jour.getDate())}`;
}

function nombre(valeur, decimales = 0) {
  return valeur.toLocaleString("fr-FR", { maximumFractionDigits: decimales });
}

// 272 minutes -> « 4 h 32 »
function ecrireDuree(minutes) {
  const total = Math.round(minutes);
  const heures = Math.floor(total / 60);
  const reste = total % 60;
  if (heures === 0) return `${reste} min`;
  return `${nombre(heures)} h ${String(reste).padStart(2, "0")}`;
}

// En dessous de 10 kg, on garde une décimale (1,0 kg pour le train).
// Une très petite valeur (un train sur 18 km : 0,04 kg) ne s'écrit pas « 0 kg » : zéro est
// réservé aux modes qui n'émettent vraiment rien à l'usage (marche, vélo).
function ecrireKg(kg) {
  if (kg > 0 && kg < 0.05) return "moins de 0,1 kg";
  return `${nombre(kg, kg < 10 ? 1 : 0)} kg`;
}

// Émissions à afficher en grand. Zéro s'écrit en mots : « 0,0 kg CO₂e » se lirait comme une erreur.
function ecrireCo2(kg) {
  if (kg === 0) return "Aucune émission à l'usage";
  const texte = `${ecrireKg(kg)} CO₂e`;
  return texte.charAt(0).toUpperCase() + texte.slice(1); // « Moins de 0,1 kg CO₂e »
}

// Fourchette de prix. Un prix de 0 à 0 est un vrai « gratuit », pas une fourchette « 0 à 0 € ».
function ecrirePrix(mini, maxi, unite = "€") {
  return mini === 0 && maxi === 0 ? "Gratuit" : `${nombre(mini)} à ${nombre(maxi)} ${unite}`;
}

// Phrase sur la fourchette d'incertitude du CO₂. Renvoie null quand il n'y a rien à dire :
// une valeur nulle n'a pas de fourchette (« 0 kg à 0 kg » n'apprend rien).
function ecrireFourchette(incertitude, texteSiAbsente) {
  if (!incertitude) return texteSiAbsente;
  if (incertitude[0] === 0 && incertitude[1] === 0) return null;
  return `Fourchette${enGroupe() ? " pour le groupe" : ""} : ${ecrireKg(incertitude[0])} à ${ecrireKg(incertitude[1])} selon les hypothèses`;
}

// --- Nombre de voyageurs ---
// Chaque option porte ses valeurs par personne (prix_min, co2_kg…) et, dans « groupe », les
// mêmes valeurs pour tout le groupe : c'est le serveur qui les calcule (backend/groupe.py).
// Avec un seul voyageur, les deux sont égales et l'affichage ne parle que d'une personne.
let VOYAGEURS = 1; // nombre de voyageurs de la réponse affichée
const VOYAGEURS_MAX = 9; // même plafond que le serveur

function enGroupe() {
  return VOYAGEURS > 1;
}

// Valeurs d'une option (ou d'un total) pour tout le groupe.
function duGroupe(valeurs) {
  return valeurs.groupe || valeurs;
}

// « 1 personne », « 3 voyageurs ».
function ecrireVoyageurs() {
  return enGroupe() ? `${VOYAGEURS} voyageurs` : "1 personne";
}

function ecrireDate(date) {
  const jour = new Date(`${date}T12:00:00`);
  return jour.toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
}

// « 2026-11-24 » -> « 24 novembre 2026 »
function ecrireJour(date) {
  return new Date(`${date}T12:00:00`).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
}

// Une valeur est une estimation quand sa source est un barème ou un repli.
function estEstimee(source) {
  return /barème|repli/i.test(source || "");
}

// --- Lieux du voyage : départ, étapes, arrivée ---

// Noms des étapes présentes dans le formulaire : ["etape1", "etape2"…].
function nomsDesEtapes() {
  return Object.keys(champs).filter((nom) => nom.startsWith("etape")).sort();
}

// Noms de tous les champs de ville, dans l'ordre du voyage.
function nomsDesVilles() {
  return ["depart", ...nomsDesEtapes(), "arrivee"];
}

// « de départ », « de l'étape 2 », « d'arrivée » : pour les questions et les messages.
function roleDuLieu(nom) {
  if (nom === "depart") return "de départ";
  if (nom === "arrivee") return "d'arrivée";
  return `de l'étape ${nom.replace("etape", "")}`;
}

// --- Formulaire ---

function montrerErreurChamp(nom, message) {
  const champ = champs[nom];
  const zone = document.getElementById(`erreur-${nom}`);
  if (message) {
    champ.setAttribute("aria-invalid", "true");
    zone.textContent = `Erreur : ${message}`;
    zone.hidden = false;
  } else {
    champ.removeAttribute("aria-invalid");
    zone.textContent = "";
    zone.hidden = true;
  }
}

// Renvoie le premier champ en erreur, ou null si tout est correct.
function verifierFormulaire() {
  const erreurs = { depart: champs.depart.value.trim() ? "" : "Renseignez une ville de départ." };
  for (const nom of nomsDesEtapes()) {
    erreurs[nom] = champs[nom].value.trim() ? "" : "Renseignez cette étape, ou retirez-la.";
  }
  erreurs.arrivee = champs.arrivee.value.trim() ? "" : "Renseignez une ville d'arrivée.";
  erreurs.date = "";
  if (!champs.date.value) {
    erreurs.date = "Choisissez la date du voyage.";
  } else if (champs.date.value < aujourdhui()) {
    erreurs.date = "Cette date est déjà passée.";
  }
  // Voyageurs : un nombre entier de 1 à 9 (le serveur applique la même règle).
  const voyageurs = champs.voyageurs.value.trim();
  erreurs.voyageurs = /^[1-9]$/.test(voyageurs) ? "" : `Indiquez un nombre de voyageurs entre 1 et ${VOYAGEURS_MAX}, en chiffres.`;
  let premier = null;
  for (const nom of Object.keys(erreurs)) {
    montrerErreurChamp(nom, erreurs[nom]);
    if (erreurs[nom] && !premier) premier = champs[nom];
  }
  // Si une question « quelle ville ? » est affichée, il faut y avoir répondu.
  for (const groupe of zoneChoix.querySelectorAll("fieldset")) {
    const manque = !groupe.querySelector("input:checked");
    const message = groupe.querySelector(".message-erreur");
    message.textContent = manque ? "Erreur : choisissez une ville dans la liste." : "";
    message.hidden = !manque;
    if (manque && !premier) premier = groupe.querySelector("input");
  }
  return premier;
}

// --- Choix de la ville ---
//
// Deux façons de désigner une ville sans ambiguïté :
// 1. la choisir dans le menu proposé pendant la frappe ;
// 2. si on a tapé un nom porté par plusieurs villes, répondre à la question posée ensuite.
// Dans les deux cas, le champ reçoit le nom complet (« Brest, Finistère, France ») et un
// champ caché garde la position de la ville, envoyée au serveur avec la recherche.

// Villes proposées pour chaque champ : nom complet -> lieu.
const propositions = { depart: new Map(), arrivee: new Map() };
const minuteries = {};
const LETTRES_MINIMUM = 3; // même valeur que côté serveur
const ATTENTE_MS = 350; // on attend une pause dans la frappe avant d'interroger le serveur

function oublierPosition(nom) {
  zoneChoix.querySelectorAll(`input[name="${nom}_point"]`).forEach((element) => element.remove());
}

// Garde la position de la ville choisie (« longitude,latitude ») dans un champ caché.
function memoriserPosition(nom, position) {
  oublierPosition(nom);
  const cache = creer("input");
  cache.type = "hidden";
  cache.name = `${nom}_point`;
  cache.value = position;
  zoneChoix.append(cache);
}

function positionMemorisee(nom) {
  const cache = zoneChoix.querySelector(`input[name="${nom}_point"]`);
  return cache ? cache.value : null;
}

function oublierQuestion(nom) {
  zoneChoix.querySelectorAll(`fieldset[data-champ="${nom}"]`).forEach((element) => element.remove());
}

// Demande au serveur les villes qui commencent par le texte tapé, et remplit le menu.
async function chargerPropositions(nom, texte) {
  let lieux;
  try {
    const reponse = await (await fetch(`/lieux?texte=${encodeURIComponent(texte)}`)).json();
    lieux = reponse.lieux;
    // Le service qui propose les villes est en panne : on le dit, au lieu d'un menu vide sans explication.
    document.getElementById("menu-indisponible").hidden = !reponse.indisponible;
  } catch (erreur) {
    return; // pas de propositions : on peut toujours taper le nom en entier
  }
  // Les réponses peuvent arriver dans le désordre : on ignore celle d'un texte déjà modifié
  // (ou d'un champ retiré entre-temps).
  if (!champs[nom] || champs[nom].value.trim() !== texte) return;
  propositions[nom] = new Map(lieux.map((lieu) => [lieu.nom, lieu]));
  const menu = document.getElementById(`propositions-${nom}`);
  menu.replaceChildren(...lieux.map((lieu) => {
    const ligne = creer("option");
    ligne.value = lieu.nom; // ville, région, pays
    return ligne;
  }));
}

// À chaque modification d'un champ de ville (frappe, ou choix dans le menu).
function surSaisie(nom) {
  oublierQuestion(nom); // le nom a changé : l'ancienne question ne vaut plus
  clearTimeout(minuteries[nom]);
  const texte = champs[nom].value.trim();
  const lieu = propositions[nom].get(texte);
  if (lieu) {
    memoriserPosition(nom, `${lieu.lon},${lieu.lat}`); // ville choisie dans le menu
    return;
  }
  oublierPosition(nom);
  if (texte.length >= LETTRES_MINIMUM) {
    minuteries[nom] = setTimeout(() => chargerPropositions(nom, texte), ATTENTE_MS);
  }
}

for (const nom of ["depart", "arrivee"]) {
  champs[nom].addEventListener("input", () => surSaisie(nom));
}

// Pose la question : un groupe de boutons radio par champ ambigu.
function afficherChoix(aPreciser) {
  for (const [nom, lieux] of Object.entries(aPreciser)) {
    oublierQuestion(nom);
    const groupe = creer("fieldset", "choix");
    groupe.dataset.champ = nom;
    groupe.setAttribute("aria-describedby", `erreur-choix-${nom}`);
    groupe.append(creer("legend", "", `Plusieurs villes s'appellent « ${champs[nom].value.trim()} ». Laquelle est votre ville ${roleDuLieu(nom)} ?`));
    lieux.forEach((lieu, rang) => {
      const ligne = creer("div", "choix-ligne");
      const bouton = creer("input");
      bouton.type = "radio";
      bouton.name = `choix-${nom}`;
      bouton.id = `choix-${nom}-${rang}`;
      // Rattaché à aucun formulaire : la réponse n'est pas envoyée telle quelle,
      // c'est le nom complet et la position (ci-dessous) qui partent.
      bouton.setAttribute("form", "aucun-formulaire");
      bouton.addEventListener("change", () => {
        champs[nom].value = lieu.nom; // le champ affiche la ville retenue
        memoriserPosition(nom, `${lieu.lon},${lieu.lat}`);
      });
      const etiquette = creer("label", "", lieu.nom); // ville, région, pays
      etiquette.htmlFor = bouton.id;
      ligne.append(bouton, etiquette);
      groupe.append(ligne);
    });
    const message = creer("p", "message-erreur");
    message.id = `erreur-choix-${nom}`;
    message.hidden = true;
    groupe.append(message);
    zoneChoix.append(groupe);
  }
  document.getElementById("resultats").hidden = true;
  etat.textContent = "Plusieurs villes portent ce nom : précisez laquelle, puis relancez la comparaison.";
  zoneChoix.querySelector("fieldset input").focus(); // amène le clavier sur la question
}

// --- Étapes : ajouter et retirer des lieux entre le départ et l'arrivée ---

// Ce que contiennent les champs d'étape en ce moment : [{ nom, point }, …].
function lireEtapes() {
  return nomsDesEtapes().map((nom) => ({ nom: champs[nom].value, point: positionMemorisee(nom) }));
}

// Fabrique le champ d'une étape, sur le modèle des champs « Départ » et « Arrivée ».
function construireChampEtape(numero, etape) {
  const nom = `etape${numero}`;
  const bloc = creer("div", "champ champ-etape");
  const etiquette = creer("label", "", `Étape ${numero}`);
  etiquette.htmlFor = nom;

  const ligne = creer("div", "champ-ligne");
  const champ = creer("input");
  champ.id = nom;
  champ.name = nom;
  champ.type = "text";
  champ.autocomplete = "off";
  champ.placeholder = "Ville où vous passez";
  champ.value = etape.nom;
  champ.setAttribute("list", `propositions-${nom}`);
  champ.setAttribute("aria-describedby", `aide-villes erreur-${nom}`);
  champ.addEventListener("input", () => surSaisie(nom));

  const retirer = creer("button", "bouton-retirer", "Retirer");
  retirer.type = "button";
  retirer.setAttribute("aria-label", `Retirer l'étape ${numero}`);
  retirer.addEventListener("click", () => {
    const etapes = lireEtapes();
    etapes.splice(numero - 1, 1);
    dessinerEtapes(etapes);
    etat.textContent = `Étape ${numero} retirée. ${etapes.length} étape${etapes.length > 1 ? "s" : ""} entre le départ et l'arrivée.`;
    boutonAjouter.focus(); // le bouton cliqué a disparu : on garde le clavier dans le formulaire
  });
  ligne.append(champ, retirer);

  const menu = creer("datalist");
  menu.id = `propositions-${nom}`;
  const erreur = creer("p", "message-erreur");
  erreur.id = `erreur-${nom}`;
  erreur.hidden = true;
  bloc.append(etiquette, ligne, menu, erreur);

  champs[nom] = champ;
  propositions[nom] = new Map();
  if (etape.point) memoriserPosition(nom, etape.point);
  return bloc;
}

// Redessine toutes les étapes à partir d'une liste : c'est ce qui les renumérote
// proprement (etape1, etape2…) quand on en retire une au milieu.
function dessinerEtapes(etapes) {
  for (const nom of nomsDesEtapes()) {
    oublierPosition(nom);
    oublierQuestion(nom);
    clearTimeout(minuteries[nom]);
    delete champs[nom];
    delete propositions[nom];
  }
  formulaire.querySelectorAll(".champ-etape").forEach((bloc) => bloc.remove());
  etapes.forEach((etape, rang) => champArrivee.before(construireChampEtape(rang + 1, etape)));
  // Au plafond, le bouton est désactivé et dit pourquoi.
  boutonAjouter.disabled = etapes.length >= ETAPES_MAX;
  document.getElementById("aide-etapes").textContent = etapes.length >= ETAPES_MAX
    ? `Vous avez atteint le maximum de ${ETAPES_MAX} étapes.`
    : `Facultatif : jusqu'à ${ETAPES_MAX} étapes entre le départ et l'arrivée.`;
}

boutonAjouter.addEventListener("click", () => {
  const etapes = lireEtapes();
  if (etapes.length >= ETAPES_MAX) return;
  etapes.push({ nom: "", point: null });
  dessinerEtapes(etapes);
  etat.textContent = `Étape ${etapes.length} ajoutée.`;
  champs[`etape${etapes.length}`].focus();
});

formulaire.addEventListener("submit", (evenement) => {
  const premierChampEnErreur = verifierFormulaire();
  if (premierChampEnErreur) {
    evenement.preventDefault(); // on reste sur la page
    premierChampEnErreur.focus(); // le lecteur d'écran lit le champ et son message
  }
  // Sinon on laisse le navigateur recharger la page avec les paramètres dans l'adresse.
});

// --- Affichage d'une option ---

function construirePicto(mode) {
  const pastille = creer("span", "picto");
  pastille.setAttribute("aria-hidden", "true");
  // Le dessin vient de notre fichier modes.json, pas d'un service extérieur, et le serveur
  // n'y accepte que des formes simples (backend/modes.py) : innerHTML est sûr ici.
  pastille.innerHTML = `<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${PICTOS[mode] || ""}</svg>`;
  return pastille;
}

function construireLettre(lettre) {
  const pastille = creer("span", `lettre lettre-${lettre.toLowerCase()}`, lettre);
  pastille.setAttribute("aria-hidden", "true"); // le niveau est aussi écrit en toutes lettres à côté
  return pastille;
}

// Une ligne « nom → valeur » de la carte.
function construireValeur(nom, contenu) {
  const ligne = creer("div", "valeur");
  ligne.append(creer("dt", "", nom));
  const valeur = creer("dd");
  valeur.append(...contenu);
  ligne.append(valeur);
  return ligne;
}

// Petite échelle A à E : seul le niveau de l'option est en couleur vive et bordé.
// Elle est décorative pour un lecteur d'écran : le niveau est écrit en toutes lettres juste au-dessus.
function construireEchelle(niveauActif, niveaux) {
  const echelle = creer("div", "mini-echelle");
  echelle.setAttribute("aria-hidden", "true");
  for (const niveau of niveaux) {
    const actif = niveau.lettre === niveauActif;
    echelle.append(creer("span", `lettre mini lettre-${niveau.lettre.toLowerCase()}${actif ? "" : " inactif"}`, niveau.lettre));
  }
  return echelle;
}

// Part du budget carbone annuel : le pourcentage est écrit, la barre ne fait que l'illustrer.
function construireBudget(part, budget) {
  const bloc = creer("div", "budget");
  let pourcentage = `${nombre(part, part < 10 ? 1 : 0)} %`;
  if (part < 0.1) pourcentage = "Moins de 0,1 %"; // sinon un petit trajet en train afficherait « 0 % »
  const texte = part > 100
    ? `Dépasse le budget carbone annuel : ${nombre(part)} % d'un budget de ${nombre(budget.valeur_kg_par_an)} kg`
    : `${pourcentage} d'un budget carbone annuel de ${nombre(budget.valeur_kg_par_an)} kg`;
  bloc.append(creer("span", "precision", texte));
  const barre = creer("div", "budget-barre");
  barre.setAttribute("aria-hidden", "true");
  const remplissage = creer("div", "budget-remplissage");
  remplissage.style.width = `${Math.min(part, 100)}%`;
  barre.append(remplissage);
  bloc.append(barre);
  return bloc;
}

// Nom court d'une source, à afficher sous la valeur : « Transitous (cache du …) » -> « Transitous ».
// Le texte complet reste dans « Sources des valeurs ».
function sourceCourte(source) {
  if (!source) return "non précisée";
  return source.replace(/ \(cache du [^)]*\)/, "").split(/, | : /)[0];
}

// Décrit le trajet retenu par la source (train et car) : « De Paris Gare de Lyon à Lyon Part-Dieu,
// direct, départ à 06:46 (heure de Paris), horaires du 16 décembre 2026 ». Renvoie null s'il n'est pas connu.
function decrireTrajet(trajet) {
  if (!trajet || !trajet.depart || !trajet.arrivee) return null;
  const morceaux = [`De ${trajet.depart} à ${trajet.arrivee}`];
  if (trajet.correspondances === 0) morceaux.push("direct");
  else if (trajet.correspondances > 0) morceaux.push(`${trajet.correspondances} correspondance${trajet.correspondances > 1 ? "s" : ""}`);
  if (trajet.heure_depart) {
    // L'heure arrive en temps universel : on l'écrit à l'heure de Paris, et on le dit.
    const heure = new Date(trajet.heure_depart).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris" });
    morceaux.push(`départ de la ${trajet.arret === "arrêt" ? "gare routière" : "gare"} à ${heure} (heure de Paris)`);
  }
  // Le reste du trajet peut se faire en métro, en bus ou en RER : on le dit quand c'est long.
  if (trajet.autres_transports_min >= 30) morceaux.push(`plus ${ecrireDuree(trajet.autres_transports_min)} dans d'autres transports (bus, métro, RER) avant ou après`);
  if (trajet.date_des_horaires) morceaux.push(`horaires du ${ecrireJour(trajet.date_des_horaires)}`);
  return `${morceaux.join(", ")}. C'est le trajet le plus rapide de la journée, pas une réservation.`;
}

// --- Une option = une ligne (chantier 4a) ---
// La ligne ne montre que l'essentiel : mode, badge, une précision courte, une alerte en
// quelques mots, puis prix, durée et CO₂, alignés d'une ligne à l'autre. Tout le reste
// (échelle, comparaison, remarques complètes, aéroports…) est dans le détail, à la demande.

// Alertes à garder visibles sur la ligne. Le serveur n'envoie que des phrases complètes
// (« remarques ») : on reconnaît ici les plus importantes à leur début, et on les résume.
// Une remarque qui n'est pas dans cette liste reste lisible, en entier, dans le détail.
const ALERTES = [
  [/^Précision dégradée/, "Précision dégradée"],
  [/^Horaires pas encore publiés/, "Horaires pas encore publiés"],
  [/grille SNCF/, "Horaires non trouvés"],
  [/^Probablement avec escale/, "Probablement avec escale"],
  [/vol à vérifier|^Vol direct non vérifié/i, "Vol à vérifier"],
  [/ferry/i, "Comprend un ferry"],
];

function alertesCourtes(option) {
  const trouvees = [];
  for (const remarque of option.remarques || []) {
    const alerte = ALERTES.find(([motif]) => motif.test(remarque));
    if (alerte && !trouvees.includes(alerte[1])) trouvees.push(alerte[1]);
  }
  return trouvees;
}

// Petit triangle d'avertissement : il double le mot, il ne le remplace pas.
function construireAlerte(texte) {
  const alerte = creer("span", "alerte");
  alerte.innerHTML = '<svg aria-hidden="true" width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M7 1.5 13 12.5H1Z"/><path d="M7 5.5v3.2M7 10.6v.1"/></svg>';
  alerte.append(texte);
  return alerte;
}

// La note d'un mode (« Une personne à bord, voiture thermique »). À plusieurs, pour un mode
// compté par véhicule, elle est remplacée par le nombre de voyageurs et de véhicules.
function noteDuMode(option) {
  const vehicules = enGroupe() && option.groupe ? option.groupe.vehicules : null;
  return vehicules ? `${VOYAGEURS} voyageurs dans ${vehicules} véhicule${vehicules > 1 ? "s" : ""}` : MODES[option.mode].note;
}

// La précision courte d'une ligne, d'après ce que l'option contient :
// gares et correspondances (train, car), aéroports de calcul (avion), jours d'étape
// (marche, vélo), sinon la distance et la note du mode (voiture).
function precisionCourte(option) {
  const distance = `${nombre(option.distance_km)} km${estEstimee(option.source.distance) ? " (estimation)" : ""}`;
  const trajet = option.trajet;
  if (trajet && trajet.depart && trajet.arrivee) {
    const correspondances = trajet.correspondances === 0 ? "direct"
      : trajet.correspondances > 0 ? `${trajet.correspondances} correspondance${trajet.correspondances > 1 ? "s" : ""}` : null;
    return [`${trajet.depart} → ${trajet.arrivee}`, correspondances, distance].filter(Boolean).join(" · ");
  }
  if (option.aeroports && option.aeroports.paire_de_calcul) {
    return `${option.aeroports.paire_de_calcul.join(" → ")} · ${distance} · trajets vers l'aéroport compris`;
  }
  if (option.effort) {
    const jours = option.effort.jours;
    return `${distance} · ${jours ? `environ ${nombre(jours)} jour${jours > 1 ? "s" : ""} d'étape` : "moins d'une journée d'effort"}`;
  }
  return `${distance} · ${noteDuMode(option).toLowerCase()}`;
}

// « Mesuré » ou « estimé » : ce que le détail garde de la provenance de chaque valeur.
// Le nom des sources, lui, est sur la page « Méthode et limites ».
function natureDesValeurs(option) {
  const gratuit = option.prix_min === 0 && option.prix_max === 0;
  let distance = "mesurée sur l'itinéraire";
  if (estEstimee(option.source.distance)) distance = "estimée";
  else if (/vol d'oiseau/i.test(option.source.distance || "")) distance = "mesurée à vol d'oiseau, entre les deux aéroports de calcul";
  return [
    ["Prix", gratuit ? "rien à payer" : option.type_prix === "reel" ? "réel" : "estimé (fourchette indicative)"],
    ["Durée", estEstimee(option.source.duree) ? "estimée" : "mesurée (horaires ou itinéraire)"],
    ["Distance", distance],
    ["CO₂", estEstimee(option.source.co2) ? "estimé (valeur de repli)" : "estimé : distance × facteur d'émission moyen"],
  ];
}

// Le contenu du détail d'une option : tout ce que la ligne ne montre pas.
function construireDetail(option, reponse, villes) {
  const mode = MODES[option.mode];
  const reperes = option.reperes || {};
  // Trois blocs, que style.css range en deux ou trois colonnes quand la place le permet :
  // le CO₂, puis le trajet et ses mises en garde, puis la provenance des valeurs.
  const detail = creer("div", "detail-co2");
  const blocTrajet = creer("div", "detail-trajet");
  const blocNature = creer("div", "detail-nature");
  const ensemble = creer("div", "detail");
  ensemble.append(detail, blocTrajet, blocNature);

  // Le CO₂ en grand : la lettre, les kg, le niveau en mots (jamais la couleur seule).
  const co2 = creer("div", "co2 co2-grand");
  const texteCo2 = creer("div");
  const groupe = duGroupe(option);
  texteCo2.append(
    creer("span", "chiffre", ecrireCo2(groupe.co2_kg)),
    creer("span", "precision", enGroupe() ? `pour ${VOYAGEURS} voyageurs, aller simple` : "par personne, aller simple"),
  );
  co2.append(construireLettre(option.niveau), texteCo2);
  detail.append(co2);
  if (enGroupe() && option.co2_kg !== 0) detail.append(creer("p", "precision", `Soit ${ecrireKg(option.co2_kg)} de CO₂e par personne.`));
  detail.append(
    // Le niveau est celui d'une personne : les grammes par km et par voyageur.
    creer("p", "precision", `Niveau ${option.niveau}, ${reperes.niveau_libelle} · ${nombre(option.intensite_g_pkm, 1)} g par km${enGroupe() ? " et par personne" : ""}`),
    construireEchelle(option.niveau, reponse.niveaux),
  );
  if (reperes.comparaison) detail.append(creer("p", "comparaison", reperes.comparaison));
  if (reperes.classement) detail.append(creer("p", "precision", reperes.classement));
  const fourchette = ecrireFourchette(groupe.incertitude, "Fourchette d'incertitude non disponible pour cette valeur");
  if (fourchette) detail.append(creer("p", "precision", fourchette));
  // Part du budget carbone annuel : seulement si l'équipe a fourni ce budget et sa source.
  if (reponse.budget_carbone && reperes.part_budget_pct !== null && reperes.part_budget_pct !== undefined) {
    detail.append(construireBudget(reperes.part_budget_pct, reponse.budget_carbone));
  }
  if (option.co2_indicatif) {
    // Seconde estimation, par une autre méthode : affichée pour information seulement.
    const indicatif = enGroupe() && groupe.co2_indicatif_kg !== undefined && groupe.co2_indicatif_kg !== null
      ? `${ecrireKg(groupe.co2_indicatif_kg)} pour le groupe (${ecrireKg(option.co2_indicatif.co2_kg)} par personne)`
      : ecrireKg(option.co2_indicatif.co2_kg);
    detail.append(creer("p", "precision",
      `À titre indicatif : ${indicatif} selon ${sourceCourte(option.co2_indicatif.source)}. Cette valeur ne sert ni au niveau ni au classement.`));
  }

  // Durée : ce qu'elle couvre, et le trajet dont elle est tirée (train, car) ou les jours d'étape.
  const duree = creer("p", "detail-bloc");
  duree.append(creer("strong", "", "Durée : "), `${ecrireDuree(option.duree_min)}. ${noteDuMode(option)}.`);
  if (option.effort && option.effort.texte) duree.append(` ${option.effort.texte}.`);
  blocTrajet.append(duree);
  const trajet = decrireTrajet(option.trajet);
  if (trajet) {
    const bloc = creer("p", "detail-bloc");
    bloc.append(creer("strong", "", "Trajet retenu : "), trajet);
    blocTrajet.append(bloc);
  }

  // Mises en garde, en entier (la ligne n'en garde que quelques mots).
  for (const remarque of option.remarques || []) {
    const bloc = creer("p", "remarque");
    bloc.append(creer("strong", "", "À savoir : "), remarque);
    blocTrajet.append(bloc);
  }
  const aeroports = construireAeroports(option, villes);
  if (aeroports) blocTrajet.append(aeroports);

  // Mesuré ou estimé, valeur par valeur.
  blocNature.append(creer("p", "detail-titre", "Mesuré ou estimé ?"));
  const natures = creer("dl", "natures");
  for (const [nom, nature] of natureDesValeurs(option)) natures.append(creer("dt", "", nom), creer("dd", "", nature));
  blocNature.append(natures);
  if (reponse.facteurs && /ADEME/.test(option.source.co2 || "")) {
    blocNature.append(creer("p", "precision", `Facteur d'émission ADEME récupéré le ${ecrireJour(reponse.facteurs.date)}.`));
  }
  const lien = creer("a", "", "Sources et méthode");
  lien.href = "methode.html";
  const sources = creer("p", "precision");
  sources.append("Le nom de chaque source est sur la page ", lien, ".");
  blocNature.append(sources);
  return ensemble;
}

// --- Détail à la demande ---
// Le bouton « Détail » déplie une zone sous la ligne, dans la carte de l'option, qui s'allonge
// et repousse les options suivantes. Plusieurs détails peuvent rester ouverts. La zone vient
// juste après son bouton dans la page : le focus n'a pas à bouger.
function basculerDetail(entree) {
  const ouvrir = entree.logement.hidden;
  entree.bouton.setAttribute("aria-expanded", String(ouvrir)); // la flèche du bouton suit (style.css)
  entree.ligne.classList.toggle("detaillee", ouvrir);
  entree.logement.replaceChildren(...(ouvrir ? [entree.contenu()] : []));
  entree.logement.hidden = !ouvrir;
}

// Fabrique la ligne d'une option.
// « choix » n'est fourni que dans un voyage à plusieurs segments : il ajoute le bouton
// radio qui sert à retenir ce mode pour le segment ({ groupe, libelle, surChoix }).
// « rang » : numéro du segment, pour donner un identifiant unique au détail.
function construireOption(option, badges, reponse, choix, villes, rang) {
  const mode = MODES[option.mode];
  const ligne = creer("li", "carte option");
  ligne.dataset.mode = option.mode;
  // Valeurs qui servent au tri des lignes (voir trierOptions).
  ligne.dataset.co2 = option.co2_kg;
  ligne.dataset.duree = option.duree_min;
  ligne.dataset.prix = (option.prix_min + option.prix_max) / 2; // milieu de la fourchette

  // Nom du mode, badges, précision courte, alertes.
  const nom = creer("div", "option-nom");
  const tete = creer("div", "option-tete");
  tete.append(creer("h3", "", mode.nom));
  if (badges.length) {
    const liste = creer("ul", "badges");
    badges.forEach((badge) => liste.append(creer("li", "badge", badge)));
    tete.append(liste);
  }
  nom.append(tete, creer("p", "option-precision", precisionCourte(option)));
  const alertes = alertesCourtes(option);
  if (alertes.length) {
    const bloc = creer("p", "alertes");
    alertes.forEach((texte) => bloc.append(construireAlerte(texte)));
    nom.append(bloc);
  }

  // Prix, durée, CO₂ : trois colonnes, les mêmes sur toutes les lignes. Le nom de chaque
  // valeur est écrit pour les lecteurs d'écran (et affiché sur téléphone).
  const valeurs = creer("dl", "option-valeurs");
  const gratuit = option.prix_min === 0 && option.prix_max === 0;
  // À plusieurs : le total du groupe en grand, la valeur par personne dessous.
  const groupe = duGroupe(option);
  const prix = [creer("span", "chiffre", ecrirePrix(groupe.prix_min, groupe.prix_max))];
  // Une fourchette indicative n'est jamais présentée comme un prix ferme.
  if (!gratuit) {
    const nature = option.type_prix === "reel" ? "prix réel" : "indicatif";
    prix.push(creer("span", "precision", enGroupe() ? `${nature}, pour ${VOYAGEURS}` : nature));
    if (enGroupe()) prix.push(creer("span", "precision", `${ecrirePrix(option.prix_min, option.prix_max)} par personne`));
  }
  const duree = [creer("span", "chiffre", ecrireDuree(option.duree_min))];
  if (estEstimee(option.source.duree)) duree.push(creer("span", "precision", "estimation"));
  const co2 = creer("div", "co2");
  // Sur la ligne, le chiffre seul en gras et l'unité dessous : « 92 kg » puis « CO₂e ».
  // À 0 kg, la règle du site s'applique : « Aucune émission à l'usage », jamais « 0 kg ».
  const texteCo2 = creer("div");
  texteCo2.append(
    creer("span", "chiffre", option.co2_kg === 0 ? "Aucune" : ecrireKg(groupe.co2_kg)),
    creer("span", "precision", option.co2_kg === 0 ? "émission à l'usage" : enGroupe() ? `CO₂e pour ${VOYAGEURS}` : "CO₂e"),
  );
  if (enGroupe() && option.co2_kg !== 0) texteCo2.append(creer("span", "precision", `${ecrireKg(option.co2_kg)} par personne`));
  // La lettre vient toujours de l'intensité par personne.
  texteCo2.append(creer("span", "visuellement-cache", `, niveau ${option.niveau}, ${(option.reperes || {}).niveau_libelle || ""}`));
  co2.append(construireLettre(option.niveau), texteCo2);
  valeurs.append(
    construireValeur("Prix", prix),
    construireValeur("Durée", duree),
    construireValeur("CO₂", [co2]),
  );

  // Bouton « Détail » et l'emplacement où il se déplie sur téléphone.
  const trajet = villes ? `${villes.depart} → ${villes.arrivee}` : "";
  const bouton = creer("button", "bouton-detail");
  bouton.type = "button";
  bouton.setAttribute("aria-expanded", "false");
  bouton.append("Détail", creer("span", "visuellement-cache", ` de l'option ${mode.nom.toLowerCase()}${trajet ? `, ${trajet}` : ""}`));
  const logement = creer("div", "detail-ligne");
  logement.id = `detail-${rang}-${option.mode}`;
  logement.hidden = true;
  bouton.setAttribute("aria-controls", logement.id);
  const entree = { bouton, ligne, logement, contenu: () => construireDetail(option, reponse, villes) };
  bouton.addEventListener("click", () => basculerDetail(entree));

  if (choix) {
    // Bouton radio : un seul mode par segment. L'état « choisi » est porté par le bouton
    // lui-même, le filet épais à gauche de la ligne ne fait que le souligner.
    const etiquette = creer("label", "choisir");
    const radio = creer("input");
    radio.type = "radio";
    radio.name = choix.groupe;
    radio.value = option.mode;
    radio.addEventListener("change", choix.surChoix);
    etiquette.append(radio, creer("span", "", "Choisir"), creer("span", "visuellement-cache", ` ${choix.libelle}`));
    ligne.append(etiquette);
    ligne.classList.add("avec-choix");
  }
  ligne.append(construirePicto(option.mode), nom, valeurs, bouton, logement);
  return ligne;
}

// Carte « Avion » : les aéroports possibles de chaque ville et leur distance à la ville, la
// paire qui sert au calcul, et un lien pour chercher soi-même les vols de ville à ville.
function construireAeroports(option, villes) {
  const possibles = option.aeroports;
  if (!possibles || !possibles.depart || !possibles.arrivee) return null;
  const bloc = creer("div", "aeroports");
  bloc.append(
    creer("p", "aeroports-titre", "Aéroports possibles"),
    creer("p", "", possibles.avec_estimation === false
      ? "Le site ne sait pas de quel aéroport partent les vols, ni même s'il en existe : voici les aéroports proches de chaque ville."
      : "Le site ne sait pas de quel aéroport partent les vols. Voici ceux qui sont proches de chaque ville et pour lesquels une estimation existe."),
  );
  const cotes = [
    [villes ? `Au départ de ${villes.depart}` : "Au départ", possibles.depart, "du centre"],
    [villes ? `À l'arrivée à ${villes.arrivee}` : "À l'arrivée", possibles.arrivee, "du centre"],
  ];
  for (const [titre, aeroports, repere] of cotes) {
    bloc.append(creer("p", "aeroports-cote", titre));
    const liste = creer("ul");
    for (const aeroport of aeroports) {
      let texte = `${aeroport.nom} (${aeroport.iata}), à ${nombre(aeroport.distance_ville_km)} km ${repere}`;
      if (aeroport.de_calcul) {
        // Le temps de trajet n'est estimé que pour l'aéroport qui sert au calcul.
        texte += aeroport.acces_min !== null && aeroport.acces_min !== undefined
          ? `. Sert au calcul ; environ ${ecrireDuree(aeroport.acces_min)} en voiture (estimation, ${sourceCourte(aeroport.acces_source)})`
          : ". Sert au calcul ; temps de trajet non connu, forfait utilisé";
      }
      liste.append(creer("li", "", texte));
    }
    bloc.append(liste);
  }
  const [origine, destination] = possibles.paire_de_calcul;
  bloc.append(creer("p", "precision",
    `Distance, CO₂ et durée sont calculés entre ${origine} et ${destination} (paire de calcul) : c'est une hypothèse, pas forcément le vol réel.`));
  if (option.verification && option.verification.url) {
    // Lien vers un autre site : nouvel onglet, annoncé dans le texte du lien lui-même.
    const trajet = villes ? ` ${villes.depart} → ${villes.arrivee}` : "";
    const lien = creer("a", "", `Vérifier les vols${trajet} sur ${option.verification.nom} (tous ces aéroports, nouvel onglet)`);
    lien.href = option.verification.url;
    lien.target = "_blank";
    lien.rel = "noopener noreferrer";
    const paragraphe = creer("p", "aeroports-lien");
    paragraphe.append(lien);
    bloc.append(paragraphe);
  }
  return bloc;
}

// Badges : seulement quand une option est strictement la meilleure sur un critère.
// Exception pour le CO₂ : des options à égalité exacte (la marche et le vélo, à 0 kg)
// portent toutes le badge, tant qu'il reste au moins une option qui émet davantage.
// « Le moins cher » compare le milieu des fourchettes : deux fourchettes qui se chevauchent
// ne disent pas vraiment laquelle est la moins chère (c'est écrit sur la page Méthode).
function calculerBadges(options) {
  const badges = {};
  options.forEach((option) => { badges[option.mode] = []; });
  const meilleur = (champ, libelle, avecEgalite) => {
    const minimum = Math.min(...options.map((option) => option[champ]));
    const premieres = options.filter((option) => option[champ] === minimum);
    // Tout le monde à égalité (ou une seule option) : le badge ne distinguerait rien.
    if (premieres.length === options.length) return;
    if (premieres.length === 1 || avecEgalite) premieres.forEach((option) => badges[option.mode].push(libelle));
  };
  meilleur("co2_kg", "Le moins émetteur", true);
  meilleur("duree_min", "Le plus rapide", false);
  // Prix : on compare le milieu des fourchettes, comme le raccourci « le moins cher » du
  // voyage (convention du projet). Deux modes gratuits portent tous deux le badge.
  options.forEach((option) => { option.prix_milieu = (option.prix_min + option.prix_max) / 2; });
  meilleur("prix_milieu", "Le moins cher", true);
  return badges;
}

// --- Voyage en plusieurs segments : choix d'un mode par segment et totaux ---

// Additionne les options choisies (une par segment). Même règle que backend/voyage.py :
// tout s'additionne, et la durée compte en plus une attente entre deux segments.
function totaliser(options, reponse) {
  const somme = (lire) => options.reduce((total, option) => total + lire(option), 0);
  const distance = somme((o) => o.distance_km);
  const co2 = somme((o) => o.co2_kg);
  const attente = reponse.attente_entre_segments_min * (options.length - 1);
  // Sans distance (départ et arrivée au même endroit), pas d'intensité à calculer : 0.
  const intensite = distance > 0 ? co2 / distance * 1000 : 0;
  // Niveau du voyage entier : premier niveau dont le seuil dépasse l'intensité moyenne.
  const niveau = reponse.niveaux.find((n) => n.en_dessous_de === null || intensite < n.en_dessous_de);
  const budget = reponse.budget_carbone;
  return {
    prix_min: somme((o) => o.prix_min),
    prix_max: somme((o) => o.prix_max),
    duree_min: somme((o) => o.duree_min) + attente,
    attente_totale_min: attente,
    co2_kg: co2,
    intensite_g_pkm: intensite,
    // Marche et vélo : jours d'étape des segments de plus d'une journée d'effort (0 s'il n'y en a pas).
    jours_d_etape: somme((o) => (o.effort && o.effort.jours) || 0),
    niveau: niveau.lettre,
    // Un voyage entier à pied ou à vélo : « aucune émission à l'usage », pas « très faible ».
    niveau_libelle: co2 === 0 ? reponse.libelle_sans_emission : niveau.libelle,
    incertitude: options.every((o) => o.incertitude)
      ? [somme((o) => o.incertitude[0]), somme((o) => o.incertitude[1])]
      : null,
    part_budget_pct: budget ? co2 / budget.valeur_kg_par_an * 100 : null,
    // Les mêmes sommes pour tout le groupe (égales aux précédentes avec un seul voyageur).
    groupe: {
      prix_min: somme((o) => duGroupe(o).prix_min),
      prix_max: somme((o) => duGroupe(o).prix_max),
      co2_kg: somme((o) => duGroupe(o).co2_kg),
      incertitude: options.every((o) => duGroupe(o).incertitude)
        ? [somme((o) => duGroupe(o).incertitude[0]), somme((o) => duGroupe(o).incertitude[1])]
        : null,
    },
  };
}

// Modes actuellement choisis, un par segment : ["train", "bus"].
function modesChoisis(reponse) {
  return reponse.segments.map((segment, rang) => {
    const coche = document.querySelector(`input[name="segment-${rang}"]:checked`);
    return coche ? coche.value : null;
  });
}

// Met à jour tout ce qui dépend des modes choisis : la ligne encadrée, le total d'un voyage
// à étapes, le rappel des modes, l'adresse de la page, la carte, la phrase d'écart, la fiche.
// Sur un trajet simple, aucun mode n'est retenu au départ : la carte « Votre choix » le dit.
function afficherTotal(reponse) {
  const modes = modesChoisis(reponse);
  const plusieurs = reponse.segments.length > 1;
  const complet = modes.every(Boolean);

  // La ligne choisie de chaque segment est encadrée.
  document.querySelectorAll("#segments .option").forEach((carte) => {
    carte.classList.toggle("selectionnee", carte.querySelector(".choisir input").checked);
  });
  document.getElementById("choix-vide").hidden = complet;
  document.getElementById("voyage-recap").hidden = !complet;
  document.getElementById("ecart-indisponible").textContent = "";
  carteDuVoyage.mettreAJour(); // la carte retrace le mode choisi pour chaque segment
  mettreAJourAdresse(reponse); // l'adresse de la page suit le choix : c'est le lien partageable
  if (!complet) {
    demandeDEcart += 1; // une réponse encore attendue ne doit plus s'afficher
    ecrireEcart(reponse, null);
    return;
  }

  const options = reponse.segments.map((segment, rang) => segment.options.find((o) => o.mode === modes[rang]));
  const total = totaliser(options, reponse);
  const groupe = total.groupe;
  const co2Ecrit = total.co2_kg === 0 ? "aucune émission à l'usage" : `${ecrireKg(groupe.co2_kg)} de CO₂e`;
  const pour = enGroupe() ? ` pour ${VOYAGEURS} voyageurs` : "";
  if (plusieurs) {
    // Un raccourci est « enfoncé » quand la sélection actuelle est exactement la sienne.
    for (const bouton of document.querySelectorAll("#raccourcis button")) {
      const cible = reponse.raccourcis[bouton.dataset.raccourci].modes;
      bouton.setAttribute("aria-pressed", String(cible.join() === modes.join()));
    }
    const gratuit = total.prix_min === 0 && total.prix_max === 0;
    const co2 = creer("div", "co2");
    const texteCo2 = creer("div");
    texteCo2.append(
      creer("span", "chiffre", ecrireCo2(groupe.co2_kg)),
      ...(enGroupe() && total.co2_kg !== 0 ? [creer("span", "precision", `Soit ${ecrireKg(total.co2_kg)} par personne`)] : []),
      creer("span", "precision", `Niveau ${total.niveau}, ${total.niveau_libelle} · ${nombre(total.intensite_g_pkm, 1)} g par km${enGroupe() ? " et par personne" : ""} en moyenne`),
    );
    co2.append(construireLettre(total.niveau), texteCo2);
    const blocCo2 = [co2];
    const fourchette = ecrireFourchette(groupe.incertitude, "Fourchette d'incertitude non disponible pour ce total");
    if (fourchette) blocCo2.push(creer("span", "precision", fourchette));
    if (reponse.budget_carbone && total.part_budget_pct !== null) {
      blocCo2.push(construireBudget(total.part_budget_pct, reponse.budget_carbone));
    }
    document.getElementById("totaux").replaceChildren(
      construireValeur("Prix total", [
        creer("span", "chiffre", ecrirePrix(groupe.prix_min, groupe.prix_max)),
        // Un total gratuit n'a rien d'indicatif.
        ...(gratuit ? [] : [creer("span", "precision", enGroupe() ? `Prix indicatif, pour ${VOYAGEURS} voyageurs` : "Prix indicatif, par personne")]),
        ...(gratuit || !enGroupe() ? [] : [creer("span", "precision", `Soit ${ecrirePrix(total.prix_min, total.prix_max)} par personne`)]),
      ]),
      construireValeur("Durée totale", [
        creer("span", "chiffre", ecrireDuree(total.duree_min)),
        creer("span", "precision", `Dont ${ecrireDuree(total.attente_totale_min)} d'attente entre les segments (estimation)`),
        // La marche et le vélo comptent en temps d'effort : la durée totale n'est pas un nombre de jours de voyage.
        ...(total.jours_d_etape > 0 ? [creer("span", "precision",
          `Cette durée additionne des temps d'effort à pied ou à vélo : ni les nuits ni les pauses n'y sont. Comptez environ ${nombre(total.jours_d_etape)} jour${total.jours_d_etape > 1 ? "s" : ""} d'étape pour ces segments.`)] : []),
      ]),
      construireValeur(enGroupe() ? `CO₂ total pour ${VOYAGEURS} voyageurs` : "CO₂ total par personne", blocCo2),
    );
  }

  // Rappel des modes choisis, segment par segment, et annonce pour les lecteurs d'écran.
  const recap = reponse.segments.map((segment, rang) =>
    `${segment.depart.ville} → ${segment.arrivee.ville} : ${MODES[modes[rang]].nom.toLowerCase()}`);
  document.getElementById("recap-voyage").replaceChildren(...recap.map((texte) => creer("li", "", texte)));
  document.getElementById("annonce-total").textContent = plusieurs
    ? `Total du voyage${pour} : ${ecrirePrix(groupe.prix_min, groupe.prix_max, "euros").toLowerCase()}, ${ecrireDuree(total.duree_min)}, ${co2Ecrit}, niveau ${total.niveau}.`
    : `Mode retenu : ${MODES[modes[0]].article}, ${co2Ecrit}${pour}, niveau ${total.niveau}.`;
  afficherEcart(reponse);
}

// Coche, dans chaque segment, le mode d'un raccourci (ou d'une liste de modes), puis met le total à jour.
// Les modes viennent du serveur (raccourcis, sélection) : ce sont des identifiants de modes.json.
function appliquerModes(modes, reponse) {
  modes.forEach((mode, rang) => {
    const bouton = mode && document.querySelector(`input[name="segment-${rang}"][value="${mode}"]`);
    if (bouton) bouton.checked = true;
  });
  afficherTotal(reponse);
}

// Prépare la carte « Votre voyage » (plusieurs segments : raccourcis et total) ou « Votre
// choix » (trajet simple : le mode retenu, s'il y en a un).
function afficherVoyage(reponse) {
  const carte = document.getElementById("voyage");
  const plusieurs = reponse.segments.length > 1;
  // Un trajet simple sans aucune option n'a rien à choisir.
  carte.hidden = !plusieurs && reponse.raccourcis === null;
  if (carte.hidden) return;
  document.getElementById("titre-voyage").textContent = plusieurs ? "Votre voyage" : "Votre choix";
  document.getElementById("titre-recap").textContent = plusieurs ? "Modes choisis" : "Mode retenu";
  document.getElementById("voyage-plusieurs").hidden = !plusieurs;
  document.getElementById("note-voyage").hidden = !plusieurs;

  const impossible = document.getElementById("voyage-impossible");
  const contenu = document.getElementById("voyage-contenu");
  // Un segment sans aucune option : on ne peut pas additionner, et on le dit.
  impossible.hidden = reponse.raccourcis !== null;
  contenu.hidden = reponse.raccourcis === null;
  if (reponse.raccourcis === null) return;

  const zone = document.getElementById("raccourcis");
  zone.replaceChildren(...(plusieurs ? Object.entries(RACCOURCIS) : []).map(([nom, libelle]) => {
    const bouton = creer("button", "bouton bouton-secondaire", libelle);
    bouton.type = "button";
    bouton.dataset.raccourci = nom;
    bouton.setAttribute("aria-pressed", "false");
    bouton.addEventListener("click", () => appliquerModes(reponse.raccourcis[nom].modes, reponse));
    return bouton;
  }));
  // Au départ : les modes du lien ouvert, s'il en donnait ; sinon le voyage le moins émetteur
  // (plusieurs segments) ou aucun mode (trajet simple). C'est le serveur qui tranche
  // (« selection »), et qui dit quels modes du lien ne sont pas proposés.
  if (reponse.selection.total) ecartsConnus.set(reponse.selection.modes.join(), reponse.selection.ecart);
  appliquerModes(reponse.selection.modes, reponse);
}

// Si le lien ouvert demandait un mode qui n'est pas proposé pour un segment, on le dit
// clairement, au-dessus des résultats. Les phrases viennent du serveur.
function afficherAvisDuLien(reponse) {
  const avis = document.getElementById("avis-lien");
  const refus = (reponse.selection && reponse.selection.modes_refuses) || [];
  avis.replaceChildren(...refus.map((texte) => creer("p", "", texte)));
  avis.hidden = refus.length === 0;
}

// --- Lien partageable ---

// Les paramètres qui décrivent entièrement le voyage affiché : villes (nom complet et
// position), date, nombre de voyageurs, et le mode choisi pour chaque segment.
function adresseDuVoyage(reponse) {
  const adresse = new URLSearchParams();
  const dernier = reponse.etapes.length - 1;
  reponse.etapes.forEach((lieu, rang) => {
    const nom = rang === 0 ? "depart" : rang === dernier ? "arrivee" : `etape${rang}`;
    adresse.set(nom, lieu.nom);
    adresse.set(`${nom}_point`, `${lieu.lon},${lieu.lat}`);
  });
  adresse.set("date", reponse.date);
  adresse.set("voyageurs", String(VOYAGEURS));
  // Le mode retenu pour chaque segment, s'il y en a un (un trajet simple peut n'en avoir aucun).
  modesChoisis(reponse).forEach((mode, rang) => { if (mode) adresse.set(`mode${rang + 1}`, mode); });
  return adresse;
}

// Écrit ces paramètres dans la barre d'adresse, sans recharger la page.
function mettreAJourAdresse(reponse) {
  history.replaceState(null, "", `${window.location.pathname}?${adresseDuVoyage(reponse)}`);
  // Le lien affiché en secours (copie refusée) suit, s'il est ouvert.
  document.getElementById("lien-voyage").value = window.location.href;
}

const etatLien = document.getElementById("etat-lien");

document.getElementById("copier-lien").addEventListener("click", async () => {
  const lien = window.location.href;
  const secours = document.getElementById("lien-a-copier");
  etatLien.textContent = ""; // vidé d'abord : un second clic est annoncé lui aussi
  try {
    await navigator.clipboard.writeText(lien);
    secours.hidden = true;
    etatLien.textContent = "Lien copié : il rouvre ce voyage, avec les modes choisis.";
  } catch (erreur) {
    // Copie refusée ou impossible (site ouvert sans connexion sécurisée, par exemple) :
    // on montre le lien, déjà sélectionné, pour le copier à la main.
    const champ = document.getElementById("lien-voyage");
    champ.value = lien;
    secours.hidden = false;
    champ.focus();
    champ.select();
    etatLien.textContent = "La copie automatique n'a pas fonctionné : le lien est affiché et sélectionné, copiez-le avec Ctrl+C.";
  }
});

// --- Écart avec le voyage le plus émetteur ---
// La phrase est calculée par le serveur (backend/voyage.py), pas ici. Celle de la
// sélection de départ arrive avec les résultats ; quand on change de mode, on la
// redemande à /comparer, qui répond depuis son cache sans réinterroger les sources.
const ecartsConnus = new Map(); // "train,bus" -> phrase (ou null s'il n'y a rien à comparer)
let demandeDEcart = 0;

function ecrireEcart(reponse, phrase) {
  const zone = document.getElementById("ecart-voyage");
  const reference = document.getElementById("ecart-reference");
  zone.textContent = phrase || "";
  zone.hidden = !phrase;
  // Le voyage de comparaison, en clair : ses modes et son total.
  const plus = reponse.plus_emetteur;
  // Inutile quand le voyage affiché est lui-même le plus émetteur : la phrase le dit déjà.
  reference.hidden = !phrase || !plus || plus.co2_kg === 0 || plus.modes.join() === modesChoisis(reponse).join();
  if (!reference.hidden) {
    const co2 = enGroupe() ? `${ecrireKg(duGroupe(plus).co2_kg)} de CO₂e pour ${VOYAGEURS} voyageurs` : `${ecrireKg(plus.co2_kg)} de CO₂e`;
    reference.textContent = `${reponse.segments.length > 1 ? "Voyage le plus émetteur" : "Option la plus émettrice"} parmi les modes proposés : ${plus.modes.map((mode) => MODES[mode].article).join(", puis ")}, ${co2}. C'est un constat, pas un conseil.`;
  }
  construireFiche(reponse);
}

// Le serveur n'a pas répondu : on le dit, au lieu de laisser la phrase disparaître sans raison.
const ECART_INDISPONIBLE = "La comparaison avec le plus émetteur n'a pas pu être calculée : le serveur ne répond pas. Les autres valeurs affichées restent justes. Choisissez de nouveau un mode pour réessayer.";

async function afficherEcart(reponse) {
  const cle = modesChoisis(reponse).join();
  demandeDEcart += 1;
  const numero = demandeDEcart;
  const indisponible = document.getElementById("ecart-indisponible");
  indisponible.textContent = "";
  if (ecartsConnus.has(cle)) {
    ecrireEcart(reponse, ecartsConnus.get(cle));
    return;
  }
  ecrireEcart(reponse, null); // pas de phrase périmée pendant l'attente
  let recu = false;
  try {
    const reponseDuServeur = await fetch(`/comparer?${adresseDuVoyage(reponse)}`);
    const donnees = await reponseDuServeur.json();
    if (reponseDuServeur.ok && donnees.selection && donnees.selection.modes.join() === cle) {
      ecartsConnus.set(cle, donnees.selection.ecart);
      recu = true;
    }
  } catch (erreur) {
    console.error("Phrase d'écart : appel de /comparer impossible :", erreur);
  }
  // Les réponses peuvent arriver dans le désordre : seule la dernière demande compte.
  if (numero !== demandeDEcart) return;
  if (recu) ecrireEcart(reponse, ecartsConnus.get(cle));
  else indisponible.textContent = ECART_INDISPONIBLE;
}

// --- Fiche de voyage imprimable ---
// La fiche est un bloc à part (#fiche), visible seulement à l'impression. Elle reprend le
// voyage affiché, au plus court :
// - l'itinéraire ; pour un voyage à étapes, le mode choisi de chaque segment et le total ;
// - par segment, un tableau compact de toutes les options (prix, durée, CO₂, niveau) ;
// - le détail complet du seul mode choisi, avec la source de chaque valeur en toutes lettres ;
//   sans mode choisi (trajet simple), les sources de toutes les options, en petit ;
// - la phrase d'écart, les mises en garde, la date d'édition et le lien.
// Tout y est écrit en mots : elle reste lisible en noir et blanc.

function cellule(balise, texte, portee) {
  const element = creer(balise, "", texte);
  if (portee) element.scope = portee;
  return element;
}

// Prix et CO₂ d'une option (ou d'un total) dans la fiche : le groupe, puis la part d'une personne.
function prixDeLaFiche(valeurs) {
  const groupe = duGroupe(valeurs);
  const gratuit = valeurs.prix_min === 0 && valeurs.prix_max === 0;
  return enGroupe() && !gratuit
    ? `${ecrirePrix(groupe.prix_min, groupe.prix_max)} (${ecrirePrix(valeurs.prix_min, valeurs.prix_max)} par personne)`
    : ecrirePrix(groupe.prix_min, groupe.prix_max);
}

function co2DeLaFiche(valeurs) {
  const groupe = duGroupe(valeurs);
  return enGroupe() && valeurs.co2_kg !== 0
    ? `${ecrireCo2(groupe.co2_kg)} (${ecrireKg(valeurs.co2_kg)} par personne)`
    : ecrireCo2(groupe.co2_kg);
}

// construireTableau("Titre", ["Mode", …], [[cellules], …]) : la première cellule de chaque
// ligne est son en-tête.
function construireTableau(titre, colonnes, lignes) {
  const tableau = creer("table", "fiche-tableau");
  tableau.append(creer("caption", "", titre));
  const tete = creer("tr");
  colonnes.forEach((nom) => tete.append(cellule("th", nom, "col")));
  const entete = creer("thead");
  entete.append(tete);
  const corps = creer("tbody");
  for (const cellules of lignes) {
    const ligne = creer("tr");
    cellules.forEach((texte, rang) => ligne.append(cellule(rang === 0 ? "th" : "td", texte, rang === 0 ? "row" : null)));
    corps.append(ligne);
  }
  tableau.append(entete, corps);
  return tableau;
}

// Les sources d'une option, en toutes lettres : [["distance", texte], …].
function sourcesDeLOption(option) {
  const noms = { distance: "distance", duree: "durée", prix: "prix", co2: "CO₂" };
  const sources = Object.entries(noms).map(([cle, nom]) => [nom, option.source[cle] || "non précisée"]);
  if (option.co2_indicatif) sources.push(["valeur indicative", option.co2_indicatif.source]);
  return sources;
}

function construireFiche(reponse) {
  const fiche = document.getElementById("fiche");
  const plusieurs = reponse.segments.length > 1;
  const villes = reponse.etapes.map((lieu) => lieu.ville).join(" → ");
  const titre = creer("h2", "", `Fiche de voyage : ${villes}`);
  titre.id = "titre-fiche";
  const blocs = [
    titre,
    creer("p", "", `Voyage du ${ecrireDate(reponse.date)} · ${ecrireVoyageurs()} · aller simple`),
    creer("p", "", `Itinéraire : ${reponse.etapes.map((lieu) => lieu.nom).join(" → ")}`),
  ];
  const noteValeurs = enGroupe()
    ? `Prix indicatifs : ce sont des fourchettes, pas des tarifs à la date demandée. Prix et CO₂ sont donnés pour les ${VOYAGEURS} voyageurs, puis par personne entre parenthèses ; le niveau est celui d'une personne. Aller simple.`
    : "Prix indicatifs : ce sont des fourchettes, pas des tarifs à la date demandée. Valeurs par personne, pour un aller simple.";

  const modes = modesChoisis(reponse);
  const choisies = reponse.segments.map((segment, rang) => segment.options.find((o) => o.mode === modes[rang]) || null);
  const complet = choisies.every(Boolean);
  // La phrase d'écart et le voyage de comparaison, tels qu'ils sont à l'écran.
  const ecart = ["ecart-voyage", "ecart-reference"].map((id) => document.getElementById(id))
    .filter((source) => !source.hidden).map((source) => creer("p", source.id === "ecart-voyage" ? "fiche-ecart" : "", source.textContent));

  if (plusieurs && !complet) {
    blocs.push(creer("p", "", "Un des segments n'a aucune option : le total de ce voyage ne peut pas être calculé."));
  } else if (plusieurs) {
    // Le voyage composé : le mode choisi de chaque segment, puis le total.
    blocs.push(construireTableau("Mode choisi pour chaque segment",
      ["Segment", "Mode", "Distance", "Durée", "Prix (fourchette)", "CO₂e", "Niveau CO₂"],
      reponse.segments.map((segment, rang) => {
        const option = choisies[rang];
        return [`${rang + 1}. ${segment.depart.ville} → ${segment.arrivee.ville}`, MODES[option.mode].nom, `${nombre(option.distance_km)} km`,
          ecrireDuree(option.duree_min), prixDeLaFiche(option), co2DeLaFiche(option), `${option.niveau}, ${(option.reperes || {}).niveau_libelle || ""}`];
      })));
    const total = totaliser(choisies, reponse);
    const totaux = creer("dl", "fiche-totaux");
    const ajouter = (nom, valeur) => totaux.append(creer("dt", "", nom), creer("dd", "", valeur));
    const gratuit = total.prix_min === 0 && total.prix_max === 0;
    ajouter("Prix total", `${prixDeLaFiche(total)}${gratuit ? "" : enGroupe() ? " (indicatif)" : " (indicatif, par personne)"}`);
    ajouter("Durée totale", `${ecrireDuree(total.duree_min)}, dont ${ecrireDuree(total.attente_totale_min)} d'attente entre les segments (estimation)`
      + (total.jours_d_etape > 0 ? `. Cette durée additionne des temps d'effort à pied ou à vélo, sans les nuits ni les pauses : environ ${nombre(total.jours_d_etape)} jour${total.jours_d_etape > 1 ? "s" : ""} d'étape pour ces segments` : ""));
    ajouter(enGroupe() ? `CO₂ total pour ${VOYAGEURS} voyageurs` : "CO₂ total par personne", co2DeLaFiche(total));
    ajouter("Niveau du voyage", `${total.niveau}, ${total.niveau_libelle} (${nombre(total.intensite_g_pkm, 1)} g par km${enGroupe() ? " et par personne" : ""} en moyenne)`);
    const fourchette = ecrireFourchette(total.groupe.incertitude, null);
    if (fourchette) ajouter("Incertitude", fourchette.replace(/^Fourchette[^:]*: /, ""));
    blocs.push(creer("h3", "", "Total du voyage"), totaux, ...ecart);
  }

  // Par segment : toutes les options dans un tableau compact, puis le détail du seul mode choisi.
  const blocsDeLignes = document.querySelectorAll("#segments .segment");
  reponse.segments.forEach((segment, rang) => {
    const trajet = `${segment.depart.ville} → ${segment.arrivee.ville}`;
    // Les options dans l'ordre affiché à l'écran (celui du tri).
    const ordre = blocsDeLignes[rang] ? [...blocsDeLignes[rang].querySelectorAll(".option")].map((ligne) => ligne.dataset.mode) : [];
    const options = ordre.map((mode) => segment.options.find((o) => o.mode === mode)).filter(Boolean);
    if (!options.length) return;
    const choisie = choisies[rang];
    blocs.push(construireTableau(plusieurs ? `Segment ${rang + 1} : ${trajet}, options comparées` : `Options comparées pour ${trajet}`,
      ["Mode", "Prix (fourchette)", "Durée", "CO₂e", "Niveau CO₂"],
      options.map((option) => [
        `${MODES[option.mode].nom}${option === choisie ? " (mode choisi)" : ""}`, prixDeLaFiche(option), ecrireDuree(option.duree_min),
        co2DeLaFiche(option), `${option.niveau}, ${(option.reperes || {}).niveau_libelle || ""}`,
      ])));
    if (!plusieurs) blocs.push(...ecart);
    if (choisie) {
      const bloc = creer("div", "fiche-detail");
      bloc.append(
        creer("h3", "", `Détail du mode choisi : ${MODES[choisie.mode].nom.toLowerCase()}, ${trajet}`),
        construireDetail(choisie, reponse, { depart: segment.depart.ville, arrivee: segment.arrivee.ville }),
      );
      const sources = creer("dl", "fiche-sources");
      for (const [nom, texte] of sourcesDeLOption(choisie)) sources.append(creer("dt", "", `Source : ${nom}`), creer("dd", "", texte));
      bloc.append(sources);
      blocs.push(bloc);
    } else {
      // Aucun mode choisi : pas de détail, mais la source de chaque valeur reste écrite.
      const sources = creer("ul", "fiche-sources-compactes");
      for (const option of options) {
        const ligne = creer("li");
        ligne.append(creer("strong", "", `${MODES[option.mode].nom} : `), sourcesDeLOption(option).map(([nom, texte]) => `${nom} : ${texte}`).join(" ; "));
        sources.append(ligne);
      }
      blocs.push(creer("h3", "", "Sources des valeurs"), sources);
    }
  });

  // Mentions : facteurs, mises en garde, date d'édition, lien du voyage.
  const mentions = creer("ul", "liste fiche-mentions");
  mentions.append(creer("li", "", noteValeurs));
  if (reponse.facteurs) mentions.append(creer("li", "", `Facteurs d'émission : ${reponse.facteurs.source}, récupérés le ${ecrireJour(reponse.facteurs.date)}.`));
  (reponse.avertissements || []).filter((texte) => !/^Les prix sont indicatifs/.test(texte)).forEach((texte) => mentions.append(creer("li", "", texte)));
  if (plusieurs) mentions.append(creer("li", "", `La durée totale compte ${ecrireDuree(reponse.attente_entre_segments_min)} d'attente entre deux segments (convention du projet).`));
  if (!complet && !plusieurs) mentions.append(creer("li", "", "Aucun mode n'est retenu sur cette fiche : le détail d'une option s'imprime quand on la choisit sur la page."));
  mentions.append(creer("li", "", "Démonstrateur réalisé dans le cadre d'un projet de fin d'études : le site ne vend ni ne réserve aucun billet."));
  blocs.push(
    creer("h3", "", "À savoir sur ces chiffres"), mentions,
    creer("p", "fiche-edition", `Fiche éditée le ${ecrireJour(aujourdhui())} sur Ecotravel.`),
    creer("p", "fiche-lien", `Lien de ce voyage : ${window.location.href}`),
  );
  fiche.replaceChildren(...blocs);
}

let reponseAffichee = null; // la dernière réponse affichée, pour refaire la fiche juste avant l'impression

document.getElementById("imprimer").addEventListener("click", () => window.print());
// Juste avant l'impression (bouton ou Ctrl+P) : la fiche est refaite, avec la date du jour.
window.addEventListener("beforeprint", () => { if (reponseAffichee) construireFiche(reponseAffichee); });

// --- Tri des options ---

// Range les cartes de chaque segment selon le critère choisi. Les cartes sont déplacées,
// pas reconstruites : le mode coché dans chaque segment reste coché.
function trierOptions() {
  const critere = choixDuTri.value;
  const ordreHabituel = Object.keys(MODES);
  const valeur = (carte) => (critere === "mode" ? ordreHabituel.indexOf(carte.dataset.mode) : Number(carte.dataset[critere]));
  for (const liste of document.querySelectorAll("#segments .options")) {
    liste.append(...[...liste.children].sort((a, b) => valeur(a) - valeur(b)));
  }
}

choixDuTri.addEventListener("change", () => {
  trierOptions();
  carteDuVoyage.mettreAJour(); // trajet simple : la carte trace la première ligne de la liste
  if (reponseAffichee) construireFiche(reponseAffichee); // la fiche d'un trajet simple suit l'ordre du tri
  // Annonce pour les lecteurs d'écran : l'ordre des cartes vient de changer.
  etat.textContent = `Options triées par : ${choixDuTri.selectedOptions[0].textContent.toLowerCase()}.`;
});

// --- Affichage des résultats ---

// Fabrique le bloc d'un segment : son titre, ses cartes, ses modes sans option.
function construireSegment(segment, rang, reponse) {
  const plusieurs = reponse.segments.length > 1;
  const ordre = Object.keys(MODES);
  const options = segment.options
    .filter((option) => MODES[option.mode])
    .sort((a, b) => ordre.indexOf(a.mode) - ordre.indexOf(b.mode));
  const badges = calculerBadges(options);
  const trajet = `${segment.depart.ville} → ${segment.arrivee.ville}`;

  const bloc = creer("section", "segment");
  const titre = creer("h2", "", plusieurs ? `Segment ${rang + 1} : ${trajet}` : "Les options");
  titre.id = `titre-segment-${rang}`;
  titre.tabIndex = -1; // la carte du voyage y amène le focus (clic ou Entrée sur un segment)
  bloc.setAttribute("aria-labelledby", titre.id);
  bloc.append(titre);
  bloc.append(creer("p", "meta", plusieurs
    ? "Choisissez un mode pour ce segment : le total du voyage se met à jour."
    : "Vous pouvez retenir un mode avec « Choisir » : il sera repris dans le lien, sur la carte et sur la fiche."));

  const liste = creer("ul", "options");
  liste.append(...options.map((option) => construireOption(option, badges[option.mode], reponse, {
    groupe: `segment-${rang}`,
    libelle: `${MODES[option.mode].article} pour ${trajet}`,
    surChoix: () => afficherTotal(reponse),
  }, { depart: segment.depart.ville, arrivee: segment.arrivee.ville }, rang)));
  bloc.append(liste);

  // Modes sans option : on le dit, avec la raison.
  const absents = Object.entries(segment.sans_option || {});
  if (absents.length || !options.length) {
    const encart = creer("div", "carte");
    encart.append(creer("h3", "", options.length ? "Modes sans option pour ce trajet" : "Aucune option pour ce trajet"));
    const lignes = creer("ul", "liste");
    for (const [mode, raison] of absents) {
      const ligne = creer("li");
      ligne.append(creer("strong", "", `${MODES[mode] ? MODES[mode].nom : mode} : `), raison);
      lignes.append(ligne);
    }
    encart.append(lignes);
    bloc.append(encart);
  }
  return bloc;
}

// Après une recherche : le formulaire se replie, une barre d'une ligne rappelle le trajet.
const barre = document.getElementById("barre-recherche");
const boutonModifier = document.getElementById("modifier-recherche");

function afficherBarre(reponse) {
  const dernier = reponse.etapes.length - 1;
  const cases = reponse.etapes.map((lieu, rang) => {
    const role = rang === 0 ? "Départ" : rang === dernier ? "Arrivée" : `Étape${dernier > 2 ? ` ${rang}` : ""}`;
    return [role, lieu.ville];
  });
  // Date courte, pour tenir sur une ligne : « mer. 16 déc. 2026 » (la date complète est sous le titre).
  const dateCourte = new Date(`${reponse.date}T12:00:00`).toLocaleDateString("fr-FR", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
  cases.push(["Aller", dateCourte], ["Voyageurs", String(VOYAGEURS)]);
  document.getElementById("barre-lieux").replaceChildren(...cases.map(([nom, valeur]) => {
    const bloc = creer("div");
    bloc.append(creer("dt", "", nom), creer("dd", "", valeur));
    return bloc;
  }));
  barre.hidden = false;
  formulaire.hidden = true;
  boutonModifier.setAttribute("aria-expanded", "false");
}

boutonModifier.addEventListener("click", () => {
  formulaire.hidden = !formulaire.hidden;
  boutonModifier.setAttribute("aria-expanded", String(!formulaire.hidden));
  if (!formulaire.hidden) champs.depart.focus();
});

function afficherResultats(reponse) {
  enregistrerModes(reponse.modes);
  VOYAGEURS = reponse.voyageurs || 1;
  champs.voyageurs.value = String(VOYAGEURS);
  const villes = reponse.etapes.map((lieu) => lieu.ville).join(" → ");
  const nombreDeSegments = reponse.segments.length;
  const titre = document.getElementById("titre-resultats");
  titre.textContent = villes;
  document.title = `${villes} · Ecotravel`;
  const nombreOptions = reponse.segments[0].options.length;
  document.getElementById("resume").textContent = nombreDeSegments > 1
    ? `${ecrireDate(reponse.date)} · ${ecrireVoyageurs()} · aller simple · ${nombreDeSegments} segments`
    : `${ecrireDate(reponse.date)} · ${ecrireVoyageurs()} · aller simple · ${nombreOptions} option${nombreOptions > 1 ? "s" : ""}`;

  // Le lieu retenu s'affiche en toutes lettres (ville, région, pays) dans les champs du
  // haut : c'est là qu'on le lit, et là qu'on le modifie. Sa position est gardée, pour
  // qu'une nouvelle recherche (autre date, par exemple) reparte de la même ville.
  nomsDesVilles().forEach((nom, rang) => {
    champs[nom].value = reponse.etapes[rang].nom;
    memoriserPosition(nom, `${reponse.etapes[rang].lon},${reponse.etapes[rang].lat}`);
  });

  document.getElementById("segments").replaceChildren(
    ...reponse.segments.map((segment, rang) => construireSegment(segment, rang, reponse)),
  );
  trierOptions(); // applique le critère de tri déjà choisi, s'il y en a un
  reponseAffichee = reponse;
  ecartsConnus.clear();
  document.getElementById("etat-lien").textContent = "";
  document.getElementById("lien-a-copier").hidden = true;
  construireFiche(reponse);
  afficherVoyage(reponse); // coche les modes de départ ; l'adresse (lien partageable), la carte et la fiche suivent
  if (reponse.raccourcis === null) mettreAJourAdresse(reponse); // aucun mode à choisir : l'adresse garde villes, date et voyageurs
  afficherAvisDuLien(reponse);
  afficherEchelle(reponse);
  afficherBarre(reponse);
  carteDuVoyage.preparer(reponse); // carte.js : liste des segments, petite carte sur grand écran

  document.getElementById("avertissements").replaceChildren(
    ...(reponse.avertissements || []).map((texte) => creer("li", "", texte)),
  );

  document.getElementById("presentation").hidden = true;
  document.getElementById("reperes").hidden = true;
  document.getElementById("resultats").hidden = false;
  etat.textContent = nombreDeSegments > 1
    ? `${nombreDeSegments} segments comparés pour ${villes}.`
    : `${nombreOptions} option${nombreOptions > 1 ? "s" : ""} trouvée${nombreOptions > 1 ? "s" : ""} pour ${villes}.`;
  titre.focus(); // amène le clavier et le lecteur d'écran au début des résultats
}

// Légende A à E : lettres, libellés et seuils viennent de la configuration du serveur.
function afficherEchelle(reponse) {
  const niveaux = reponse.niveaux;
  const lignes = niveaux.map((niveau, rang) => {
    const ligne = creer("li");
    const mini = rang === 0 ? null : niveaux[rang - 1].en_dessous_de;
    let seuils = `${mini} g par km et plus`;
    if (mini === null) seuils = `moins de ${niveau.en_dessous_de} g par km`;
    else if (niveau.en_dessous_de !== null) seuils = `de ${mini} à moins de ${niveau.en_dessous_de} g par km`;
    ligne.append(construireLettre(niveau.lettre), creer("span", "", `${niveau.lettre}, ${niveau.libelle} : ${seuils}`));
    return ligne;
  });
  document.getElementById("echelle").replaceChildren(...lignes);

  const budget = reponse.budget_carbone;
  document.getElementById("note-budget").textContent = budget
    ? `Budget carbone annuel utilisé : ${nombre(budget.valeur_kg_par_an)} kg de CO₂e par personne. Source : ${budget.source}`
    : "";
}

function afficherErreur(message) {
  etat.textContent = "";
  encartErreur.textContent = message;
  encartErreur.hidden = false;
}

async function comparer(parametres) {
  encartErreur.hidden = true;
  etat.textContent = "Comparaison en cours… La première recherche d'un trajet peut prendre quelques secondes.";
  const bouton = formulaire.querySelector('button[type="submit"]');
  bouton.disabled = true;
  // Étape 1 : interroger le serveur. Seule une panne de réseau arrive dans ce « catch ».
  let reponse;
  let donnees;
  try {
    reponse = await fetch(`/comparer?${parametres}`);
    donnees = await reponse.json();
  } catch (erreur) {
    console.error("Appel de /comparer impossible :", erreur);
    afficherErreur("Le site ne répond pas pour le moment. Vérifiez votre connexion, puis réessayez dans une minute : après une période sans visite, le site met un moment à redémarrer.");
    bouton.disabled = false;
    return;
  }
  bouton.disabled = false;

  // Étape 2 : afficher. Une erreur ici vient de la page, pas du serveur : on le dit,
  // et le détail part dans la console du navigateur (touche F12).
  try {
    if (!reponse.ok) {
      afficherErreur(donnees.erreur || "La comparaison a échoué.");
    } else if (donnees.a_preciser) {
      afficherChoix(donnees.a_preciser); // plusieurs villes du même nom : on demande
    } else {
      afficherResultats(donnees);
    }
  } catch (erreur) {
    console.error("Affichage de la réponse impossible :", erreur);
    afficherErreur("La réponse du serveur n'a pas pu être affichée. Rechargez la page avec Ctrl+F5 ; si le problème persiste, le détail est dans la console du navigateur (F12).");
  }
}

// --- Au chargement de la page ---

champs.date.min = aujourdhui();

const parametres = new URLSearchParams(window.location.search);
// Les étapes écrites dans l'adresse (etape1, etape2…) sont remises dans le formulaire.
const etapesDeLAdresse = [];
for (let numero = 1; numero <= ETAPES_MAX; numero += 1) {
  const nom = (parametres.get(`etape${numero}`) || "").trim();
  if (nom) etapesDeLAdresse.push({ nom, point: parametres.get(`etape${numero}_point`) });
}
dessinerEtapes(etapesDeLAdresse);

if (parametres.has("depart") || parametres.has("arrivee") || parametres.has("date")) {
  // On remet la recherche dans le formulaire, pour pouvoir la modifier.
  for (const nom of ["depart", "arrivee", "date"]) {
    champs[nom].value = parametres.get(nom) || "";
  }
  // Un lien sans nombre de voyageurs vaut pour une personne ; une valeur fausse reste dans le
  // champ, où le message d'erreur l'explique.
  if (parametres.has("voyageurs")) champs.voyageurs.value = parametres.get("voyageurs");
  for (const nom of ["depart", "arrivee"]) {
    if (parametres.get(`${nom}_point`)) memoriserPosition(nom, parametres.get(`${nom}_point`));
  }
  if (verifierFormulaire() === null) {
    // On envoie le formulaire tel qu'il est maintenant : les étapes y sont renumérotées
    // sans trou, même si l'adresse en sautait une.
    const demande = new URLSearchParams(new FormData(formulaire));
    // Lien partagé : le mode voulu pour chaque segment (mode1, mode2…) part avec la demande.
    // Le serveur dit lesquels sont proposés ; un mode qui ne l'est plus est signalé.
    for (let numero = 1; numero <= ETAPES_MAX + 1; numero += 1) {
      const mode = (parametres.get(`mode${numero}`) || "").trim();
      if (mode) demande.set(`mode${numero}`, mode);
    }
    comparer(demande.toString());
  }
}
