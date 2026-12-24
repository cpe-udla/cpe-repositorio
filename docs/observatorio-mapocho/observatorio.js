/* Observatorio del río Mapocho — lectura de datos (CPE-UDLA) */
(function () {
  'use strict';
  var O = window.OBS, _ = O.t;
  var D = O.base + 'data/';
  var MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  var TIPOS = ['Todos', 'Comunicado oficial', 'Comunicado de empresa', 'Universidad', 'Noticia'];
  // Antes de esta hora los contadores y boletines incluían titulares repetidos (ver Correcciones).
  var CORRECCION = Date.parse('2026-12-24T21:00:42Z');
  var EJES = {};
  var feed = [], filtro = 'Todos', visibles = 40, versiones = {};

  function $(id) { return document.getElementById(id); }
  function el(tag, attrs, txt) {
    var e = document.createElement(tag);
    for (var k in attrs || {}) e.setAttribute(k, attrs[k]);
    if (txt != null) e.textContent = txt;
    return e;
  }
  function fecha(iso) {
    var d = new Date(iso);
    if (O.lang !== 'es') return new Intl.DateTimeFormat(O.locale, { timeZone: 'America/Santiago', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false }).format(d);
    var p = new Intl.DateTimeFormat('es-CL', { timeZone: 'America/Santiago', day: 'numeric', month: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(d);
    var o = {}; p.forEach(function (x) { o[x.type] = x.value; });
    return o.day + ' ' + MESES[+o.month - 1] + ' ' + o.hour + ':' + o.minute;
  }
  function json(ruta) {
    return fetch(ruta + '?t=' + Date.now(), { cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error(ruta);
      return r.json();
    });
  }
  function seguro(url) { return /^https?:\/\//.test(url) ? url : '#'; }

  function itemNodo(it) {
    var li = el('li', { 'class': 'obs-item' });
    var meta = el('p', { 'class': 'obs-meta' });
    meta.appendChild(el('span', { 'class': 'tipo' }, _(it.tipo)));
    meta.appendChild(document.createTextNode(' · ' + (it.medio || it.dominio) + ' · ' + fecha(it.fecha)));
    li.appendChild(meta);
    li.appendChild(el('a', { 'class': 'tit', href: seguro(it.url), target: '_blank', rel: 'noopener', lang: 'es', dir: 'auto' }, it.titulo + ' ↗'));
    (it.versiones || []).forEach(function (v) {
      li.appendChild(el('p', { 'class': 'obs-version', dir: 'auto' }, _('Otro titular registrado el {f}: {t}', { f: fecha(v.visto), t: v.titulo })));
    });
    var cambios = (versiones[it.id] || {}).cambios || [];
    if (cambios.length) li.appendChild(el('p', { 'class': 'obs-version' }, _('La fuente modificó su texto: {f}', { f: cambios.map(fecha).join(' · ') })));
    if (it.ejes && it.ejes.length) {
      var e = el('div', { 'class': 'obs-ejes' });
      it.ejes.forEach(function (k) { e.appendChild(el('span', null, _(EJES[k] ? EJES[k].nombre : k))); });
      li.appendChild(e);
    }
    return li;
  }

  function pintarFeed() {
    var ul = $('obsFeed'); ul.textContent = '';
    var lista = feed.filter(function (i) { return filtro === 'Todos' || i.tipo === filtro; });
    lista.slice(0, visibles).forEach(function (i) { ul.appendChild(itemNodo(i)); });
    if (!lista.length) ul.appendChild(el('li', { 'class': 'obs-vacio' }, _('Sin entradas de este tipo por ahora.')));
    $('obsMas').hidden = lista.length <= visibles;
  }

  function filtros() {
    var c = $('obsFiltros'); c.textContent = '';
    TIPOS.forEach(function (t) {
      var n = t === 'Todos' ? feed.length : feed.filter(function (i) { return i.tipo === t; }).length;
      var b = el('button', { type: 'button', 'aria-pressed': t === filtro ? 'true' : 'false' }, _(t) + ' (' + n + ')');
      b.addEventListener('click', function () {
        filtro = t; visibles = 40;
        Array.prototype.forEach.call(c.children, function (x) { x.setAttribute('aria-pressed', 'false'); });
        b.setAttribute('aria-pressed', 'true');
        pintarFeed();
      });
      c.appendChild(b);
    });
  }

  function pintarDatos() {
    var c = $('obsDatos'); c.textContent = '';
    var sel = feed.filter(function (i) { return i.tipo === 'Comunicado oficial' || i.tipo === 'Comunicado de empresa'; }).slice(0, 12);
    if (!sel.length) { c.appendChild(el('li', { 'class': 'obs-vacio' }, _('Aún no hay comunicados ni datos registrados.'))); return; }
    sel.forEach(function (i) { c.appendChild(itemNodo(i)); });
  }

  function pintarPapers(p) {
    var g = $('obsPapers'); g.textContent = '';
    var cnt = {};
    feed.forEach(function (i) { (i.ejes || []).forEach(function (e) { cnt[e] = (cnt[e] || 0) + 1; }); });
    Object.keys(p.ejes).forEach(function (k) {
      var card = el('article', { 'class': 'obs-card' });
      card.appendChild(el('h3', null, _(p.ejes[k].nombre)));
      card.appendChild(el('p', { 'class': 'meta' }, _('{n} entradas del observatorio vinculadas a este eje', { n: cnt[k] || 0 })));
      var ul = el('ul');
      p.papers.filter(function (x) { return x.eje === k; }).forEach(function (x) {
        var li = el('li');
        li.appendChild(el('a', { href: O.url(x.url) }, x.titulo));
        li.appendChild(el('span', { 'class': 'meta' }, ' — ' + x.revista));
        ul.appendChild(li);
      });
      card.appendChild(ul);
      g.appendChild(card);
    });
  }

  function pintarContexto(c) {
    var ul = $('obsContexto'); ul.textContent = '';
    c.hechos.forEach(function (h) {
      var li = el('li');
      li.appendChild(el('p', null, _(h.texto)));
      var s = el('p', { 'class': 'src' }, _('Fuente: '));
      h.fuentes.forEach(function (f, k) {
        if (k) s.appendChild(document.createTextNode(' · '));
        s.appendChild(el('a', { href: seguro(f.url), target: '_blank', rel: 'noopener' }, _(f.fuente) + ' ↗'));
      });
      li.appendChild(s);
      ul.appendChild(li);
    });
    var docs = $('obsDocumentos'); docs.textContent = '';
    c.documentos.forEach(function (d) {
      var li = el('li', { 'class': 'obs-item' });
      li.appendChild(el('p', { 'class': 'obs-meta' }, _(d.emisor) + ' · ' + _(d.fecha)));
      li.appendChild(el('a', { 'class': 'tit', href: seguro(d.url), target: '_blank', rel: 'noopener' }, _(d.titulo) + ' ↗'));
      docs.appendChild(li);
    });
  }

  function pintarReportes(idx) {
    var c = $('obsReportes'), previos = c.querySelectorAll('details').length > 0;
    var abiertos = Array.prototype.map.call(c.querySelectorAll('details[open]'), function (x) { return x.getAttribute('data-id'); });
    c.textContent = '';
    var lista = idx.reportes.slice(0, 24);
    if (!lista.length) { c.appendChild(el('p', { 'class': 'obs-vacio' }, _('El primer reporte se publicará en la próxima actualización horaria.'))); return; }
    lista.forEach(function (r, n) {
      var d = el('details', { 'class': 'obs-reporte', 'data-id': r.id });
      // Al refrescar se respeta lo que el lector tenía abierto.
      if (previos ? abiertos.indexOf(r.id) >= 0 : n === 0) d.open = true;
      var tipos = Object.keys(r.por_tipo).map(function (k) { return r.por_tipo[k] + ' ' + _(k).toLowerCase(); }).join(' · ');
      if (r.total_anunciado != null) {
        d.appendChild(el('summary', null, _('Reporte {f}', { f: _('{f} h', { f: fecha(r.generado) }) }) + ' — ' + _('anunció {a} novedades; {n} eran realmente nuevas', { a: r.total_anunciado, n: r.total })));
      } else d.appendChild(el('summary', null, _(r.inicial ? 'Reporte inicial (últimos 7 días) · {f}' : 'Reporte {f}', { f: _('{f} h', { f: fecha(r.generado) }) }) + ' — ' + _('{n} novedades', { n: r.total }) + ' (' + tipos + ')'));
      var cuerpo = el('div'); d.appendChild(cuerpo);
      var cargado = false;
      function cargar() {
        if (cargado) return; cargado = true;
        json(D + 'reportes/' + r.id + '.json').then(function (rep) {
          var ul = el('ul', { 'class': 'obs-lista' });
          rep.items.slice(0, 30).forEach(function (i) { ul.appendChild(itemNodo(i)); });
          cuerpo.appendChild(ul);
          if (rep.items.length > 30) cuerpo.appendChild(el('p', { 'class': 'obs-vacio' }, _('+ {n} entradas más en el registro completo.', { n: rep.items.length - 30 })));
          if (rep.lecturas_cpe && rep.lecturas_cpe.length) {
            var p = el('p', { 'class': 'obs-meta' }, _('Lecturas CPE relacionadas: '));
            rep.lecturas_cpe.forEach(function (x, k) {
              if (k) p.appendChild(document.createTextNode(' · '));
              p.appendChild(el('a', { href: O.url(x.url) }, x.titulo));
            });
            cuerpo.appendChild(p);
          }
          cuerpo.appendChild(el('p', { 'class': 'pie' }, _(rep.aviso)));
        }).catch(function () { cuerpo.appendChild(el('p', { 'class': 'obs-vacio' }, _('No se pudo cargar este reporte.'))); });
      }
      d.addEventListener('toggle', function () { if (d.open) cargar(); });
      if (d.open) cargar();
      c.appendChild(d);
    });
  }

  function pintarHistorias(idx) {
    var c = $('obsHistorias'); c.textContent = '';
    var lista = idx.historias.slice(0, 8);
    if (!lista.length) { c.appendChild(el('p', { 'class': 'obs-vacio' }, _('Las historias se generan cada 3 horas.'))); return; }
    lista.forEach(function (h) {
      var b = el('div', { 'class': 'obs-hist-bloque' });
      if (Date.parse(h.generado) < CORRECCION) b.appendChild(el('p', { 'class': 'obs-aviso' }, _('Boletín anterior a la corrección: su conteo incluye titulares repetidos o antiguos. No difundir.')));
      var ig = h.instagram && h.instagram.estado === 'publicado' ? ' · ' + _('publicado en Instagram') : '';
      var ia = h.ilustracion_ia ? ' · ' + _('ilustración de fondo generada con IA') : '';
      b.appendChild(el('p', null, _('Boletín {f} · {n} titulares nuevos en 3 horas', { f: _('{f} h', { f: fecha(h.generado) }), n: h.novedades }) + ia + ig + ' · ' + _('toca una imagen para descargarla')));
      var g = el('div', { 'class': 'obs-historia' });
      h.slides.forEach(function (s, n) {
        var a = el('a', { href: O.url(s), download: 'mapocho-' + h.id + '-' + (n + 1) + '.jpg' });
        a.appendChild(el('img', { src: O.url(s), alt: _('Slide {n} de 4, boletín {f}', { n: n + 1, f: fecha(h.generado) }), loading: 'lazy' }));
        g.appendChild(a);
      });
      b.appendChild(g);
      c.appendChild(b);
    });
  }

  var ultima = null, cargando = false;
  function cargar(refresco) {
    cargando = true;
    Promise.all([json(D + 'papers.json'), json(D + 'feed.json'), json(D + 'estado.json').catch(function () { return {}; }),
      json(D + 'versiones.json').catch(function () { return {}; })])
      .then(function (r) {
        EJES = r[0].ejes; feed = r[1].items || []; versiones = r[3].items || {};
        var e = r[2];
        ultima = e.ultima_verificacion || ultima;
        $('obsUltima').textContent = e.ultima_verificacion ? _('{f} h', { f: fecha(e.ultima_verificacion) }) : '—';
        $('obsTotal').textContent = feed.length;
        function num(v) { return v != null ? v : '—'; }
        $('obsTotal').textContent = num(e.total_items);
        $('obsNuevos').textContent = num(e.nuevos_en_esta_verificacion);
        $('obsPublicados').textContent = num(e.publicados_ultima_hora);
        var fallidas = e.consultas_con_error || [];
        $('obsConsultas').textContent = e.consultas ? _('{a} de {b}', { a: e.consultas - fallidas.length, b: e.consultas }) + (fallidas.length ? ' · ' + _('cobertura parcial') : '') : '—';
        filtros(); pintarFeed(); pintarDatos(); pintarPapers(r[0]);
      })
      .catch(function () { if (!refresco) $('obsFeed').appendChild(el('li', { 'class': 'obs-vacio' }, _('No se pudieron cargar los datos. Intenta recargar la página.'))); })
      .then(function () { cargando = false; });
    if (!refresco) json(D + 'contexto.json').then(pintarContexto).catch(function () {});
    json(D + 'reportes.json').then(pintarReportes).catch(function () { if (!refresco) pintarReportes({ reportes: [] }); });
    json(D + 'historias.json').then(pintarHistorias).catch(function () { if (!refresco) pintarHistorias({ historias: [] }); });
  }

  // Con la página abierta, mira cada 5 minutos si hubo otra consulta y solo entonces
  // vuelve a leer los datos. No recarga la página: conserva filtro, mapa, videos y terminal.
  function revisar() {
    if (document.hidden || cargando || !$('obsFeed')) return;
    json(D + 'estado.json').then(function (e) {
      if (!cargando && $('obsFeed') && e.ultima_verificacion && e.ultima_verificacion !== ultima) cargar(true);
    }).catch(function () {});
  }

  function iniciar() {
    $('obsMas').addEventListener('click', function () { visibles += 40; pintarFeed(); });
    cargar(false);
    setInterval(revisar, 5 * 60 * 1000);
    document.addEventListener('visibilitychange', revisar);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar); else iniciar();
})();
