/* Encabezado rotativo: citas de investigaciones publicadas por el CPE.
   Las citas se editan en data/citas.txt. Una línea cruza de derecha a izquierda y da paso a la siguiente. */
(function () {
  "use strict";
  var O = window.OBS, _ = O.t;
  var rtl = document.documentElement.dir === "rtl";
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
        return enIdioma({ texto: p[0], fuente: p[1], url: p[2], original: p[3] || "" });
      })
      .filter(function (c) { return c.texto && c.fuente && /^(https:\/\/|\.\.?\/)/.test(c.url || ""); });
  }

  /* Cita en el idioma de la página. En inglés se usa el original del artículo cuando existe.
     Una cita nueva sin traducción se muestra en español. */
  function enIdioma(c) {
    var q = { texto: c.texto, fuente: c.fuente, url: c.url, nota: "", titulo: "" };
    var origen = c.original ? "traducido del inglés" : "traducido del español";
    if (O.lang === "es") {
      if (c.original) { q.nota = origen; q.titulo = _("Original en inglés: {x}", { x: c.original }); }
      return q;
    }
    q.fuente = (c.fuente || "").replace(/ y (?=[^·]*·)/, window.OBS_Y || " y ");
    if (O.lang === "en" && c.original) { q.texto = c.original; return q; }
    var dic = window.OBS_CITAS || {};
    for (var k in dic) {
      if (c.texto.indexOf(k) === 0) {
        q.texto = dic[k]; q.nota = _(origen);
        if (c.original) q.titulo = _("Original en inglés: {x}", { x: c.original });
        break;
      }
    }
    return q;
  }

  function frenar() {
    if (anim) (pausado || encima) ? anim.pause() : anim.play();
  }

  function mostrar(primera) {
    var c = citas[i];
    var linea = el("p", "cintillo-linea");
    if (c.titulo) linea.title = c.titulo;
    linea.appendChild(el("span", "cintillo-cita", /^(en|pt|zh)$/.test(O.lang) ? "“" + c.texto + "”" : "«" + c.texto + "»"));
    var a = el("a", "cintillo-fuente", "— " + c.fuente + (c.nota ? " · " + c.nota : ""));
    a.href = O.url(c.url);
    linea.appendChild(a);
    if (anim) anim.cancel();
    anim = null;
    ventana.textContent = "";
    ventana.appendChild(linea);
    if (reducido) return;
    var ancho = ventana.clientWidth, largo = linea.scrollWidth;
    var desde = primera ? Math.min(40, ancho * 0.05) : ancho;
    var velocidad = ancho < 600 ? 80 : 110; // píxeles por segundo
    var s = rtl ? -1 : 1; // en árabe la línea se lee de derecha a izquierda y avanza hacia la derecha
    anim = linea.animate(
      [{ transform: "translateX(" + s * desde + "px)" }, { transform: "translateX(" + -s * largo + "px)" }],
      { duration: (desde + largo) / velocidad * 1000, easing: "linear", fill: "forwards" }
    );
    anim.onfinish = function () { avanzar(); };
    frenar();
  }

  function avanzar() {
    i = (i + 1) % citas.length;
    mostrar(false);
  }

  fetch(O.base + "data/citas.txt", { cache: "no-cache" })
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
    .then(function (txt) {
      citas = leer(txt);
      if (!citas.length) return;
      caja.hidden = false;
      if (reducido) { caja.classList.add("quieto"); pausaBoton.hidden = true; }
      pausaBoton.addEventListener("click", function () {
        pausado = !pausado;
        pausaBoton.textContent = _(pausado ? "Seguir" : "Pausar");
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
