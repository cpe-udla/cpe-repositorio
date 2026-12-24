/* Cartografía analítica del Observatorio del río Mapocho (CPE-UDLA). SVG propio, sin librerías. */
(function () {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  var O = window.OBS, _ = O.t;
  var K = Math.cos(33.45 * Math.PI / 180) * 111.32, KY = 110.95;
  function P(c) { return [(c[0] + 71.1) * K, (-33.05 - c[1]) * KY]; }
  function $(id) { return document.getElementById(id); }
  function s(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function el(tag, txt, cls) {
    var e = document.createElement(tag);
    if (txt != null) e.textContent = txt;
    if (cls) e.className = cls;
    return e;
  }
  function d(linea, cerrar) {
    return 'M' + linea.map(function (c) { var p = P(c); return p[0].toFixed(2) + ' ' + p[1].toFixed(2); }).join('L') + (cerrar ? 'Z' : '');
  }
  function num(v) { return v.toLocaleString(O.locale); }
  function norm(t) { return t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }
  function colorMn(v) { return v > 100 ? '#7a2c0c' : v > 30 ? '#b8461a' : v > 10 ? '#eb6834' : '#f6b79a'; }
  function radioMn(v) { return 5 + Math.sqrt(v) * 0.75; }

  var mapa, svg, vista, comunas = [], marcas = [], rotulos = [], cursor, modo = 'ninguno';
  var VISTAS = {
    cuenca: [[-71.06, -33.77], [-70.24, -33.12]],
    cordillera: [[-70.48, -33.40], [-70.24, -33.13]],
    ciudad: [[-70.76, -33.47], [-70.44, -33.33]],
    abajo: [[-71.06, -33.75], [-70.70, -33.39]]
  };

  function ficha(titulo, lineas, extra) {
    var f = $('cartoFicha'); f.textContent = '';
    f.appendChild(el('h3', titulo));
    lineas.forEach(function (l) { f.appendChild(el('p', l)); });
    if (extra) f.appendChild(extra);
  }
  function activable(nodo, nombre, fn) {
    nodo.setAttribute('tabindex', '0');
    nodo.setAttribute('role', 'button');
    nodo.setAttribute('aria-label', nombre);
    s('title', {}, nodo).textContent = nombre;
    nodo.addEventListener('click', fn);
    nodo.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fn(); } });
  }
  function fichaEstacion(e) {
    var a = el('a', _('Fuente: reporte del titular a la SMA (3 dic 2026) ↗')); a.href = mapa.fuente_muestras; a.target = '_blank'; a.rel = 'noopener';
    ficha(e.codigo + ' · ' + _(e.nombre), [
      _('Manganeso total: {a} mg/L · disuelto: {b} mg/L', { a: num(e.mn), b: num(e.mn_dis) }),
      'pH: ' + num(e.ph),
      e.rama === 'afluente' ? _('Muestra del afluente Yerba Loca, antes de unirse al estero.') : _('A {n} km río abajo del Túnel Ortiga.', { n: num(e.km) }),
      _('Muestra de un solo día. No describe el estado actual del río.')
    ], a);
  }
  function fichaComuna(c) {
    ficha(c.nombre, [
      c.titulares == null ? _('Titulares: sin dato.') : _('{n} titulares del registro nombran a la comuna.', { n: c.titulares }),
      c.agro_ha ? _('Unas {n} ha agrícolas a menos de 2 km del Mapocho (según OpenStreetMap).', { n: num(c.agro_ha) }) : _('Sin superficie agrícola registrada cerca del río en OpenStreetMap.')
    ]);
  }

  function escala() { var r = svg.getBoundingClientRect(); return Math.max(vista[2] / r.width, vista[3] / r.height); }
  function aplicar() {
    svg.setAttribute('viewBox', vista.join(' '));
    var u = escala();
    marcas.forEach(function (m) { m.nodo.setAttribute('transform', 'translate(' + m.p[0] + ' ' + m.p[1] + ') scale(' + u + ')'); });
    var puestos = [];
    rotulos.forEach(function (r) {
      r.nodo.setAttribute('transform', 'translate(' + r.p[0] + ' ' + r.p[1] + ') scale(' + u + ')');
      // Oculta rótulos que chocan entre sí en la escala actual.
      var x = r.p[0] / u, y = r.p[1] / u, w = r.texto.length * 6.2;
      var choca = puestos.some(function (q) { return Math.abs(q[0] - x) < (q[2] + w) / 2 && Math.abs(q[1] - y) < 13; });
      r.nodo.style.display = choca ? 'none' : '';
      if (!choca) puestos.push([x, y, w]);
    });
  }
  function ver(nombre) {
    var a = P(VISTAS[nombre][0]), b = P(VISTAS[nombre][1]);
    vista = [a[0], b[1], b[0] - a[0], a[1] - b[1]];
    aplicar();
  }
  function zoom(f, cx, cy) {
    var w = Math.min(130, Math.max(4, vista[2] * f)); f = w / vista[2];
    if (cx == null) { cx = vista[0] + vista[2] / 2; cy = vista[1] + vista[3] / 2; }
    vista = [cx - (cx - vista[0]) * f, cy - (cy - vista[1]) * f, w, vista[3] * f];
    aplicar();
  }
  function punto(ev) {
    var p = svg.createSVGPoint(); p.x = ev.clientX; p.y = ev.clientY;
    return p.matrixTransform(svg.getScreenCTM().inverse());
  }

  function relleno() {
    var max = Math.max.apply(null, comunas.map(function (c) { return (modo === 'titulares' ? c.titulares : c.agro_ha) || 0; }));
    comunas.forEach(function (c) {
      var v = (modo === 'titulares' ? c.titulares : c.agro_ha) || 0;
      var op = modo === 'ninguno' || !v ? 0 : 0.1 + 0.55 * Math.sqrt(v / max);
      c.nodos.forEach(function (n) { n.style.fillOpacity = op; });
    });
    $('cartoEscala').textContent = modo === 'ninguno' ? '' :
      _(modo === 'titulares' ? 'Gris más oscuro = más titulares que nombran la comuna (máximo: {n}).' : 'Gris más oscuro = más hectáreas agrícolas cerca del río (máximo: {n}).', { n: num(max) });
  }

  function dibujarMapa() {
    svg = $('cartoMapa');
    var gC = s('g', { 'class': 'c-comunas' }, svg), gA = s('g', { 'class': 'c-agro' }, svg), gR = s('g', {}, svg), gM = s('g', {}, svg);
    mapa.comunas.forEach(function (c) {
      c.nodos = c.anillos.map(function (a) {
        var n = s('path', { d: d(a, true), 'class': 'c-comuna' }, gC);
        n.addEventListener('click', function () { fichaComuna(c); });
        s('title', {}, n).textContent = c.nombre;
        return n;
      });
      comunas.push(c);
    });
    mapa.agro.forEach(function (a) { s('path', { d: d(a, true) }, gA); });
    mapa.rios.forEach(function (r) {
      var p = s('path', { d: d(r.linea), 'class': /Mapocho|San Francisco/.test(r.nombre) ? 'c-rio principal' : 'c-rio' }, gR);
      s('title', {}, p).textContent = r.nombre;
    });
    s('path', { d: d(mapa.recorrido), 'class': 'c-recorrido' }, gR);

    mapa.lugares.forEach(function (l) {
      var externo = s('g', {}, gM), g = s('g', { 'class': 'c-lugar ' + l.tipo }, externo);
      // Las fotos se dibujan algo más arriba para no tapar la planta ni el cauce.
      if (l.tipo === 'foto') g.setAttribute('transform', 'translate(0 -17)');
      if (l.tipo === 'faena') s('path', { d: 'M0 -9L8 6L-8 6Z' }, g);
      else if (l.tipo === 'planta') s('rect', { x: -6, y: -6, width: 12, height: 12 }, g);
      else { s('rect', { x: -9, y: -7, width: 18, height: 14, rx: 2 }, g); s('circle', { r: 3.5 }, g); }
      activable(g, _(l.nombre), function () {
        var img = null;
        if (l.img) { img = el('img'); img.src = O.url(l.img); img.alt = _('Río Mapocho desde {x}', { x: _(l.nombre) }); }
        ficha(_(l.nombre), [_(l.nota)], img);
      });
      marcas.push({ nodo: externo, p: P(l.lonlat) });
    });
    mapa.estaciones.slice().reverse().forEach(function (e) {
      var g = s('g', { 'class': 'c-estacion' }, gM);
      s('circle', { r: radioMn(e.mn), fill: colorMn(e.mn) }, g);
      activable(g, _('Estación {c}, manganeso total {v} mg/L', { c: e.codigo, v: num(e.mn) }), function () { fichaEstacion(e); });
      marcas.push({ nodo: g, p: P(e.lonlat) });
    });
    cursor = s('g', { 'class': 'c-cursor' }, gM);
    s('circle', { r: 7 }, cursor);
    cursor.style.display = 'none';

    var orden = ['Lo Barnechea', 'Las Condes', 'Providencia', 'Santiago', 'Pudahuel', 'Maipú', 'Talagante', 'El Monte'];
    mapa.comunas.slice().sort(function (a, b) {
      var i = orden.indexOf(a.nombre), j = orden.indexOf(b.nombre);
      return (i < 0 ? 99 : i) - (j < 0 ? 99 : j);
    }).forEach(function (c) {
      var t = s('text', { 'class': 'c-rotulo', 'text-anchor': 'middle' }, gM);
      t.textContent = c.nombre;
      rotulos.push({ nodo: t, p: P(c.centro), texto: c.nombre });
    });

    var arrastre = null, dedos = {}, pinza = 0;
    svg.addEventListener('pointerdown', function (e) {
      dedos[e.pointerId] = e;
      arrastre = { x: e.clientX, y: e.clientY, v: vista.slice(), movido: false };
      pinza = 0;
    });
    window.addEventListener('pointermove', function (e) {
      if (!dedos[e.pointerId]) return;
      dedos[e.pointerId] = e;
      var ids = Object.keys(dedos);
      if (ids.length === 2) {
        var a = dedos[ids[0]], b = dedos[ids[1]], dist = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
        if (pinza) zoom(pinza / dist);
        pinza = dist;
        return;
      }
      if (!arrastre) return;
      var dx = e.clientX - arrastre.x, dy = e.clientY - arrastre.y, u = escala();
      if (Math.abs(dx) + Math.abs(dy) > 4) arrastre.movido = true;
      if (arrastre.movido) { vista[0] = arrastre.v[0] - dx * u; vista[1] = arrastre.v[1] - dy * u; aplicar(); }
    });
    ['pointerup', 'pointercancel'].forEach(function (t) {
      window.addEventListener(t, function (e) { delete dedos[e.pointerId]; pinza = 0; });
    });
    svg.addEventListener('click', function (e) { if (arrastre && arrastre.movido) e.stopPropagation(); }, true);
    svg.addEventListener('dblclick', function (e) { var p = punto(e); zoom(0.6, p.x, p.y); });
    // Zoom con rueda solo si se mantiene Ctrl o ⌘, para no secuestrar el desplazamiento de la página.
    svg.addEventListener('wheel', function (e) {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault(); var p = punto(e); zoom(e.deltaY > 0 ? 1.15 : 0.87, p.x, p.y);
    }, { passive: false });

    $('cartoMas').addEventListener('click', function () { zoom(0.7); });
    $('cartoMenos').addEventListener('click', function () { zoom(1.4); });
    Array.prototype.forEach.call(document.querySelectorAll('[data-vista]'), function (b) {
      b.addEventListener('click', function () { ver(b.getAttribute('data-vista')); });
    });
    $('cartoModo').addEventListener('change', function () { modo = this.value; relleno(); });
    $('cartoAgro').addEventListener('change', function () { gA.style.display = this.checked ? '' : 'none'; });
    window.addEventListener('resize', aplicar);
    ver('cuenca');
  }

  function dibujarPerfil() {
    var c = $('cartoPerfil'), W = Math.max(320, c.clientWidth), H = 240, L = 46, R = 14, T = 18, B = 30;
    c.textContent = '';
    var g = s('svg', { viewBox: '0 0 ' + W + ' ' + H, width: '100%', role: 'img', 'aria-label': _('Perfil de altitud del recorrido del agua') }, c);
    var max = mapa.largo_km;
    function x(km) { return L + km / max * (W - L - R); }
    function y(a) { return T + (1 - a / 3000) * (H - T - B); }
    [0, 1000, 2000, 3000].forEach(function (a) {
      s('line', { x1: L, x2: W - R, y1: y(a), y2: y(a), 'class': 'p-rejilla' }, g);
      s('text', { x: L - 6, y: y(a) + 4, 'text-anchor': 'end', 'class': 'p-eje' }, g).textContent = num(a);
    });
    for (var k = 0; k <= max; k += 20) s('text', { x: x(k), y: H - 10, 'text-anchor': 'middle', 'class': 'p-eje' }, g).textContent = k + ' km';
    s('text', { x: L + 2, y: T - 6, 'class': 'p-eje' }, g).textContent = _('m s. n. m.');
    s('path', { d: 'M' + mapa.perfil.map(function (p) { return x(p.km) + ' ' + y(p.alt); }).join('L'), 'class': 'p-linea' }, g);
    var guia = s('line', { y1: T, y2: H - B, 'class': 'p-guia' }, g);
    var lectura = s('text', { y: T + 10, 'class': 'p-lectura' }, g);
    guia.style.display = 'none';
    mapa.estaciones.forEach(function (e) {
      if (e.km == null) return;
      var p = mapa.perfil.reduce(function (a, b) { return Math.abs(b.km - e.km) < Math.abs(a.km - e.km) ? b : a; });
      var n = s('g', {}, g);
      s('circle', { cx: x(e.km), cy: y(p.alt), r: 6, fill: colorMn(e.mn), 'class': 'p-punto' }, n);
      activable(n, e.codigo + ' ' + _(e.nombre), function () { fichaEstacion(e); });
      s('text', { x: x(e.km) + 9, y: y(p.alt) - 4, 'class': 'p-rotulo' }, g).textContent = e.codigo;
    });
    function mover(ev) {
      var r = g.getBoundingClientRect(), km = ((ev.clientX - r.left) / r.width * W - L) / (W - L - R) * max;
      if (km < 0 || km > max) return;
      var p = mapa.perfil.reduce(function (a, b) { return Math.abs(b.km - km) < Math.abs(a.km - km) ? b : a; });
      guia.style.display = ''; guia.setAttribute('x1', x(p.km)); guia.setAttribute('x2', x(p.km));
      lectura.textContent = 'km ' + num(Math.round(p.km)) + ' · ' + num(p.alt) + ' m';
      var der = p.km > max * 0.75;
      lectura.setAttribute('x', x(p.km) + (der ? -6 : 6)); lectura.setAttribute('text-anchor', der ? 'end' : 'start');
      var q = P(p.lonlat);
      marcas = marcas.filter(function (m) { return m.nodo !== cursor; });
      marcas.push({ nodo: cursor, p: q }); cursor.style.display = '';
      cursor.setAttribute('transform', 'translate(' + q[0] + ' ' + q[1] + ') scale(' + escala() + ')');
    }
    g.addEventListener('pointermove', mover);
    g.addEventListener('pointerdown', mover);
  }

  function dibujarManganeso() {
    var c = $('cartoMn'), t = $('cartoTabla'), max = Math.max.apply(null, mapa.estaciones.map(function (e) { return e.mn; }));
    mapa.estaciones.forEach(function (e) {
      var fila = el('button', null, 'mn-fila'); fila.type = 'button';
      fila.appendChild(el('span', _(e.nombre) + (e.rama === 'afluente' ? ' ' + _('(afluente)') : ''), 'mn-nombre'));
      var pista = el('span', null, 'mn-pista'), barra = el('span', null, 'mn-barra');
      barra.style.width = Math.max(0.6, e.mn / max * 100) + '%';
      pista.appendChild(barra); fila.appendChild(pista);
      fila.appendChild(el('span', num(e.mn), 'mn-valor'));
      fila.addEventListener('click', function () { fichaEstacion(e); vista = [P(e.lonlat)[0] - 9, P(e.lonlat)[1] - 7, 18, 14]; aplicar(); $('cartoMapa').scrollIntoView({ block: 'center', behavior: 'smooth' }); });
      c.appendChild(fila);
      var tr = el('tr');
      [e.codigo, _(e.nombre), num(e.mn), num(e.mn_dis), num(e.ph)].forEach(function (v) { tr.appendChild(el('td', v)); });
      t.appendChild(tr);
    });
  }

  function contarTitulares(items) {
    mapa.comunas.forEach(function (c) {
      // "Santiago" se omite: casi siempre nombra la ciudad entera y no la comuna.
      if (c.nombre === 'Santiago') { c.titulares = null; return; }
      var re = new RegExp('\\b' + norm(c.nombre) + '\\b');
      c.titulares = items.filter(function (i) { return re.test(norm(i.titulo)); }).length;
    });
  }

  function json(r) { return fetch(r, { cache: 'no-cache' }).then(function (x) { if (!x.ok) throw new Error(r); return x.json(); }); }
  Promise.all([json(O.base + 'data/mapa.json'), json(O.base + 'data/feed.json').catch(function () { return null; })]).then(function (r) {
    mapa = r[0];
    mapa.comunas.forEach(function (c) { c.titulares = null; });
    if (r[1]) contarTitulares(r[1].items);
    dibujarMapa(); dibujarPerfil(); dibujarManganeso();
    var t; window.addEventListener('resize', function () { clearTimeout(t); t = setTimeout(dibujarPerfil, 200); });
  }).catch(function () { ficha(_('No se pudo cargar la cartografía'), [_('Recarga la página para intentarlo de nuevo.')]); });
})();
