/* Mise en page de la page de Jarvis : le tiroir du journal et le clavier du téléphone.
   Rien ici ne touche à l'orbe ni à la connexion. */

const CLE = "jarvis.journal";

export function installerPage() {
  const $ = (id) => document.getElementById(id);
  const bouton = $("journalBtn");

  function journal(ouvert, memoriser = true) {
    document.body.classList.toggle("journal-ouvert", ouvert);
    bouton.setAttribute("aria-expanded", String(ouvert));
    $("side").setAttribute("aria-hidden", String(!ouvert));
    if (memoriser) try { localStorage.setItem(CLE, ouvert ? "1" : "0"); } catch { /* navigation privée */ }
    if (ouvert) $("journalFermer").focus(); else if (memoriser) bouton.focus();
  }
  let garde = false;
  try { garde = localStorage.getItem(CLE) === "1"; } catch { /* navigation privée : fermé */ }
  journal(garde, false);
  bouton.onclick = () => journal(!document.body.classList.contains("journal-ouvert"));
  $("journalFermer").onclick = () => journal(false);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("journal-ouvert")) journal(false);
  });

  // Clavier du téléphone : la hauteur qu'il cache remonte le champ de saisie.
  const vv = window.visualViewport;
  if (vv) {
    const ajuster = () => {
      const cache = Math.max(0, window.innerHeight - vv.height - vv.offsetTop);
      document.documentElement.style.setProperty("--clavier", `${Math.round(cache)}px`);
    };
    vv.addEventListener("resize", ajuster);
    vv.addEventListener("scroll", ajuster);
    ajuster();
  }
}
