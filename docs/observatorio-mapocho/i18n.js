/* Idioma del observatorio. En español no hay diccionario: se muestran los textos originales. */
window.OBS = (function () {
  "use strict";
  var lang = (document.documentElement.lang || "es").slice(0, 2);
  var src = document.currentScript.getAttribute("src");
  var base = src.replace(/i18n\.js.*$/, "");
  var txt = window.OBS_TXT || {};
  var locales = { es: "es-CL", en: "en-GB", fr: "fr-FR", pt: "pt-BR", zh: "zh-CN", ru: "ru-RU", ar: "ar-u-nu-latn" };
  return {
    lang: lang,
    base: base,
    locale: locales[lang] || "es-CL",
    t: function (s, v) {
      var r = Object.prototype.hasOwnProperty.call(txt, s) ? txt[s] : s;
      for (var k in v || {}) r = r.split("{" + k + "}").join(v[k]);
      return r;
    },
    /* Rutas escritas respecto de la carpeta del observatorio. "../x.html" apunta a la página x del mismo idioma. */
    url: function (u) {
      if (!base || /^https?:\/\//.test(u)) return u;
      return u.indexOf("../") === 0 ? u.slice(3) : base + u;
    }
  };
})();
