/* Encabezado rotativo: citas de investigaciones publicadas por el CPE.
   Las citas se editan en data/citas.txt. Una línea cruza de derecha a izquierda y da paso a la siguiente. */
(function () {
  "use strict";
  var caja = document.getElementById("cintillo");
  if (!caja || !window.fetch) return;
  var ventana = caja.querySelector(".cintillo-ventana");
  var pausaBoton = caja.querySelector("[data-pausa]");
  var reducido = window.matchMedia("(prefers-reduced-motion: reduce)").matches || !Element.prototype.animate;
  var citas = [], i = 0, anim = null, pausado = false, encima = false;

  function el(tag, clase, texto) {
    var n = document.createElement(tag);
    if (clase) n.className = clase;
    if (texto) n.textContent = texto;
    return n;
  }

  function leer(txt) {
    return txt.split("\n").map(function (l) { return l.trim(); })
      .filter(function (l) { return l && l.charAt(0) !== "#"; })
      .map(function (l) {
        var p = l.split("|").map(function (s) { return s.trim(); });
        return { texto: p[0], fuente: p[1], url: p[2], original: p[3] || "" };
      })
      .filter(function (c) { return c.texto && c.fuente && /^(https:\/\/|\.\.?\/)/.test(c.url || ""); });
  }

  function frenar() {
    if (anim) (pausado || encima) ? anim.pause() : anim.play();
  }

  function mostrar(primera) {
    var c = citas[i];
    var linea = el("p", "cintillo-linea");
    if (c.original) linea.title = "Original en inglés: " + c.original;
    linea.appendChild(el("span", "cintillo-cita", "«" + c.texto + "»"));
    var a = el("a", "cintillo-fuente", "— " + c.fuente + (c.original ? " · traducido del inglés" : ""));
    a.href = c.url;
    linea.appendChild(a);
    if (anim) anim.cancel();
    anim = null;
    ventana.textContent = "";
    ventana.appendChild(linea);
    if (reducido) return;
    var ancho = ventana.clientWidth, largo = linea.scrollWidth;
    var desde = primera ? Math.min(40, ancho * 0.05) : ancho;
    var velocidad = ancho < 600 ? 80 : 110; // píxeles por segundo
    anim = linea.animate(
      [{ transform: "translateX(" + desde + "px)" }, { transform: "translateX(" + -largo + "px)" }],
      { duration: (desde + largo) / velocidad * 1000, easing: "linear", fill: "forwards" }
    );
    anim.onfinish = function () { avanzar(); };
    frenar();
  }

  function avanzar() {
    i = (i + 1) % citas.length;
    mostrar(false);
  }

  fetch("data/citas.txt", { cache: "no-cache" })
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
    .then(function (txt) {
      citas = leer(txt);
      if (!citas.length) return;
      caja.hidden = false;
      if (reducido) { caja.classList.add("quieto"); pausaBoton.hidden = true; }
      pausaBoton.addEventListener("click", function () {
        pausado = !pausado;
        pausaBoton.textContent = pausado ? "Seguir" : "Pausar";
        pausaBoton.setAttribute("aria-pressed", String(pausado));
        frenar();
      });
      caja.querySelector("[data-siguiente]").addEventListener("click", avanzar);
      ventana.addEventListener("pointerenter", function (e) { if (e.pointerType === "mouse") { encima = true; frenar(); } });
      ventana.addEventListener("pointerleave", function () { encima = false; frenar(); });
      ventana.addEventListener("focusin", function () { encima = true; frenar(); });
      ventana.addEventListener("focusout", function () { encima = false; frenar(); });
      /* Espera la fuente monoespaciada para medir bien el ancho de la línea. */
      var lista = document.fonts && document.fonts.load ? document.fonts.load('500 24px "IBM Plex Mono"') : Promise.resolve();
      lista.then(function () { mostrar(true); }, function () { mostrar(true); });
    })
    .catch(function () { caja.hidden = true; });
})();
