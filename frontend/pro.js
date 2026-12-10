// Page « Pour les professionnels » : la liste des modes et le nombre maximal de voyageurs
// sont lus dans /reference (modes.json et bareme.json), comme sur la page Méthode.
// Cette page n'a donc pas de liste de modes à elle.

function creer(balise, texte) {
  const element = document.createElement(balise);
  if (texte !== undefined) element.textContent = texte;
  return element;
}

function afficher(reference) {
  const modes = [...reference.modes].sort((a, b) => a.ordre - b.ordre);

  // « les six modes proposés (train, car, voiture, avion, vélo et marche) »
  const noms = modes.map((mode) => mode.nom.toLowerCase());
  const liste = noms.length > 1 ? `${noms.slice(0, -1).join(", ")} et ${noms[noms.length - 1]}` : noms[0];
  document.getElementById("liste-modes").textContent = `les ${noms.length} modes proposés (${liste})`;

  // Tableau des identifiants : ce qu'il faut écrire dans mode1 à mode6.
  document.getElementById("tableau-modes").replaceChildren(...modes.map((mode) => {
    const ligne = creer("tr");
    const identifiant = creer("th");
    identifiant.scope = "row";
    identifiant.append(creer("code", mode.id));
    ligne.append(identifiant, creer("td", mode.nom));
    return ligne;
  }));

  const maximum = String(reference.bareme.groupe.voyageurs_max);
  document.getElementById("voyageurs-max").textContent = maximum;
  document.getElementById("voyageurs-max-parametre").textContent = maximum;
}

async function charger() {
  try {
    const reponse = await fetch("/reference");
    if (!reponse.ok) throw new Error(`HTTP ${reponse.status}`);
    afficher(await reponse.json());
  } catch (erreur) {
    // Le texte de la page reste lisible ; seul le tableau des modes manque, et on le dit.
    console.error("Page « Pour les professionnels » : liste des modes non chargée :", erreur);
    document.querySelectorAll("tbody td[colspan]").forEach((cellule) => {
      cellule.textContent = "Valeurs indisponibles pour le moment. Rechargez la page dans une minute.";
    });
  }
}

charger();
