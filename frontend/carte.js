// Carte du voyage (chantier 2b) : les étapes numérotées et, pour chaque segment, le tracé du
// mode choisi. Elle s'appuie sur Leaflet, hébergé dans frontend/leaflet/ : le navigateur ne
// demande rien à un autre site (pas de tuiles : le fond est notre fichier de contours des pays).
//
// Règles suivies ici :
// - tout ce que la carte montre est aussi écrit dans la liste « carte-liste » (lecteurs d'écran,
//   carte repliée, carte qui ne charge pas) ;
// - un mode se reconnaît au dessin de son trait et à son pictogramme, jamais à sa seule couleur ;
// - Leaflet et le fond de carte (442 Ko) ne sont chargés que quand la carte est dépliée.
//
// Ce fichier est chargé avant app.js et utilise ses outils (MODES, PICTOS, creer, nombre,
// ecrireDuree, ecrireCo2, modesChoisis) au moment des appels, pas au chargement.

const carteDuVoyage = (() => {
  const LARGEUR_ORDINATEUR = "(min-width: 44rem)"; // même seuil que style.css
  // Tracé approximatif (ligne droite, raccord jusqu'à une gare ou un aéroport) : des points espacés.
  const POINTS_ESPACES = "0.1 10";
  // Au-delà de cet écart entre une étape et le bout du tracé, on dessine un raccord.
  const RACCORD_MIN_KM = 1;
  const COULEUR_PAR_DEFAUT = "#244B3E";

  const zone = document.getElementById("carte-zone");
  const bascule = document.getElementById("carte-bascule");
  const liste = document.getElementById("carte-liste");
  const info = document.getElementById("carte-info");
  const etatCarte = document.getElementById("carte-etat");
  const choix = document.getElementById("carte-choix");
  const choixMode = document.getElementById("carte-mode");
  const INFO_PAR_DEFAUT = info.textContent;

  let reponse = null;     // dernière réponse de /comparer
  let carte = null;       // la carte Leaflet, créée au premier dépliage
  let calque = null;      // tout ce qui change avec les modes choisis
  let vue = null;         // cadre de la vue d'ensemble
  let chargement = null;  // promesse : Leaflet et le fond sont prêts

  // --- Ce que la carte affiche : une ligne par segment ---

  // L'option tracée pour chaque segment : le mode choisi sur les cartes de résultats, ou, pour
  // un trajet simple, celui de la liste déroulante. null si le segment n'a aucune option.
  function optionsTracees() {
    const modes = reponse.segments.length > 1 ? modesChoisis(reponse) : [choixMode.value];
    return reponse.segments.map((segment, rang) => segment.options.find((option) => option.mode === modes[rang]) || null);
  }

  function estApproximatif(option) {
    return !option.trace || option.trace.approximatif;
  }

  // « Segment 1 : Paris → Lyon » puis « train, 436 km, 2 h 21, 1 kg CO₂e ».
  function decrire(segment, rang, option) {
    const titre = `Segment ${rang + 1} : ${segment.depart.ville} → ${segment.arrivee.ville}`;
    if (!option) return { titre, detail: "aucun mode choisi" };
    const morceaux = [
      MODES[option.mode].nom.toLowerCase(),
      `${nombre(option.distance_km)} km`,
      ecrireDuree(option.duree_min),
      option.co2_kg === 0 ? "aucune émission à l'usage" : ecrireCo2(option.co2_kg),
    ];
    if (estApproximatif(option)) morceaux.push("tracé approximatif (ligne droite)");
    return { titre, detail: morceaux.join(", ") };
  }

  // Amène aux cartes de résultats d'un segment : le titre du segment reçoit le focus.
  function allerAuSegment(rang) {
    const titre = document.getElementById(`titre-segment-${rang}`);
    if (!titre) return;
    titre.scrollIntoView();
    titre.focus();
  }

  // L'équivalent textuel de la carte, toujours affiché.
  function ecrireListe(options) {
    liste.replaceChildren(...reponse.segments.map((segment, rang) => {
      const { titre, detail } = decrire(segment, rang, options[rang]);
      const ligne = creer("li");
      const lien = creer("a", "", titre);
      lien.href = `#titre-segment-${rang}`;
      lien.addEventListener("click", (evenement) => { evenement.preventDefault(); allerAuSegment(rang); });
      ligne.append(lien, `, ${detail}`);
      return ligne;
    }));
  }

  // --- Chargement de Leaflet et du fond, à la demande ---

  function charger() {
    if (chargement) return chargement;
    etatCarte.textContent = "Chargement de la carte…";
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
    chargement = Promise.all([leaflet, fond]).then(([, pays]) => {
      creerCarte(pays);
      etatCarte.textContent = "";
    });
    return chargement;
  }

  function creerCarte(pays) {
    carte = L.map("carte-fond", {
      zoomControl: false,          // nos boutons, au-dessus de la carte, les remplacent
      attributionControl: false,   // les mentions sont écrites sous la carte
      minZoom: 1,
      maxZoom: 12,                 // sans tuiles, zoomer plus ne montrerait rien de plus
      zoomSnap: 0.25,
      maxBounds: [[-85, -180], [85, 180]],
      maxBoundsViscosity: 1,
      worldCopyJump: false,
    });
    // Le fond : contours des pays, dessinés en une seule image (canvas), sans interaction.
    L.geoJSON(pays, {
      renderer: L.canvas({ padding: 0.5 }),
      interactive: false,
      style: { color: "#66736C", weight: 1, fillColor: "#FBFBF7", fillOpacity: 1 },
    }).addTo(carte);
    calque = L.layerGroup().addTo(carte);
    carte.setView([46, 6], 4);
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
  function milieu(morceaux) {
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

  function styleDuTrace(option) {
    const { couleur, tirets } = trait(option.mode);
    return estApproximatif(option)
      ? { color: couleur, weight: 5, dashArray: POINTS_ESPACES, lineCap: "round" }
      : { color: couleur, weight: 4, dashArray: tirets || null, lineCap: "butt" };
  }

  function montrerInfo(rang, option) {
    const { titre, detail } = decrire(reponse.segments[rang], rang, option);
    info.textContent = `${titre}, ${detail}.`;
  }

  // Pictogramme du mode au milieu du segment : un lien, donc atteignable au clavier (Tab) et
  // activable avec Entrée. Son nom, pour les lecteurs d'écran, dit tout ce que le survol affiche.
  function construireBadge(rang, option, position) {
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

  function construireEtape(lieu, rang) {
    const bloc = creer("div", "carte-etape");
    bloc.append(creer("span", "carte-numero", String(rang + 1)), creer("span", "carte-ville", lieu.ville));
    // Décorative pour les lecteurs d'écran : les étapes sont dans le titre et dans la liste.
    bloc.setAttribute("aria-hidden", "true");
    return L.marker(dansLaCarte(lieu), {
      icon: L.divIcon({ className: "", html: bloc, iconSize: [26, 26], iconAnchor: [13, 13] }),
      interactive: false,
      keyboard: false,
    });
  }

  function dessiner() {
    if (!carte || !reponse) return;
    calque.clearLayers();
    const options = optionsTracees();
    const cadre = L.latLngBounds(reponse.etapes.map(dansLaCarte));

    reponse.segments.forEach((segment, rang) => {
      const option = options[rang];
      if (!option) return;
      const extremites = [segment.depart, segment.arrivee].map(dansLaCarte);
      const points = option.trace && option.trace.points.length > 1
        ? option.trace.points
        : [[segment.depart.lon, segment.depart.lat], [segment.arrivee.lon, segment.arrivee.lat]];
      const morceaux = decouper(points);
      if (!morceaux.length) return;
      const style = styleDuTrace(option);

      // Raccords : quand le tracé commence à une gare ou à un aéroport, des points espacés le
      // relient à l'étape (le trajet jusque-là n'est pas tracé par nos sources).
      const raccords = [];
      const debut = morceaux[0][0];
      const fin = morceaux[morceaux.length - 1].slice(-1)[0];
      if (carte.distance(extremites[0], debut) > RACCORD_MIN_KM * 1000) raccords.push([extremites[0], debut]);
      if (carte.distance(fin, extremites[1]) > RACCORD_MIN_KM * 1000) raccords.push([fin, extremites[1]]);

      // Un liseré blanc sous le trait : il reste lisible sur les frontières et les côtes.
      L.polyline(morceaux, { color: "#FFFFFF", weight: 8, opacity: 0.9, interactive: false }).addTo(calque);
      if (raccords.length) {
        L.polyline(raccords, { color: style.color, weight: 4, dashArray: POINTS_ESPACES, lineCap: "round", interactive: false }).addTo(calque);
      }
      L.polyline(morceaux, { ...style, interactive: false }).addTo(calque);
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
      construireBadge(rang, option, milieu(morceaux)).addTo(calque);
      morceaux.forEach((morceau) => cadre.extend(morceau));
    });

    reponse.etapes.forEach((lieu, rang) => construireEtape(lieu, rang).addTo(calque));
    vue = cadre;
    vueDEnsemble();
    info.textContent = INFO_PAR_DEFAUT;
  }

  function vueDEnsemble() {
    if (carte && vue) carte.fitBounds(vue, { padding: [45, 45], maxZoom: 10, animate: false });
  }

  // --- Légende : un échantillon de trait et son nom, pour chaque mode proposé dans ce voyage ---

  function echantillon(couleur, tirets, arrondi) {
    const NS = "http://www.w3.org/2000/svg";
    const dessin = document.createElementNS(NS, "svg");
    dessin.setAttribute("width", "64");
    dessin.setAttribute("height", "12");
    dessin.setAttribute("viewBox", "0 0 64 12");
    dessin.setAttribute("aria-hidden", "true");
    const ligne = document.createElementNS(NS, "line");
    for (const [nom, valeur] of Object.entries({
      x1: 2, y1: 6, x2: 62, y2: 6, stroke: couleur, "stroke-width": arrondi ? 5 : 4, "stroke-linecap": arrondi ? "round" : "butt",
    })) ligne.setAttribute(nom, valeur);
    if (tirets) ligne.setAttribute("stroke-dasharray", tirets);
    dessin.append(ligne);
    return dessin;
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
    // Gare, arrêt ou aéroport : le même petit cercle que sur la carte.
    const NS = "http://www.w3.org/2000/svg";
    const arret = creer("li");
    const dessin = document.createElementNS(NS, "svg");
    for (const [nom, valeur] of Object.entries({ width: 26, height: 14, viewBox: "0 0 26 14", "aria-hidden": "true" })) dessin.setAttribute(nom, valeur);
    const cercle = document.createElementNS(NS, "circle");
    for (const [nom, valeur] of Object.entries({ cx: 13, cy: 7, r: 5, fill: "#FFFFFF", stroke: "#263E35", "stroke-width": 2 })) cercle.setAttribute(nom, valeur);
    dessin.append(cercle);
    arret.append(dessin, "Petit cercle : gare, arrêt ou aéroport du trajet retenu");
    document.getElementById("carte-legende").replaceChildren(...lignes, approximatif, etape, arret);
  }

  // --- Déplier, replier ---

  async function ouvrir() {
    zone.hidden = false;
    bascule.setAttribute("aria-expanded", "true");
    bascule.textContent = "Masquer la carte";
    try {
      await charger();
      carte.invalidateSize(); // la zone vient d'apparaître : Leaflet doit remesurer sa place
      dessiner();
    } catch (erreur) {
      console.error("Carte indisponible :", erreur);
      chargement = null; // un nouvel essai sera possible
      etatCarte.textContent = "La carte n'a pas pu être chargée. La liste ci-dessus donne les mêmes informations.";
    }
  }

  function fermer() {
    zone.hidden = true;
    bascule.setAttribute("aria-expanded", "false");
    bascule.textContent = "Afficher la carte";
  }

  bascule.addEventListener("click", () => (zone.hidden ? ouvrir() : fermer()));

  // Boutons au-dessus de la carte : la même chose que les flèches et les touches + et −,
  // et de quoi déplacer la carte sans la faire glisser.
  const PAS = 120; // pixels par appui
  const ACTIONS = {
    "zoom-avant": () => carte.zoomIn(1),
    "zoom-arriere": () => carte.zoomOut(1),
    gauche: () => carte.panBy([-PAS, 0]),
    droite: () => carte.panBy([PAS, 0]),
    haut: () => carte.panBy([0, -PAS]),
    bas: () => carte.panBy([0, PAS]),
    ensemble: vueDEnsemble,
  };
  document.querySelector(".carte-outils").addEventListener("click", (evenement) => {
    const bouton = evenement.target.closest("button[data-action]");
    if (bouton && carte) ACTIONS[bouton.dataset.action]();
  });

  choixMode.addEventListener("change", () => mettreAJour());

  // --- Ce qu'app.js appelle ---

  // Une nouvelle réponse de /comparer vient d'être affichée.
  function preparer(nouvelleReponse) {
    reponse = nouvelleReponse;
    const simple = reponse.segments.length === 1;
    const options = simple ? reponse.segments[0].options.filter((option) => MODES[option.mode]) : [];
    // Trajet simple : la liste déroulante propose les modes trouvés ; au départ, le moins émetteur.
    choix.hidden = !simple || options.length === 0;
    const ordre = Object.keys(MODES);
    choixMode.replaceChildren(...[...options].sort((a, b) => ordre.indexOf(a.mode) - ordre.indexOf(b.mode)).map((option) => {
      const ligne = creer("option", "", MODES[option.mode].nom);
      ligne.value = option.mode;
      return ligne;
    }));
    const moinsEmetteur = [...options].sort((a, b) => a.co2_kg - b.co2_kg)[0];
    if (moinsEmetteur) choixMode.value = moinsEmetteur.mode;
    ecrireLegende();
    mettreAJour();
    // Sur un écran large, la carte est dépliée d'emblée ; sur téléphone, elle reste repliée
    // pour ne pas rallonger la page ni charger 600 Ko que le visiteur n'a pas demandés.
    if (zone.hidden && window.matchMedia(LARGEUR_ORDINATEUR).matches) ouvrir();
  }

  // Un mode vient d'être choisi (sur une carte de résultat, par un raccourci, ou dans la liste).
  function mettreAJour() {
    if (!reponse) return;
    ecrireListe(optionsTracees());
    if (!zone.hidden) dessiner();
  }

  return { preparer, mettreAJour };
})();
