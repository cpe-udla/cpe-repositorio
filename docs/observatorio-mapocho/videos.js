/* Videos de prensa. La lista se edita en data/videos.txt */
(function () {
  var O = window.OBS, _ = O.t;
  var antes = document.getElementById('obsContexto');
  if (!antes || document.getElementById('obsVideos')) return;
  antes = antes.previousElementSibling;
  function el(t, c, x) { var e = document.createElement(t); if (c) e.className = c; if (x) e.textContent = x; return e; }
  function leer(l) {
    var p = l.split('|').map(function (s) { return s.trim(); });
    var id = /(?:v=|youtu\.be\/|shorts\/|live\/|embed\/)([\w-]{11})/.exec(l);
    if (l.trim()[0] === '#' || p.length < 5 || !id) return null;
    var t = /[?&]t=(\d+)/.exec(l);
    return { tipo: p[0], medio: p[1], fecha: p[2], texto: p[3], id: id[1], t: t ? t[1] : 0 };
  }
  function ficha(v) {
    var f = el('figure'), b = el('button', 'vid-b'), i = el('img');
    i.src = 'https://i.ytimg.com/vi/' + v.id + '/hqdefault.jpg'; i.alt = ''; i.loading = 'lazy';
    b.type = 'button'; b.setAttribute('aria-label', _('Reproducir video de {m}: {t}', { m: v.medio, t: _(v.texto) }));
    b.append(i, el('span', '', '▶'));
    b.onclick = function () {
      var m = el('iframe', 'vid-b');
      m.src = 'https://www.youtube-nocookie.com/embed/' + v.id + '?autoplay=1&start=' + v.t;
      m.title = v.medio + ': ' + _(v.texto); m.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen'; m.allowFullscreen = true;
      b.replaceWith(m);
    };
    var c = el('figcaption'), a = el('a', '', _('{m} en YouTube ↗', { m: v.medio }));
    a.href = 'https://www.youtube.com/watch?v=' + v.id; a.target = '_blank'; a.rel = 'noopener';
    c.append(el('strong', '', _(v.tipo) + '. '), _(v.texto) + ' ' + _('Fuente: '), a, ', ' + _(v.fecha) + '.');
    f.append(b, c); return f;
  }
  fetch(O.base + 'data/videos.txt?t=' + Date.now()).then(function (r) { if (!r.ok) throw 0; return r.text(); }).then(function (s) {
    var vs = s.split('\n').map(leer).filter(Boolean); if (!vs.length) return;
    var css = el('style', '', '.vid-g{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:20px}.vid-g figure{margin:0}.vid-g figcaption{font-size:.86rem;margin-top:8px}.vid-b{display:block;position:relative;width:100%;aspect-ratio:16/9;border:0;padding:0;background:#0b0b0b;cursor:pointer}.vid-b img{width:100%;height:100%;object-fit:cover}.vid-b span{position:absolute;left:0;bottom:0;background:#0b0b0b;color:#fff;padding:8px 14px}');
    var h = el('h2', 'section'), g = el('div', 'vid-g'); h.append(el('span', '', _('Videos de prensa'))); g.id = 'obsVideos';
    vs.forEach(function (v) { g.append(ficha(v)); });
    document.head.append(css); antes.before(h, g);
  }).catch(function () {});
})();
