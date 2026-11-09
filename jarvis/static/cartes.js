/* Cartes des features et pont de leurs boutons. Séparé de l'orbe (index.html et
   vendor/ai-orb) : ce module ne touche qu'à #stage (classe avec-carte) et #carteWrap.

   Le pont : la carte (sandbox, origine opaque) ne peut que poster un message. On
   n'accepte que la carte affichée, et deux formes fixes :
   {jarvis: 1, type: "action", action} avec une action connue, renvoyée au serveur
   qui la contrôle à nouveau, et {jarvis: 1, type: "document", chemin} pour ouvrir
   un PDF servi par /documents/. Tout le reste est ignoré. */

const CARTE_TITRES = { acquereurs: "Acquéreur", estimations: "Estimation", mandats: "Mandat",
                       lecture_mandats: "Mandat" };
const ACTIONS_CARTE = new Set(["envoyer", "modifier", "preparer_mandat"]);
const BUREAU = window.matchMedia("(min-width: 861px)");
const DOCUMENT_CHEMIN = /^[a-z_]+\/(?:documents\/)?[A-Za-z0-9_.-]+\.pdf$/;

/* send(objet) envoie au serveur et rend false si la connexion n'est pas ouverte.
   apresAction() est appelée après l'envoi d'un clic (la page remet sa ligne de transcription à zéro). */
export function installerCartes({ send, apresAction = () => {} }) {
  const $ = (id) => document.getElementById(id);
  let carteCourante = null;
  let carteAvantPdf = null;
  let generationPdf = 0;

  function showCarte(carte) {
    if (!carte) return;
    carteAvantPdf = null;
    generationPdf++;
    $("carte").setAttribute("sandbox", "allow-scripts");
    $("carte").style.display = "block";
    $("pdfPreview").hidden = true;
    $("pdfPreview").replaceChildren();
    carteCourante = carte;
    const feature = carte.chemin.split("/")[0];
    $("carteTitre").textContent = CARTE_TITRES[feature] || feature;
    $("carte").src = carte.url;
    $("stage").classList.add("avec-carte");
  }

  function hideCarte() {
    carteCourante = null;
    carteAvantPdf = null;
    generationPdf++;
    $("stage").classList.remove("avec-carte");
    $("carte").removeAttribute("src");
    $("carte").style.height = "";
    $("pdfPreview").hidden = true;
    $("pdfPreview").replaceChildren();
  }

  window.addEventListener("message", (e) => {
    if (e.source !== $("carte").contentWindow || e.origin !== "null" || !carteCourante) return;
    const d = e.data;
    if (!d || typeof d !== "object" || d.jarvis !== 1) return;
    if (d.type === "action" && typeof d.action === "string" && ACTIONS_CARTE.has(d.action)) {
      send({ type: "carte_action", action: d.action, chemin: carteCourante.chemin });
      apresAction();
    } else if (d.type === "document" && typeof d.chemin === "string" && DOCUMENT_CHEMIN.test(d.chemin)) {
      onMessage({type: "document_afficher", chemin: d.chemin});
    } else if (d.type === "hauteur" && Number.isFinite(d.hauteur)) {
      // Sur ordinateur, le cadre prend la hauteur de la carte : la page défile, pas la carte.
      // Au téléphone, la carte reste en plein écran et défile d'elle-même.
      $("carte").style.height = BUREAU.matches ? `${Math.min(20000, Math.max(120, Math.round(d.hauteur)))}px` : "";
    }
  });
  $("carteClose").onclick = () => {
    if (!$("pdfPreview").hidden && carteAvantPdf) {
      generationPdf++;
      carteCourante = carteAvantPdf;
      carteAvantPdf = null;
      $("pdfPreview").hidden = true;
      $("pdfPreview").replaceChildren();
      $("carte").style.display = "block";
      const feature = carteCourante.chemin.split("/")[0];
      $("carteTitre").textContent = CARTE_TITRES[feature] || feature;
    } else {
      hideCarte();
    }
  };

  /* À appeler pour chaque message du serveur. Seul « carte » affiche une carte : à
     l'ouverture et à la reconnexion, rien n'est rejoué : la page reste sur l'accueil. Une
     nouvelle carte remplace l'ancienne, « Nouvelle conversation » la retire. */
  function onMessage(msg) {
    if (msg.type === "carte") showCarte(msg);
    else if (msg.type === "document_afficher" && typeof msg.chemin === "string" && DOCUMENT_CHEMIN.test(msg.chemin)) {
      if (carteCourante) carteAvantPdf = carteCourante;
      carteCourante = null;
      const generation = ++generationPdf;
      $("carteTitre").textContent = msg.chemin.startsWith("mandats/")
        ? (msg.chemin.endsWith("-brouillon.pdf") ? "Brouillon du mandat · PDF" : "Mandat · PDF")
        : msg.chemin.startsWith("acquereurs/")
          ? (msg.chemin.endsWith("-selection.pdf") ? "Sélection de biens · PDF" : "Fiche acquéreur · PDF")
          : "Avis de valeur · PDF";
      $("carte").style.display = "none";
      const apercu = $("pdfPreview");
      apercu.hidden = false;
      apercu.textContent = "Chargement du document…";
      $("stage").classList.add("avec-carte");
      fetch(`apercu-pdf/${msg.chemin}`).then(r => {
        if (!r.ok) throw new Error("Aperçu indisponible");
        return r.json();
      }).then(({pages}) => {
        if (generation !== generationPdf) return;
        apercu.replaceChildren();
        for (let n = 1; n <= Math.min(pages, 100); n++) {
          const image = document.createElement("img");
          image.src = `apercu-pdf/${msg.chemin}?page=${n}`;
          image.alt = `Page ${n} du PDF`;
          image.loading = "lazy";
          apercu.append(image);
        }
      }).catch(() => { if (generation === generationPdf) apercu.textContent = "Impossible d’afficher l’aperçu du PDF."; });
    }
    else if (msg.type === "reset" || msg.type === "carte_masquer") hideCarte();
  }
  /* La carte affichée, envoyée au serveur quand la page remplace sa propre connexion. */
  const courante = () => carteCourante?.chemin ?? null;
  return { showCarte, hideCarte, onMessage, courante };
}
