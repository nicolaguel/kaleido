/* progression.js — le pourcentage du texte déjà parcouru, sur les pages longues.
   Commun à Acta, Aiôn, Kaléido et Thauma : voir progression.css.
   Le texte commence en haut de [data-progression] et s'arrête à la première annexe
   (notes, sources, pages liées) : 100 % veut dire « texte fini », pas « bas de page ».
   Sans JavaScript, rien ne s'affiche. */
(function () {
  "use strict";
  var texte = document.querySelector("[data-progression]");
  if (!texte) return;
  var annexe = texte.querySelector(".annexe, .ensuite");

  function creer(nom) {
    var el = document.createElement("div");
    el.className = "progression progression-" + nom;
    el.setAttribute("aria-hidden", "true");
    document.body.appendChild(el);
    return el;
  }
  var filet = creer("filet"), chiffre = creer("chiffre");
  var attente = false;

  // Tout est remesuré à chaque fois : images tardives et blocs dépliés changent la hauteur.
  function actualiser() {
    attente = false;
    var cadre = texte.getBoundingClientRect();
    var fin = annexe ? annexe.getBoundingClientRect().top : cadre.bottom;
    var course = fin - cadre.top - innerHeight;
    var part = course > 0 ? Math.min(1, Math.max(0, -cadre.top / course)) : 0;
    // Visible du début du texte jusqu'à ce que sa fin remonte à mi-écran
    var visible = course > 0 && cadre.top < 0 && fin > innerHeight / 2;
    filet.style.transform = "scaleX(" + part + ")";
    chiffre.textContent = Math.floor(part * 100) + "\u00a0%";
    filet.classList.toggle("visible", visible);
    chiffre.classList.toggle("visible", visible);
  }
  function demander() {
    if (!attente) { attente = true; requestAnimationFrame(actualiser); }
  }
  addEventListener("scroll", demander, { passive: true });
  addEventListener("resize", demander);
  actualiser();
})();
