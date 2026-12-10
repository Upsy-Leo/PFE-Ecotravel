// Carte du voyage : un complément discret pour visualiser le trajet (chantiers 2b et 4).
//
// - Sur grand écran, une petite carte sans cadre, en haut de la colonne de droite : les pays,
//   les étapes numérotées et le tracé. On peut la déplacer et changer son échelle sur place.
// - Sur téléphone, pas de petite carte : un bouton « Voir la carte » en bas de page.
// - Les deux ouvrent la carte en grand dans une fenêtre par-dessus la page : c'est là que se
//   trouvent la légende, la liste des segments et les mentions.
//
// Elle s'appuie sur Leaflet, hébergé dans frontend/leaflet/ : le navigateur ne demande rien à
// un autre site (pas de tuiles : le fond est notre fichier de contours des pays).
// Un mode se reconnaît au dessin de son trait et à son pictogramme, jamais à sa seule couleur.
//
// Ce fichier est chargé avant app.js et utilise ses outils (MODES, PICTOS, creer, nombre,
// ecrireDuree, ecrireCo2, modesChoisis) au moment des appels, pas au chargement.

const carteDuVoyage = (() => {
  const GRAND_ECRAN_CARTE = window.matchMedia("(min-width: 64rem)"); // même seuil que style.css
  // Grand écran : la fenêtre est assez large pour la petite carte. Avec un texte agrandi par la
  // bulle « Réglages d'affichage », reglages.js pose la classe « etroit-64 » tant qu'elle ne l'est pas.
  const grandEcran = () => GRAND_ECRAN_CARTE.matches && !document.documentElement.classList.contains("etroit-64");
  // Animations réduites : demandé par l'appareil, ou par la bulle « Réglages d'affichage ».
  const MOUVEMENT_REDUIT = window.matchMedia("(prefers-reduced-motion: reduce)");
  const sansMouvement = () => MOUVEMENT_REDUIT.matches || document.documentElement.classList.contains("animations-reduites");
  // Tracé approximatif (ligne droite, raccord jusqu'à une gare ou un aéroport) : des points espacés.
  const POINTS_ESPACES = "0.1 10";
  // Au-delà de cet écart entre une étape et le bout du tracé, on dessine un raccord.
  const RACCORD_MIN_KM = 1;
  const COULEUR_PAR_DEFAUT = "#244B3E";
  // Vue de départ : le pays entier. Trois conventions, choisies sans mesure (conventions du projet) :
  // une île ou un morceau du pays compte s'il est à moins de 3° du morceau où se trouve la ville
  // (la Corse, oui ; la Guyane, non) ; un pays large de plus de 60° de longitude (Russie, Canada)
  // n'est pas montré en entier ; une ville côtière tombée dans la mer du fond simplifié est
  // rattachée à la terre la plus proche, à 0,3° au plus.
  const MORCEAU_PROCHE_DEG = 3;
  const PAYS_TROP_LARGE_DEG = 60;
  const COTE_DEG = [0.15, 0.3];
  const ECHANTILLONS_PAR_TRACE = 30;

  const vignette = document.getElementById("carte-vignette");
  const boutonAgrandir = document.getElementById("carte-agrandir");
  const boutonVoir = document.getElementById("voir-carte");
  const fenetre = document.getElementById("carte-fenetre");
  const liste = document.getElementById("carte-liste");
  const listeTexte = document.getElementById("carte-liste-texte");
  const info = document.getElementById("carte-info");
  const etatCarte = document.getElementById("carte-etat");
  const INFO_PAR_DEFAUT = info.textContent;

  let reponse = null;      // dernière réponse de /comparer
  let petite = null;       // la vignette : { carte, calque, cadre }
  let grande = null;       // la carte agrandie : { carte, calque, cadre }
  let pays = null;         // le fond de carte, une fois chargé
  let terres = [];         // chaque morceau de pays : { pays, anneau, boite }
  let chargement = null;   // promesse : Leaflet et le fond sont prêts

  // --- Ce que la carte trace : une option par segment ---

  // Le tracé affiché suit le mode choisi pour chaque segment (voyage à étapes) ; sans choix,
  // donc pour un trajet simple, c'est la première option de la liste, dans l'ordre du tri.
  function optionsTracees() {
    const choisis = modesChoisis(reponse); // null pour un segment sans mode retenu (trajet simple)
    const blocs = document.querySelectorAll("#segments .segment"); // un bloc de lignes par segment
    return reponse.segments.map((segment, rang) => {
      const premiere = blocs[rang] && blocs[rang].querySelector(".option");
      const mode = choisis[rang] || (premiere && premiere.dataset.mode);
      return segment.options.find((option) => option.mode === mode) || null;
    });
  }

  function estApproximatif(option) {
    return !option.trace || option.trace.approximatif;
  }

  // « Segment 1 : Paris → Lyon » puis « train, 436 km, 2 h 21, 1 kg CO₂e ».
  function decrire(segment, rang, option) {
    const titre = `Segment ${rang + 1} : ${segment.depart.ville} → ${segment.arrivee.ville}`;
    if (!option) return { titre, detail: "aucune option" };
    const morceaux = [
      MODES[option.mode].nom.toLowerCase(),
      `${nombre(option.distance_km)} km`,
      ecrireDuree(option.duree_min),
      // À plusieurs voyageurs : le CO₂ du groupe, et on le dit (duGroupe et enGroupe : app.js).
      option.co2_kg === 0 ? "aucune émission à l'usage" : `${ecrireCo2(duGroupe(option).co2_kg)}${enGroupe() ? ` pour ${VOYAGEURS} voyageurs` : ""}`,
    ];
    if (estApproximatif(option)) morceaux.push("tracé approximatif (ligne droite)");
    return { titre, detail: morceaux.join(", ") };
  }

  // Amène aux lignes d'un segment : la fenêtre se ferme, le titre du segment reçoit le focus.
  function allerAuSegment(rang) {
    if (fenetre.open) fenetre.close();
    const titre = document.getElementById(`titre-segment-${rang}`);
    if (!titre) return;
    titre.scrollIntoView();
    titre.focus();
  }

  // L'équivalent textuel de la carte. Deux copies : l'une dans la page, pour les lecteurs
  // d'écran seulement (du texte, sans lien : un lien invisible piégerait le clavier) ;
  // l'autre visible dans la carte agrandie, avec un lien vers chaque segment.
  function ecrireListes(options) {
    const lignes = reponse.segments.map((segment, rang) => decrire(segment, rang, options[rang]));
    listeTexte.replaceChildren(...lignes.map(({ titre, detail }) => creer("li", "", `${titre}, ${detail}`)));
    liste.replaceChildren(...lignes.map(({ titre, detail }, rang) => {
      const ligne = creer("li");
      const lien = creer("a", "", titre);
      lien.href = `#titre-segment-${rang}`;
      lien.addEventListener("click", (evenement) => { evenement.preventDefault(); allerAuSegment(rang); });
      ligne.append(lien, `, ${detail}`);
      return ligne;
    }));
  }

  // --- Chargement de Leaflet et du fond ---

  function charger() {
    if (chargement) return chargement;
    const leaflet = new Promise((pret, echec) => {
      const style = creer("link");
      style.rel = "stylesheet";
      style.href = "leaflet/leaflet.css";
      const script = creer("script");
      script.src = "leaflet/leaflet.js";
      script.addEventListener("load", pret);
      script.addEventListener("error", () => echec(new Error("leaflet.js n'a pas pu être chargé")));
      document.head.append(style, script);
    });
    const fond = fetch("donnees/fond_de_carte.json").then((reponseFond) => {
      if (!reponseFond.ok) throw new Error(`fond de carte : HTTP ${reponseFond.status}`);
      return reponseFond.json();
    });
    chargement = Promise.all([leaflet, fond]).then(([, contours]) => {
      pays = contours;
      // Chaque morceau de chaque pays (le continent, une île), avec la boîte qui l'entoure :
      // de quoi retrouver le pays d'une ville et cadrer la vue de départ.
      terres = [];
      pays.features.forEach((element, rang) => {
        element.properties.rang = rang;
        const polygones = element.geometry.type === "Polygon" ? [element.geometry.coordinates] : element.geometry.coordinates;
        for (const [anneau] of polygones) {
          const longitudes = anneau.map((point) => point[0]);
          const latitudes = anneau.map((point) => point[1]);
          terres.push({
            pays: rang, anneau,
            boite: [Math.min(...longitudes), Math.min(...latitudes), Math.max(...longitudes), Math.max(...latitudes)],
          });
        }
      });
    });
    chargement.catch(() => { chargement = null; }); // un nouvel essai sera possible
    return chargement;
  }

  function styleDuFond(duVoyage, grandeVue) {
    // Grande carte : la terre en clair sur la mer. Petite carte : pas de mer ; les pays du
    // voyage en blanc avec un contour net, les autres en contours pâles.
    if (grandeVue) return { color: "#66736C", weight: 1, fillColor: "#FBFBF7", fillOpacity: 1 };
    return duVoyage
      ? { color: "#4F5F57", weight: 1.25, fillColor: "#FFFFFF", fillOpacity: 1 }
      : { color: "#AEB8B1", weight: 0.75, fillColor: "#FFFFFF", fillOpacity: 0 };
  }

  // Crée une carte Leaflet dans un conteneur : la petite carte de la page, ou la grande vue.
  function creerVue(conteneur, grandeVue) {
    const carte = L.map(conteneur, {
      zoomControl: false,          // nos boutons les remplacent
      attributionControl: false,   // les mentions sont écrites sous la grande carte
      minZoom: 0,
      maxZoom: 12,                 // sans tuiles, zoomer plus ne montrerait rien de plus
      zoomSnap: grandeVue ? 0.25 : 0,
      maxBounds: [[-85, -180], [85, 180]],
      maxBoundsViscosity: 1,
      worldCopyJump: false,
      boxZoom: grandeVue,
      // Petite carte : la molette fait défiler la page, sauf après un clic sur la carte.
      scrollWheelZoom: grandeVue,
      // Animations réduites : la carte change de vue d'un coup, sans glissement ni fondu.
      zoomAnimation: !sansMouvement(),
      fadeAnimation: !sansMouvement(),
      markerZoomAnimation: !sansMouvement(),
      inertia: !sansMouvement(),
    });
    if (!grandeVue) {
      carte.on("click", () => carte.scrollWheelZoom.enable());
      carte.getContainer().addEventListener("mouseleave", () => carte.scrollWheelZoom.disable());
    }
    // Le fond : contours des pays, dessinés en une seule image (canvas), sans interaction.
    const fond = L.geoJSON(pays, {
      renderer: L.canvas({ padding: 0.5 }),
      interactive: false,
      style: () => styleDuFond(false, grandeVue),
    }).addTo(carte);
    carte.setView([46, 6], 4);
    return { carte, fond, calque: L.layerGroup().addTo(carte), cadre: null, cle: "", grandeVue };
  }

  // --- Pays du voyage et vue de départ ---

  function dansLAnneau(anneau, longitude, latitude) {
    let dedans = false;
    for (let i = 0, j = anneau.length - 1; i < anneau.length; j = i, i += 1) {
      const [xi, yi] = anneau[i];
      const [xj, yj] = anneau[j];
      if ((yi > latitude) !== (yj > latitude) && longitude < ((xj - xi) * (latitude - yi)) / (yj - yi) + xi) dedans = !dedans;
    }
    return dedans;
  }

  // Le morceau de pays où se trouve un point, ou null (en mer, ou très petit pays absent du fond).
  function terreEn(longitude, latitude) {
    return terres.find(({ boite, anneau }) => longitude >= boite[0] && longitude <= boite[2]
      && latitude >= boite[1] && latitude <= boite[3] && dansLAnneau(anneau, longitude, latitude)) || null;
  }

  // Une ville : si le fond simplifié la met dans la mer, on cherche la terre juste à côté.
  function terreDUneVille(lieu) {
    const [latitude, longitude] = dansLaCarte(lieu);
    let terre = terreEn(longitude, latitude);
    for (const ecart of COTE_DEG) {
      for (let angle = 0; angle < 8 && !terre; angle += 1) {
        terre = terreEn(longitude + ecart * Math.cos(angle * Math.PI / 4), latitude + ecart * Math.sin(angle * Math.PI / 4));
      }
    }
    return terre;
  }

  // Le pays « entier » autour d'un de ses morceaux : ce morceau et ceux qui en sont proches.
  // Renvoie null pour un pays trop large pour être montré en entier.
  function boiteDuPays(terre) {
    const [ouest, sud, est, nord] = terre.boite;
    const boite = L.latLngBounds([sud, ouest], [nord, est]);
    for (const autre of terres) {
      if (autre.pays !== terre.pays || autre === terre) continue;
      const longitude = (autre.boite[0] + autre.boite[2]) / 2;
      const latitude = (autre.boite[1] + autre.boite[3]) / 2;
      if (longitude > ouest - MORCEAU_PROCHE_DEG && longitude < est + MORCEAU_PROCHE_DEG
        && latitude > sud - MORCEAU_PROCHE_DEG && latitude < nord + MORCEAU_PROCHE_DEG) {
        boite.extend([[autre.boite[1], autre.boite[0]], [autre.boite[3], autre.boite[2]]]);
      }
    }
    return boite.getEast() - boite.getWest() > PAYS_TROP_LARGE_DEG ? null : boite;
  }

  // Les pays du voyage : ceux des étapes, et ceux que traversent les tracés affichés (pas
  // l'arc de l'avion, qui survole sans s'arrêter). Renvoie les morceaux de pays trouvés.
  function terresDuVoyage(options) {
    const trouvees = new Map(); // un morceau par pays : celui d'une étape d'abord
    const noter = (terre) => { if (terre && !trouvees.has(terre.pays)) trouvees.set(terre.pays, terre); };
    reponse.etapes.forEach((lieu) => noter(terreDUneVille(lieu)));
    for (const option of options) {
      if (!option || option.mode === "avion" || estApproximatif(option)) continue;
      const points = option.trace.points;
      const pas = Math.max(1, Math.floor(points.length / ECHANTILLONS_PAR_TRACE));
      for (let rang = 0; rang < points.length; rang += pas) {
        const [longitude, latitude] = points[rang];
        noter(terreEn(((longitude + 180) % 360 + 360) % 360 - 180, latitude));
      }
    }
    return [...trouvees.values()];
  }

  // --- Géométrie ---

  // Les tracés arrivent en [longitude, latitude]. Un trajet qui passe le méridien 180° (Tokyo–
  // Los Angeles) a des longitudes qui sautent ou dépassent 180 : on les déroule, puis on coupe
  // le tracé en deux morceaux au bord de la carte, pour qu'il ne la retraverse pas d'un trait.
  // Renvoie une liste de morceaux, chacun en [latitude, longitude] (l'ordre de Leaflet).
  function decouper(points) {
    const morceaux = [[]];
    let precedent = null;
    let decalage = 0;
    for (const [longitudeLue, latitude] of points) {
      let longitude = longitudeLue + decalage;
      if (precedent) {
        while (longitude - precedent.longitude > 180) { longitude -= 360; decalage -= 360; }
        while (longitude - precedent.longitude < -180) { longitude += 360; decalage += 360; }
      }
      const tour = Math.floor((longitude + 180) / 360); // 0 : sur la carte ; 1 ou -1 : au-delà d'un bord
      if (precedent && tour !== precedent.tour) {
        const bord = 360 * Math.max(tour, precedent.tour) - 180;
        const part = (bord - precedent.longitude) / (longitude - precedent.longitude);
        const latitudeAuBord = precedent.latitude + part * (latitude - precedent.latitude);
        const versLEst = longitude > precedent.longitude;
        morceaux[morceaux.length - 1].push([latitudeAuBord, versLEst ? 180 : -180]);
        morceaux.push([[latitudeAuBord, versLEst ? -180 : 180]]);
      }
      morceaux[morceaux.length - 1].push([latitude, longitude - 360 * tour]);
      precedent = { longitude, latitude, tour };
    }
    return morceaux.filter((morceau) => morceau.length > 1);
  }

  // Le point situé à mi-longueur du plus long morceau : c'est là que se place le pictogramme.
  function milieu(carte, morceaux) {
    const longueurs = morceaux.map((morceau) => {
      let total = 0;
      for (let rang = 1; rang < morceau.length; rang += 1) total += carte.distance(morceau[rang - 1], morceau[rang]);
      return total;
    });
    const rangDuPlusLong = longueurs.indexOf(Math.max(...longueurs));
    const morceau = morceaux[rangDuPlusLong];
    let reste = longueurs[rangDuPlusLong] / 2;
    for (let rang = 1; rang < morceau.length; rang += 1) {
      const pas = carte.distance(morceau[rang - 1], morceau[rang]);
      if (pas >= reste && pas > 0) {
        const part = reste / pas;
        return [
          morceau[rang - 1][0] + part * (morceau[rang][0] - morceau[rang - 1][0]),
          morceau[rang - 1][1] + part * (morceau[rang][1] - morceau[rang - 1][1]),
        ];
      }
      reste -= pas;
    }
    return morceau[0];
  }

  function dansLaCarte(lieu) {
    const longitude = ((lieu.lon + 180) % 360 + 360) % 360 - 180;
    return [lieu.lat, longitude];
  }

  // --- Dessin ---

  function trait(mode) {
    const defini = (reponse.modes.find((m) => m.id === mode) || {}).trait;
    return defini || { couleur: COULEUR_PAR_DEFAUT, tirets: "", nom: "trait continu" };
  }

  function styleDuTrace(option, epaisseur) {
    const { couleur, tirets } = trait(option.mode);
    return estApproximatif(option)
      ? { color: couleur, weight: epaisseur + 1, dashArray: POINTS_ESPACES, lineCap: "round" }
      : { color: couleur, weight: epaisseur, dashArray: tirets || null, lineCap: "butt" };
  }

  function montrerInfo(rang, option) {
    const { titre, detail } = decrire(reponse.segments[rang], rang, option);
    info.textContent = `${titre}, ${detail}.`;
  }

  // Pictogramme du mode au milieu du segment (grande carte) : un lien, donc atteignable au
  // clavier et activable avec Entrée. Son nom dit tout ce que le survol affiche.
  function construireBadge(carte, rang, option, position) {
    const { titre, detail } = decrire(reponse.segments[rang], rang, option);
    const lien = creer("a");
    lien.href = `#titre-segment-${rang}`;
    lien.setAttribute("aria-label", `${titre}, ${detail}. Aller aux options de ce segment.`);
    lien.innerHTML = `<svg aria-hidden="true" width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${PICTOS[option.mode] || ""}</svg>`;
    lien.style.color = trait(option.mode).couleur;
    lien.addEventListener("click", (evenement) => { evenement.preventDefault(); allerAuSegment(rang); });
    lien.addEventListener("mouseenter", () => montrerInfo(rang, option));
    lien.addEventListener("focus", () => {
      montrerInfo(rang, option);
      // Un pictogramme hors de la vue : on y amène la carte, au lieu de laisser le navigateur
      // faire défiler l'intérieur de la carte (ce qui la décalerait).
      carte.panInside(position, { padding: [40, 40], animate: false });
      const cadre = carte.getContainer();
      cadre.scrollTop = 0;
      cadre.scrollLeft = 0;
    });
    return L.marker(position, {
      icon: L.divIcon({ className: "carte-badge", html: lien, iconSize: [32, 32] }),
      keyboard: false, // c'est le lien, à l'intérieur, qui reçoit le focus
      zIndexOffset: 1000,
    });
  }

  // Étape : pastille numérotée, avec le nom de la ville sur la grande carte seulement.
  function construireEtape(lieu, rang, avecNom) {
    const bloc = creer("div", "carte-etape");
    bloc.append(creer("span", `carte-numero${avecNom ? "" : " petit"}`, String(rang + 1)));
    if (avecNom) bloc.append(creer("span", "carte-ville", lieu.ville));
    // Décorative pour les lecteurs d'écran : les étapes sont dans le titre et dans la liste.
    bloc.setAttribute("aria-hidden", "true");
    const cote = avecNom ? 26 : 18;
    return L.marker(dansLaCarte(lieu), {
      icon: L.divIcon({ className: "", html: bloc, iconSize: [cote, cote], iconAnchor: [cote / 2, cote / 2] }),
      interactive: false,
      keyboard: false,
    });
  }

  function dessiner(vue) {
    if (!vue || !reponse) return;
    const { carte, calque, grandeVue } = vue;
    const interactive = grandeVue; // survol, clic, pictogrammes : sur la grande carte seulement
    calque.clearLayers();
    const options = optionsTracees();
    // Vue de départ : le pays entier si toutes les étapes sont dans le même pays, sinon
    // l'ensemble des pays du voyage ; elle contient toujours les étapes et les tracés.
    const duVoyage = terresDuVoyage(options);
    const paysDuVoyage = new Set(duVoyage.map((terre) => terre.pays));
    vue.fond.setStyle((element) => styleDuFond(paysDuVoyage.has(element.properties.rang), grandeVue));
    const cadre = L.latLngBounds(reponse.etapes.map(dansLaCarte));
    for (const terre of duVoyage) {
      const boite = boiteDuPays(terre);
      if (boite) cadre.extend(boite);
    }

    reponse.segments.forEach((segment, rang) => {
      const option = options[rang];
      if (!option) return;
      const extremites = [segment.depart, segment.arrivee].map(dansLaCarte);
      const points = option.trace && option.trace.points.length > 1
        ? option.trace.points
        : [[segment.depart.lon, segment.depart.lat], [segment.arrivee.lon, segment.arrivee.lat]];
      const morceaux = decouper(points);
      if (!morceaux.length) return;
      const style = styleDuTrace(option, interactive ? 4 : 3);

      // Raccords : quand le tracé commence à une gare ou à un aéroport, des points espacés le
      // relient à l'étape (le trajet jusque-là n'est pas tracé par nos sources).
      const raccords = [];
      const debut = morceaux[0][0];
      const fin = morceaux[morceaux.length - 1].slice(-1)[0];
      if (carte.distance(extremites[0], debut) > RACCORD_MIN_KM * 1000) raccords.push([extremites[0], debut]);
      if (carte.distance(fin, extremites[1]) > RACCORD_MIN_KM * 1000) raccords.push([fin, extremites[1]]);

      // Un liseré blanc sous le trait : il reste lisible sur les frontières et les côtes.
      L.polyline(morceaux, { color: "#FFFFFF", weight: style.weight + 4, opacity: 0.9, interactive: false }).addTo(calque);
      if (raccords.length) {
        L.polyline(raccords, { color: style.color, weight: style.weight, dashArray: POINTS_ESPACES, lineCap: "round", interactive: false }).addTo(calque);
      }
      L.polyline(morceaux, { ...style, interactive: false }).addTo(calque);
      morceaux.forEach((morceau) => cadre.extend(morceau));
      if (!interactive) return; // la vignette s'arrête là : le fond, les étapes, le tracé

      // Zone sensible de 24 px de large autour du trait, invisible : survol et clic.
      const sensible = L.polyline(morceaux, { color: "#000000", opacity: 0, weight: 24 }).addTo(calque);
      sensible.on("mouseover", () => montrerInfo(rang, option));
      sensible.on("click", () => allerAuSegment(rang));
      // Gares, arrêts, aéroports du trajet retenu : un petit cercle.
      for (const position of option.positions || []) {
        L.circleMarker(dansLaCarte(position), {
          radius: 5, color: style.color, weight: 2, fillColor: "#FFFFFF", fillOpacity: 1, interactive: false,
        }).addTo(calque);
      }
      construireBadge(carte, rang, option, milieu(carte, morceaux)).addTo(calque);
    });

    reponse.etapes.forEach((lieu, rang) => construireEtape(lieu, rang, interactive).addTo(calque));
    // On ne recadre que si la vue de départ a changé (autre voyage, autres pays traversés) :
    // un simple changement de mode garde l'échelle choisie par l'utilisateur.
    const cle = `${reponse.etapes.map((lieu) => lieu.nom).join("|")}|${cadre.toBBoxString()}`;
    vue.cadre = cadre;
    if (cle !== vue.cle) cadrer(vue);
    vue.cle = cle;
    if (interactive) info.textContent = INFO_PAR_DEFAUT;
  }

  function cadrer(vue) {
    if (!vue || !vue.cadre) return;
    const marge = vue.grandeVue ? 30 : 6;
    vue.carte.fitBounds(vue.cadre, { padding: [marge, marge], maxZoom: 10, animate: false });
  }

  // --- Légende (grande carte) : un échantillon de trait et son nom, pour chaque mode proposé ---

  const NS = "http://www.w3.org/2000/svg";

  function dessin(largeur, hauteur, forme, attributs) {
    const svg = document.createElementNS(NS, "svg");
    for (const [nom, valeur] of Object.entries({ width: largeur, height: hauteur, viewBox: `0 0 ${largeur} ${hauteur}`, "aria-hidden": "true" })) svg.setAttribute(nom, valeur);
    const element = document.createElementNS(NS, forme);
    for (const [nom, valeur] of Object.entries(attributs)) if (valeur) element.setAttribute(nom, valeur);
    svg.append(element);
    return svg;
  }

  function echantillon(couleur, tirets, arrondi) {
    return dessin(64, 12, "line", {
      x1: 2, y1: 6, x2: 62, y2: 6, stroke: couleur, "stroke-width": arrondi ? 5 : 4,
      "stroke-linecap": arrondi ? "round" : "butt", "stroke-dasharray": tirets,
    });
  }

  function ecrireLegende() {
    const proposes = new Set(reponse.segments.flatMap((segment) => segment.options.map((option) => option.mode)));
    const lignes = reponse.modes.filter((mode) => proposes.has(mode.id)).map((mode) => {
      const ligne = creer("li");
      ligne.append(echantillon(mode.trait.couleur, mode.trait.tirets, false), `${mode.nom} : ${mode.trait.nom}`);
      return ligne;
    });
    const approximatif = creer("li");
    approximatif.append(echantillon("#263E35", POINTS_ESPACES, true), "Points espacés : tracé approximatif (ligne droite), ou trajet non tracé jusqu'à la gare ou l'aéroport");
    const etape = creer("li");
    etape.append(creer("span", "carte-numero", "1"), "Pastille numérotée : étape du voyage, dans l'ordre");
    etape.firstChild.setAttribute("aria-hidden", "true");
    const arret = creer("li");
    arret.append(dessin(26, 14, "circle", { cx: 13, cy: 7, r: 5, fill: "#FFFFFF", stroke: "#263E35", "stroke-width": 2 }), "Petit cercle : gare, arrêt ou aéroport du trajet retenu");
    document.getElementById("carte-legende").replaceChildren(...lignes, approximatif, etape, arret);
  }

  // --- La petite carte (grand écran) ---

  async function montrerVignette() {
    if (!reponse || !grandEcran()) return;
    vignette.hidden = false;
    try {
      await charger();
      if (!petite) petite = creerVue("carte-vignette-fond", false);
      petite.carte.invalidateSize();
      dessiner(petite);
    } catch (erreur) {
      // Sans carte, rien à montrer : on la retire, la liste et les lignes suffisent.
      console.error("Carte indisponible :", erreur);
      vignette.hidden = true;
    }
  }

  // La fenêtre passe sous le seuil : la petite carte disparaît (style.css), le bouton
  // « Voir la carte » la remplace. Au retour, Leaflet doit remesurer sa place.
  GRAND_ECRAN_CARTE.addEventListener("change", () => { if (grandEcran()) montrerVignette(); });
  // Même chose quand un réglage d'affichage change la place disponible (taille du texte).
  document.addEventListener("reglages-affichage", () => { if (grandEcran()) montrerVignette(); });

  // --- La carte agrandie : une fenêtre par-dessus la page ---

  async function agrandir() {
    if (!reponse) return;
    // showModal : le navigateur garde le focus dans la fenêtre, la ferme avec Échap, et rend
    // le focus au bouton qui l'a ouverte (la vignette, ou « Voir la carte »).
    fenetre.showModal();
    etatCarte.textContent = pays ? "" : "Chargement de la carte…";
    try {
      await charger();
      if (!grande) grande = creerVue("carte-fond", true);
      etatCarte.textContent = "";
      grande.carte.invalidateSize(); // la fenêtre vient d'apparaître : Leaflet doit remesurer sa place
      grande.cle = "";               // chaque ouverture repart de la vue de départ
      dessiner(grande);
    } catch (erreur) {
      console.error("Carte indisponible :", erreur);
      etatCarte.textContent = "La carte n'a pas pu être chargée. La liste ci-dessous donne les mêmes informations.";
    }
  }

  boutonAgrandir.addEventListener("click", agrandir);
  boutonVoir.addEventListener("click", agrandir);
  document.getElementById("carte-fermer").addEventListener("click", () => fenetre.close());
  // Un clic à côté de la fenêtre (sur le voile) la ferme aussi.
  fenetre.addEventListener("click", (evenement) => { if (evenement.target === fenetre) fenetre.close(); });

  // Boutons de la grande carte (au-dessus) et de la petite (posés dessus) : la même chose que
  // les flèches et les touches + et −, et de quoi déplacer la carte sans la faire glisser.
  const PAS = 120; // pixels par appui
  const ACTIONS = {
    "zoom-avant": (vue) => vue.carte.zoomIn(1, { animate: !sansMouvement() }),
    "zoom-arriere": (vue) => vue.carte.zoomOut(1, { animate: !sansMouvement() }),
    gauche: (vue) => vue.carte.panBy([-PAS, 0], { animate: !sansMouvement() }),
    droite: (vue) => vue.carte.panBy([PAS, 0], { animate: !sansMouvement() }),
    haut: (vue) => vue.carte.panBy([0, -PAS], { animate: !sansMouvement() }),
    bas: (vue) => vue.carte.panBy([0, PAS], { animate: !sansMouvement() }),
    ensemble: (vue) => cadrer(vue), // retour à la vue de départ
  };
  function brancherOutils(selecteur, laVue) {
    document.querySelector(selecteur).addEventListener("click", (evenement) => {
      const bouton = evenement.target.closest("button[data-action]");
      if (bouton && laVue()) ACTIONS[bouton.dataset.action](laVue());
    });
  }
  brancherOutils(".carte-outils", () => grande);
  brancherOutils(".carte-vignette-outils", () => petite);

  // --- Ce qu'app.js appelle ---

  // Une nouvelle réponse de /comparer vient d'être affichée.
  function preparer(nouvelleReponse) {
    reponse = nouvelleReponse;
    const trajet = reponse.etapes.map((lieu) => lieu.ville).join(" → ");
    boutonAgrandir.setAttribute("aria-label", `Agrandir la carte du voyage ${trajet}`);
    document.getElementById("carte-vignette-fond").setAttribute("aria-label", `Carte du voyage ${trajet}`);
    document.getElementById("titre-carte").textContent = `Carte du voyage ${trajet}`;
    ecrireLegende();
    mettreAJour();
    // Grand écran : la petite carte (Leaflet et le fond sont alors chargés d'office).
    // Téléphone : rien n'est chargé tant que « Voir la carte » n'est pas utilisé.
    montrerVignette();
  }

  // Le tracé à montrer a changé : mode choisi pour un segment, tri des lignes.
  function mettreAJour() {
    if (!reponse) return;
    ecrireListes(optionsTracees());
    if (petite && !vignette.hidden && grandEcran()) dessiner(petite);
    if (grande && fenetre.open) dessiner(grande);
  }

  return { preparer, mettreAJour };
})();
