// Bulle « Réglages d'affichage », commune à toutes les pages.
//
// C'est un complément de confort : le site reste utilisable sans elle, et suit déjà les
// réglages de l'appareil (taille de texte du navigateur, contraste renforcé, animations
// réduites) grâce à style.css. La bulle ne fait qu'ajouter.
//
// Comment ça marche :
// - chaque réglage pose une classe sur l'élément <html> (« texte-150 », « contraste-renforce »…) ;
//   tout le reste est dans style.css. Aucun style n'est écrit dans la page : la politique de
//   sécurité de contenu (default-src 'self') l'interdirait ;
// - les préférences sont gardées dans le navigateur (localStorage), jamais envoyées au serveur ;
//   si le navigateur refuse, elles valent pour la page en cours ;
// - ce fichier est chargé dans l'en-tête de chaque page : les classes sont posées avant
//   l'affichage, puis la bulle est construite quand la page est prête.

(() => {
  const CLE = "reglages-affichage";
  const racine = document.documentElement;
  const TAILLES = [100, 125, 150, 200]; // en % de la taille de texte du navigateur
  // Les cases à cocher : nom gardé en mémoire, classe posée sur <html>, textes du panneau.
  // « media » : le réglage de l'appareil que le site suit déjà sans la bulle.
  const CASES = [
    { nom: "contraste", classe: "contraste-renforce", libelle: "Contraste renforcé",
      aide: "Textes plus foncés, fond blanc, contours plus marqués.", media: "(prefers-contrast: more)" },
    { nom: "espacement", classe: "espacement-texte", libelle: "Espacement du texte augmenté",
      aide: "Lignes, lettres, mots et paragraphes plus espacés." },
    { nom: "liens", classe: "liens-soulignes", libelle: "Liens soulignés",
      aide: "Tous les liens sont soulignés, y compris ceux du menu." },
    { nom: "animations", classe: "animations-reduites", libelle: "Animations réduites",
      aide: "La carte change de vue sans mouvement.", media: "(prefers-reduced-motion: reduce)" },
  ];
  const DEJA_DEMANDE = "Déjà demandé par les réglages de votre appareil : le site le suit.";
  // Largeurs (en rem) où style.css passe à la mise en page « grand écran ». Avec un texte
  // agrandi, il faut une fenêtre plus large d'autant : sinon la page garde sa mise en page
  // de téléphone, comme avec le zoom du navigateur (classes « etroit-44 » et « etroit-64 »).
  // Second nombre : la largeur demandée quand le texte est agrandi. La petite carte (64) en
  // demande un peu plus, 72 : à côté d'elle, la colonne du nom des modes devenait trop étroite.
  const SEUILS = [[44, 44], [64, 72]];
  const SERRE = 24; // en rem : en dessous, le texte agrandi n'a plus la place de la mise en page de téléphone

  let memoireDisponible = true;
  let reglages = lire();

  function parDefaut() {
    const valeurs = { taille: 100, masquee: false };
    for (const reglage of CASES) valeurs[reglage.nom] = false;
    return valeurs;
  }

  // Lit les préférences gardées. Une valeur absente ou inattendue redevient la valeur par défaut.
  function lire() {
    const valeurs = parDefaut();
    try {
      const gardees = JSON.parse(localStorage.getItem(CLE) || "{}") || {};
      if (TAILLES.includes(gardees.taille)) valeurs.taille = gardees.taille;
      for (const nom of Object.keys(valeurs)) if (gardees[nom] === true) valeurs[nom] = true;
    } catch (erreur) {
      memoireDisponible = false; // stockage interdit ou contenu illisible : on continue sans
    }
    return valeurs;
  }

  function garder() {
    try {
      localStorage.setItem(CLE, JSON.stringify(reglages));
      memoireDisponible = true;
    } catch (erreur) {
      memoireDisponible = false; // les réglages valent pour cette page seulement
    }
  }

  // Avec un texte agrandi, dit pour chaque seuil si la fenêtre est trop étroite pour la mise
  // en page « grand écran ».
  function mesurerLaPlace() {
    const facteur = reglages.taille / 100;
    for (const [seuil, place] of SEUILS) {
      const etroit = facteur > 1 && !window.matchMedia(`(min-width: ${place * facteur}rem)`).matches;
      racine.classList.toggle(`etroit-${seuil}`, etroit);
    }
    // Fenêtre de moins de 24 fois la taille du texte agrandi : mise en page « serrée » (style.css).
    racine.classList.toggle("serre", facteur > 1 && !window.matchMedia(`(min-width: ${SERRE * facteur}rem)`).matches);
  }

  // Pose les classes sur <html>, puis prévient les autres scripts (la carte se remesure).
  function appliquer() {
    for (const taille of TAILLES) racine.classList.toggle(`texte-${taille}`, taille !== 100 && taille === reglages.taille);
    for (const reglage of CASES) racine.classList.toggle(reglage.classe, reglages[reglage.nom]);
    mesurerLaPlace();
    document.dispatchEvent(new CustomEvent("reglages-affichage"));
  }

  appliquer();
  window.addEventListener("resize", () => {
    const avant = racine.className;
    mesurerLaPlace();
    if (racine.className !== avant) document.dispatchEvent(new CustomEvent("reglages-affichage"));
  });

  // --- La bulle et son panneau ---

  function creer(balise, attributs = {}, texte) {
    const element = document.createElement(balise);
    for (const [nom, valeur] of Object.entries(attributs)) element.setAttribute(nom, valeur);
    if (texte !== undefined) element.textContent = texte;
    return element;
  }

  // Pictogramme de la bulle : trois curseurs de réglage.
  function pictogramme() {
    const SVG = "http://www.w3.org/2000/svg";
    const dessin = document.createElementNS(SVG, "svg");
    for (const [nom, valeur] of Object.entries({ "aria-hidden": "true", width: "24", height: "24", viewBox: "0 0 24 24",
      fill: "none", stroke: "currentColor", "stroke-width": "2", "stroke-linecap": "round" })) dessin.setAttribute(nom, valeur);
    const trait = document.createElementNS(SVG, "path");
    trait.setAttribute("d", "M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1M15 4v4M9 10v4M17 16v4");
    dessin.append(trait);
    return dessin;
  }

  function construire() {
    const NOM = "Réglages d'affichage";
    const boite = creer("div", { class: "reglages", id: "reglages" });
    const panneau = creer("section", { class: "reglages-panneau", id: "reglages-panneau", "aria-labelledby": "reglages-titre", hidden: "" });
    const bulle = creer("button", { type: "button", class: "reglages-bulle", id: "reglages-bulle", "aria-label": NOM, title: NOM,
      "aria-expanded": "false", "aria-controls": "reglages-panneau" });
    bulle.append(pictogramme());

    // Le titre reçoit le focus à l'ouverture : un lecteur d'écran annonce où l'on est.
    const titre = creer("h2", { id: "reglages-titre", tabindex: "-1" }, NOM);
    const intro = creer("p", { class: "meta" },
      "Ces réglages s'ajoutent à ceux de votre appareil. Ils sont gardés dans ce navigateur seulement.");

    // Taille du texte : quatre boutons radio.
    const tailles = creer("fieldset", { class: "reglages-groupe" });
    tailles.append(creer("legend", {}, "Taille du texte"));
    const rangee = creer("div", { class: "reglages-tailles" });
    for (const taille of TAILLES) {
      const ligne = creer("div", { class: "choix-ligne" });
      const bouton = creer("input", { type: "radio", name: "reglages-taille", id: `reglages-taille-${taille}`, value: String(taille) });
      bouton.addEventListener("change", () => {
        reglages.taille = taille;
        enregistrer(`Taille du texte : ${taille} %.`);
      });
      ligne.append(bouton, creer("label", { for: bouton.id }, `${taille} %`));
      rangee.append(ligne);
    }
    tailles.append(rangee);

    // Les quatre cases à cocher, chacune avec son étiquette et une phrase d'aide.
    const cases = creer("div", { class: "reglages-groupe" });
    for (const reglage of CASES) {
      const ligne = creer("div", { class: "choix-ligne" });
      const identifiant = `reglages-${reglage.nom}`;
      const coche = creer("input", { type: "checkbox", id: identifiant, "aria-describedby": `${identifiant}-aide` });
      coche.addEventListener("change", () => {
        reglages[reglage.nom] = coche.checked;
        enregistrer(`${reglage.libelle} : ${coche.checked ? "activé" : "désactivé"}.`);
      });
      ligne.append(coche, creer("label", { for: identifiant }, reglage.libelle));
      const dejaDemande = reglage.media && window.matchMedia(reglage.media).matches;
      cases.append(ligne, creer("p", { class: "aide-champ reglages-aide", id: `${identifiant}-aide` },
        dejaDemande ? `${reglage.aide} ${DEJA_DEMANDE}` : reglage.aide));
    }

    // Annonce d'un changement : lue par un lecteur d'écran, et écrite pour tout le monde.
    const etat = creer("p", { class: "reglages-etat", id: "reglages-etat", role: "status" });

    const actions = creer("div", { class: "reglages-actions" });
    const reinitialiser = creer("button", { type: "button", class: "bouton bouton-secondaire" }, "Réinitialiser");
    const masquer = creer("button", { type: "button", class: "bouton reglages-bouton" }, "Masquer la bulle");
    const fermer = creer("button", { type: "button", class: "bouton reglages-bouton" }, "Fermer");
    actions.append(reinitialiser, masquer, fermer);
    const aideMasquer = creer("p", { class: "aide-champ" },
      "Une fois masquée, la bulle se retrouve par le lien « Réglages d'affichage », en bas de chaque page.");

    panneau.append(titre, intro, tailles, cases, etat, actions, aideMasquer);
    boite.append(panneau, bulle);
    document.body.append(boite);

    // Met les contrôles dans l'état des réglages.
    function cocher() {
      for (const taille of TAILLES) document.getElementById(`reglages-taille-${taille}`).checked = taille === reglages.taille;
      for (const reglage of CASES) document.getElementById(`reglages-${reglage.nom}`).checked = reglages[reglage.nom];
    }

    function enregistrer(annonce) {
      garder();
      appliquer();
      etat.textContent = memoireDisponible ? annonce
        : `${annonce} Votre navigateur ne permet pas de garder ce réglage : il vaut pour cette page seulement.`;
    }

    function ouvrir() {
      panneau.hidden = false;
      bulle.setAttribute("aria-expanded", "true");
      titre.focus();
    }

    // « rendreLeFocus » : vrai quand le focus était dans le panneau (il revient sur la bulle).
    function refermer(rendreLeFocus) {
      panneau.hidden = true;
      bulle.setAttribute("aria-expanded", "false");
      etat.textContent = "";
      if (rendreLeFocus) bulle.focus();
    }

    // Montre ou masque la bulle. La place réservée en bas de page suit (classe « avec-bulle »).
    function montrer(visible) {
      boite.hidden = !visible;
      racine.classList.toggle("avec-bulle", visible);
    }

    bulle.addEventListener("click", () => (panneau.hidden ? ouvrir() : refermer(true)));
    fermer.addEventListener("click", () => refermer(true));
    document.addEventListener("keydown", (evenement) => {
      if (evenement.key !== "Escape" || panneau.hidden) return;
      refermer(boite.contains(document.activeElement));
    });
    reinitialiser.addEventListener("click", () => {
      reglages = { ...parDefaut(), masquee: reglages.masquee };
      cocher();
      enregistrer("Réglages réinitialisés : le site suit de nouveau les réglages de votre appareil.");
    });

    // Liens « Réglages d'affichage » des pieds de page : ils rouvrent la bulle. Sans ce script,
    // ils mènent à la page Accessibilité, qui explique la bulle.
    const liens = [...document.querySelectorAll("a[data-reglages]")];
    for (const lien of liens) {
      lien.addEventListener("click", (evenement) => {
        evenement.preventDefault();
        reglages.masquee = false;
        garder();
        montrer(true);
        ouvrir();
      });
    }
    masquer.addEventListener("click", () => {
      reglages.masquee = true;
      garder();
      refermer(false);
      montrer(false);
      // Le focus ne se perd pas : il va sur le lien qui fait revenir la bulle.
      if (liens.length) liens[0].focus();
    });

    cocher();
    montrer(!reglages.masquee);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", construire);
  else construire();
})();
