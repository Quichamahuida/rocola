'use strict';
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const py = (c, d) => window.webkit.messageHandlers.n.postMessage(JSON.stringify({ c, ...d }));
const norm = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const mm = (s) => { s = Math.max(0, Math.floor(s)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60; return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(s % 60).padStart(2, '0'); };
const REG = () => (lengua === 'es' ? 'es-CL' : 'en');
const plural = (n, a, b) => n.toLocaleString(REG()) + ' ' + T(n === 1 ? a : b);
const TABS = ['Álbumes', 'Artistas', 'Listas', 'Varios', 'En este equipo'];
const FR = ['30', '60', '120', '240', '470', '950', '1.9k', '3.8k', '7.5k', '15k'];
const NOTA = '<svg width="12" height="12" viewBox="0 0 12 12" fill="currentColor" aria-hidden="true"><path d="M5 0h6v2.5H6.5V9A2.5 2.5 0 1 1 5 6.8z"/></svg>';
const FL = (ab) => `<svg width="12" height="12" viewBox="0 0 12 12" fill="currentColor" aria-hidden="true"><path d="${ab ? 'M1 3h10L6 10z' : 'M3 1v10l7-5z'}"/></svg>`;
const BAJAR = '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M8 2v8M4.5 7L8 10.5 11.5 7M2.5 14h11"/></svg>';
const LISTO = '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path d="M3 8.5l3.5 3.5L13 4.5"/></svg>';
const MAS = '<svg width="16" height="4" viewBox="0 0 16 4" fill="currentColor" aria-hidden="true"><circle cx="2" cy="2" r="1.8"/><circle cx="8" cy="2" r="1.8"/><circle cx="14" cy="2" r="1.8"/></svg>';

const S = { v: 'Álbumes', q: '', artista: null, abiertos: new Set(), alb: [], var: [], sueltasG: new Set(), gv: false, espacio: 0, P: new Map(), fav: [], listas: [], cola: [], idx: -1, act: null, red: new Set(), carpetas: [], ajus: null, leyendo: false, copias: {}, modo: 'Lista', aj: {}, eq: 'Plano', comp: false, arrastra: false, cargada: false };

// ---------- lo que llega desde el programa ----------
const N = {
  ajustes(d) {
    Object.assign(S, { fav: d.fav, listas: d.listas, modo: d.modo, aj: d.ajustes, eq: d.eq, carpetas: d.carpetas, ajus: d });
    $('#vol').value = d.vol;
    if (lengua !== d.lengua || !S.puesto) { lengua = d.lengua; S.puesto = true; traducirPagina(); $('#q').placeholder = T('Buscar'); if (S.act) N.actual(S.act); pintar(); pintarCola(); N.estado(); }
    $('#carpeta').textContent = d.carpetas.map((c) => c.n).join(', ');
    $('#carpeta').title = d.carpetas.map((c) => c.r).join('\n');
    if ($('#dlg').open && $('#dlg').dataset.q === 'carpetas') verCarpetas();
    if (!d.carpetas.length) pintar();
    $('#azar').classList.toggle('on', d.azar);
    $('#azar').setAttribute('aria-pressed', d.azar);
    $('#repetir').classList.toggle('on', d.repetir !== 'no');
    $('#repetir').textContent = T(d.repetir === 'una' ? 'Repetir una' : 'Repetir');
    pintarEq(); pintarFav();
    if (S.v === 'Listas') pintar();
  },
  biblioteca(d) {
    S.alb = d.albumes; S.var = d.varios; S.gv = d.gv; S.lv = d.lv; S.sueltasG = new Set(d.sueltasG); S.espacio = d.espacio; S.cargada = true;
    S.P = new Map();
    for (const a of S.alb) { a.b = norm(a.t + ' ' + a.ar); for (const p of a.ps) S.P.set(p[0], { p, a }); }
    for (const p of S.var) S.P.set(p[0], { p, a: null });
    pintar();
  },
  cola(d) { S.cola = d.ps; S.idx = d.i; pintarCola(); },
  actual(d) {
    S.act = d;
    const son = !!(d && d.son);
    document.body.classList.toggle('suena', son);
    $('#playico').setAttribute('d', son ? 'M3 2h4v14H3zM11 2h4v14h-4z' : 'M3 1v16l13-8z');
    $('#play').setAttribute('aria-label', T(son ? 'Pausar' : 'Reproducir'));
    $('#tit').textContent = d ? d.t : 'Rocola';
    $('#sub').textContent = d ? d.a + ', ' + d.al : T('Elige una canción');
    $('#info').textContent = d ? d.f + ', ' + (d.local ? T('este equipo') : d.de) : '';
    $('#total').textContent = mm(d ? d.s : 0);
    $('#pos').max = d ? Math.max(1, d.s) : 1;
    if (d) S.idx = d.i;
    if (!son) N.nivel(Array(20).fill(0.04));
    ponerPos(d ? d.pos : 0);
    pintarFav(); marcar();
  },
  pos(s) { if (!S.arrastra) ponerPos(s); },
  nivel(v) { if (S.comp) return; const b = $('#barras').children; const q = document.body.classList.contains('suena'); for (let i = 0; i < b.length; i++) b[i].style.transform = `scaleY(${q ? v[i] : 0.04})`; },
  tinte(c) { const r = document.documentElement.style; r.setProperty('--c1', c ? c[0] : '#1f4e5a'); r.setProperty('--c2', c ? c[1] : '#e2a24a'); },
  red(d) { const cambio = JSON.stringify([...S.red]) !== JSON.stringify(d.si); S.red = new Set(d.si); S.leyendo = d.leyendo; S.visto = true; N.estado(); if (cambio || !S.alb.length) pintar(); },
  estado() {
    const mal = S.carpetas.filter((c) => !S.red.has(c.id));
    document.body.classList.toggle('sinred', S.visto && mal.length > 0);
    $('#red').hidden = !S.carpetas.length;
    $('#redtxt').textContent = S.leyendo ? T('Leyendo biblioteca') : !S.visto ? T('Buscando carpetas') : mal.length ? T('{x} sin conexión', { x: mal[0].n }) : T('Biblioteca al día');
    if ($('#dlg').open && $('#dlg').dataset.q === 'carpetas') verCarpetas();
  },
  avance([h, t]) { if (t) $('#redtxt').textContent = T('Leyendo {a} de {b}', { a: h.toLocaleString(REG()), b: t.toLocaleString(REG()) }); },
  copia(d) { if (d.p === null) delete S.copias[d.k]; else S.copias[d.k] = d.p; const e = document.querySelectorAll(`.gu[data-k="${CSS.escape(d.k)}"]`); e.forEach((b) => { if (d.p !== null) { b.textContent = d.p + '%'; b.title = T('Cancelar'); } }); },
  compacto(si) { S.comp = si; document.body.classList.toggle('comp', si); },
  aviso(t) { const a = $('#aviso'); a.textContent = t; a.hidden = false; clearTimeout(N.ta); N.ta = setTimeout(() => { a.hidden = true; }, 4500); }
};
window.N = N;

function ponerPos(s) {
  const d = S.act ? S.act.s : 0;
  $('#ahora').textContent = mm(s);
  $('#pos').value = s;
  $('#brazo').style.transform = `rotate(${S.act ? 12.8 + 21.3 * Math.min(1, s / Math.max(1, d)) : 0}deg)`;
}

// ---------- dibujo ----------
// p[7]: hay copia en este equipo; p[8]: carpetas donde esta
const disp = (p) => !!p[7] || p[8].some((r) => S.red.has(r));
const dispA = (a) => a.g || a.ps.some(disp);
function botonGuardar(k, g, nombre) {
  const p = S.copias[k];
  const t = T(p !== undefined ? 'Cancelar' : g ? 'Quitar de este equipo' : 'Guardar en este equipo');
  return `<button class="gu ${g ? 'si' : ''}" data-k="${k}" data-a="guardar" title="${t}" aria-label="${t}: ${esc(nombre)}">${p !== undefined ? p + '%' : g ? LISTO : BAJAR}</button>`;
}
const cab = (vs) => `<div class="fila cab ${vs ? 'vs' : ''}"><span>${T('Título')}</span><span>${T('Artista')}</span><span>${T('Formato')}</span><span class="der">${T('Duración')}</span><span class="der">${vs || S.alb.every((a) => a.loc) ? '' : T('Guardar')}</span></div>`;
function filaPista(p, grupo, vs) {
  return `<div class="fila ${vs ? 'vs' : 'pista'} ${disp(p) ? '' : 'no'}" data-id="${p[0]}" data-g="${grupo}"><button class="t" data-a="tocar" title="${esc(p[6])}">${NOTA}<span class="cor">${esc(p[1])}</span></button><span class="cor">${esc(p[2] || T('Desconocido'))}</span><span class="cor">${esc(p[4])}</span><span class="der">${mm(p[3])}</span><span class="acc"><button class="mas" data-a="menu" aria-label="${T('Más opciones')}: ${esc(p[1])}">${MAS}</button></span></div>`;
}
function filaAlbum(a) {
  const ab = S.abiertos.has(a.id) || (S.q && a._cs);
  const s = a.ps.reduce((n, p) => n + p[3], 0);
  return `<div class="fila alb ${dispA(a) ? '' : 'no'}" data-alb="${a.id}"><button class="t" data-a="abrir" aria-expanded="${!!ab}">${FL(ab)}<span class="cor">${esc(a.t)}</span></button><span class="cor">${esc(a.ar)}</span><span class="cor">${esc(a.f)}</span><span class="der">${mm(s)}</span><span class="acc"><button class="mas" data-a="menualb" aria-label="${T('Más opciones')}: ${esc(a.t)}">${MAS}</button>${a.loc ? '' : botonGuardar(a.id, a.g, a.t)}</span></div>` + (ab ? a.ps.map((p) => filaPista(p, a.id)).join('') : '');
}
function tarjeta(a) {
  return `<article class="car ${dispA(a) ? '' : 'no'}" data-alb="${a.id}"><button class="tapa" data-a="tocaralb" aria-label="${T('Reproducir')}: ${esc(a.t)}"></button><b class="cor" title="${esc(a.t)}">${esc(a.t)}</b><small class="cor">${esc(a.ar)}</small><div class="pie"><span>${esc(a.f)}</span><span class="acc"><button class="mas" data-a="menualb" aria-label="${T('Más opciones')}: ${esc(a.t)}">${MAS}</button>${a.loc ? '' : botonGuardar(a.id, a.g, a.t)}</span></div></article>`;
}
function albumesVisibles() {
  const q = norm(S.q.trim());
  return S.alb.filter((a) => {
    if (S.v === 'En este equipo' && !a.g) return false;
    if (S.artista && a.ar !== S.artista) return false;
    a._cs = false;
    if (!q || a.b.includes(q)) return true;
    a._cs = a.ps.some((p) => norm(p[1] + ' ' + p[2]).includes(q));
    return a._cs;
  });
}
function vacio() {
  if (S.q) return T('No encontré nada con ese nombre.');
  if (S.v === 'En este equipo') return T('Aún no hay música en este equipo. Usa la flecha de un álbum de red para guardarlo, o agrega una carpeta local en Opciones.');
  if (S.leyendo || !S.visto) return T('Leyendo tu biblioteca por primera vez. Puede tardar varios minutos; después solo se leen los cambios.');
  return T(S.red.size ? 'No encontré música en tus carpetas.' : 'No puedo ver tus carpetas de música. Revisa que estén conectadas.');
}
const bienvenida = () => `<div class="hola"><h3>${T('¿Dónde está tu música?')}</h3><p>${T('Rocola solo lee tus archivos: no los mueve, no los cambia y no los sube a internet. Puedes sumar más carpetas después.')}</p><div>${S.ajus.musica ? `<button class="pill on" data-a="usarmusica">${esc(T('Usar «{x}»', { x: S.ajus.musica.split('/').pop() }))}</button><button class="pill" data-a="elegir">${T('Elegir otra carpeta')}</button>` : `<button class="pill on" data-a="elegir">${T('Elegir carpeta')}</button>`}</div></div>`;
function pintar(arriba) {
  $('#tabs').innerHTML = TABS.map((t) => `<button class="pill ${S.v === t ? 'on' : ''}" data-tab="${t}" aria-pressed="${S.v === t}">${T(t)}</button>`).join('');
  const alb = S.v === 'Álbumes' || S.v === 'En este equipo';
  $('#sec').textContent = S.artista && alb ? S.artista : T(S.v);
  $('#extra').innerHTML = alb ? (S.artista ? '<button class="pill ch" data-a="todos">' + T('Ver todos') + '</button>' : '') + ['Lista', 'Carátulas'].map((m) => `<button class="pill ch ${S.modo === m ? 'on' : ''}" data-modo="${m}" aria-pressed="${S.modo === m}">${T(m)}</button>`).join('')
    : S.v === 'Listas' ? `<button class="pill ch" data-a="nueva">${T('Nueva lista')}</button>` : S.v === 'Varios' && S.var.length && !S.lv ? `<button class="pill ch" data-a="gvarios">${T(S.copias.varios !== undefined ? 'Cancelar' : S.gv ? 'Quitar de este equipo' : 'Guardar en este equipo')}</button>` : '';
  const c = $('#cont'), y = c.scrollTop, q = norm(S.q.trim());
  let h = '';
  if (alb) {
    const v = albumesVisibles();
    const sueltas = S.v === 'En este equipo' ? S.var.filter((p) => S.sueltasG.has(p[0]) && (!q || norm(p[1] + ' ' + p[2]).includes(q))) : [];
    if (S.modo === 'Lista') h = v.length || sueltas.length ? cab() + v.map(filaAlbum).join('') : '';
    else h = v.length ? `<div class="grid">${v.map(tarjeta).join('')}</div>` : '';
    if (sueltas.length) h += `<div class="tl"><h3>${T('Canciones sueltas')}</h3></div>` + sueltas.map((p) => filaPista(p, 'laptop', true)).join('');
    if (S.v === 'Álbumes' && q) {
      const vs = S.var.filter((p) => norm(p[1] + ' ' + p[2]).includes(q));
      if (vs.length) h += `<div class="tl"><h3>${T('En Varios')}</h3></div>` + vs.map((p) => filaPista(p, 'varios', true)).join('');
    }
  } else if (S.v === 'Artistas') {
    const m = new Map();
    for (const a of S.alb) m.set(a.ar, (m.get(a.ar) || 0) + 1);
    h = [...m].filter(([n]) => norm(n).includes(q)).sort((a, b) => a[0].localeCompare(b[0], lengua)).map(([n, k]) => `<button class="art" data-art="${esc(n)}"><b class="cor">${esc(n)}</b><span>${plural(k, 'álbum', 'álbumes')}</span></button>`).join('');
  } else if (S.v === 'Varios') {
    const f = S.var.filter((p) => !q || norm(p[1] + ' ' + p[2] + ' ' + p[6]).includes(q)), si = f.filter((p) => p[2]), no = f.filter((p) => !p[2]);
    if (f.length) h = cab(true) + si.map((p) => filaPista(p, 'varios', true)).join('') + (no.length ? `<div class="tl"><h3>${T('Por identificar')}</h3></div>` + no.map((p) => filaPista(p, 'varios', true)).join('') : '');
  } else {
    const una = (t, ids, g, btn) => { const ps = ids.map((i) => S.P.get(i)?.p).filter((p) => p && (!q || norm(p[1] + ' ' + p[2]).includes(q))); return `<div class="tl"><h3>${esc(t)}</h3>${btn}</div>` + (ps.length ? ps.map((p) => filaPista(p, g, true)).join('') : `<p class="nada" style="padding:2px 10px 8px">${T(g === 'fav' ? 'Marca canciones con el corazón y aparecerán aquí.' : 'Vacía. Agrega canciones con el botón de tres puntos.')}</p>`); };
    h = una(T('Favoritas'), S.fav, 'fav', '') + S.listas.map((l, i) => una(l.n, l.ids, 'l' + i, `<button class="mas" data-a="menulista" data-i="${i}" aria-label="${T('Más opciones')}: ${esc(l.n)}">${MAS}</button>`)).join('');
  }
  c.innerHTML = S.ajus && !S.carpetas.length ? bienvenida() : h || `<p class="nada">${S.cargada ? vacio() : T('Abriendo tu biblioteca.')}</p>`;
  mira.disconnect();
  c.querySelectorAll('.car').forEach((e) => mira.observe(e));
  c.scrollTop = arriba ? 0 : y;
  const n = S.alb.reduce((k, a) => k + a.ps.length, 0) + S.var.length, gb = S.espacio >= 1000 ? (S.espacio / 1000).toLocaleString(REG(), { maximumFractionDigits: 1 }) + ' GB' : S.espacio + ' MB';
  $('#pie').textContent = `${plural(S.alb.length, 'álbum', 'álbumes')}, ${plural(n, 'canción', 'canciones')}. ${T('En este equipo')}: ${gb}`;
  marcar();
}
function pintarCola() {
  $('#cola').innerHTML = S.cola.map((p, i) => `<div class="c" data-i="${i}"><i>${i + 1}</i><button class="cor" data-a="colair" title="${esc(p[2])}">${esc(p[1])}</button><span>${mm(p[3])}</span><button class="x" data-a="colax" aria-label="${T('Quitar de la cola')}: ${esc(p[1])}">×</button></div>`).join('') || `<p class="nada">${T('Toca una canción y su álbum aparecerá aquí.')}</p>`;
  $('#colatxt').textContent = S.cola.length ? plural(S.cola.length, 'canción', 'canciones') + ', ' + mm(S.cola.reduce((n, p) => n + p[3], 0)) : '';
  marcar(true);
}
// las caratulas se piden solo cuando la tarjeta esta por verse
const mira = new IntersectionObserver((es) => { for (const e of es) if (e.isIntersecting) { mira.unobserve(e.target); const i = new Image(); i.alt = ''; i.src = 'car/' + e.target.dataset.alb; e.target.querySelector('.tapa').append(i); } }, { root: $('#cont'), rootMargin: '300px' });
let ultimo = null;
function marcar(forzar) {
  const id = S.act?.id, al = S.act?.alid;
  document.querySelectorAll('.fila.ya,.car.ya').forEach((e) => e.classList.remove('ya'));
  if (id) document.querySelectorAll(`.fila[data-id="${id}"]`).forEach((e) => e.classList.add('ya'));
  if (al) document.querySelectorAll(`.car[data-alb="${al}"]`).forEach((e) => e.classList.add('ya'));
  const f = $('#cola').children;
  for (const e of f) e.classList.toggle('on', +e.dataset.i === S.idx);
  if ((forzar || ultimo !== S.idx) && f[S.idx]) f[S.idx].scrollIntoView({ block: 'nearest' });
  ultimo = S.idx;
}
function pintarFav() {
  const si = !!S.act && S.fav.includes(S.act.id), g = $('#fav svg');
  g.setAttribute('fill', si ? '#ffb02e' : 'none'); g.setAttribute('stroke', si ? '#ffb02e' : '#fff');
  $('#fav').setAttribute('aria-label', T(si ? 'Quitar de favoritas' : 'Agregar a favoritas'));
}
const db = (v) => (v > 0 ? '+' : '') + v;
function pintarEq() {
  $('#ajustes').innerHTML = `<button class="pill ch" data-a="menueq" aria-haspopup="menu" title="${T('Elegir ajuste')}">${esc(T(S.eq))} ${FL(true)}</button>`;
  const v = S.aj[S.eq];
  if (!$('#bandas').children.length) $('#bandas').innerHTML = FR.map((f, i) => `<label><b></b><span><input type="range" min="-12" max="12" data-b="${i}" aria-label="${f} Hz"></span>${f}</label>`).join('');
  [...$('#bandas').children].forEach((l, i) => { l.querySelector('input').value = v[i]; l.querySelector('b').textContent = db(v[i]); });
}

// ---------- menus y dialogos ----------
function menu(x, y, ops) {
  const m = $('#menu');
  m.innerHTML = ops.map((o, i) => (o ? `<button role="menuitem" data-m="${i}">${esc(o[0])}</button>` : '<hr>')).join('');
  m.hidden = false;
  m.style.left = Math.max(6, Math.min(x, innerWidth - m.offsetWidth - 8)) + 'px';
  m.style.top = Math.max(6, Math.min(y, innerHeight - m.offsetHeight - 8)) + 'px';
  m.onclick = (e) => { const b = e.target.closest('[data-m]'); if (b) { cerrarMenu(); ops[+b.dataset.m][1](); } };
  m.querySelector('button').focus();
}
const cerrarMenu = () => { $('#menu').hidden = true; };
const aListas = (ids) => [...S.listas.map((l, i) => [T('Agregar a «{x}»', { x: l.n }), () => py('listas', { h: 'sumar', i, ids })]), [T('Agregar a una lista nueva'), () => pedir(T('Nueva lista'), [['n', T('Nombre'), '']], T('Crear'), (d) => py('listas', { h: 'crear', n: d.n, ids }))]];
function menuPista(id, g, x, y) {
  const p = S.P.get(id)?.p; if (!p) return;
  const l = /^l\d+$/.test(g) ? +g.slice(1) : -1;
  menu(x, y, [[T('Reproducir a continuación'), () => py('agregar', { ids: [id], luego: true })], [T('Agregar a la cola'), () => py('agregar', { ids: [id] })], [T(S.fav.includes(id) ? 'Quitar de favoritas' : 'Agregar a favoritas'), () => py('fav', { id })], null, ...aListas([id]),
    ...(l >= 0 ? [[T('Quitar de esta lista'), () => py('listas', { h: 'sacar', i: l, id })]] : []), null, [T('Corregir título y artista'), () => pedir(T('Corregir datos'), [['t', T('Título'), p[1]], ['a', T('Artista'), p[2]]], T('Guardar'), (d) => py('corregir', { id, t: d.t, a: d.a }))]]);
}
function menuAlbum(a, x, y) {
  const ids = a.ps.map((p) => p[0]);
  menu(x, y, [[T('Reproducir'), () => py('tocar', { ids })], [T('Reproducir a continuación'), () => py('agregar', { ids, luego: true })], [T('Agregar a la cola'), () => py('agregar', { ids })], null, ...aListas(ids)]);
}
function pedir(titulo, campos, ok, fn) {
  const d = $('#dlg');
  d.dataset.q = '';
  d.innerHTML = `<form method="dialog"><h2>${esc(titulo)}</h2>${campos.map(([k, n, v]) => `<label>${esc(n)}<input name="${k}" value="${esc(v)}" autocomplete="off"></label>`).join('')}<div class="bot"><button class="pill" value="no" type="button">${T('Cancelar')}</button><button class="pill on" value="si">${esc(ok)}</button></div></form>`;
  const f = d.querySelector('form');
  f.onsubmit = () => fn(Object.fromEntries(new FormData(f)));
  d.querySelector('[value=no]').onclick = () => d.close();
  if (!d.open) d.showModal();
  const i = d.querySelector('input'); if (i) i.select();
}
function verCarpetas() {
  const d = $('#dlg');
  d.dataset.q = 'carpetas';
  d.innerHTML = `<h2>${T('Carpetas de música')}</h2>${S.carpetas.map((c) => `<div class="carp"><div><b class="cor">${esc(c.n)}</b><small class="cor" title="${esc(c.r)}">${esc(c.r)}</small><small>${T(S.red.has(c.id) ? 'Disponible' : 'Sin conexión')}, ${T(c.local ? 'en este equipo' : 'red o disco externo')}</small></div><button class="pill ch" data-a="quitarcarp" data-id="${c.id}">${T('Quitar')}</button></div>`).join('')}<div class="bot">${S.ajus.musica && !S.carpetas.some((c) => c.r === S.ajus.musica) ? `<button class="pill" data-a="usarmusica">${esc(T('Agregar «{x}»', { x: S.ajus.musica.split('/').pop() }))}</button>` : ''}<button class="pill" data-a="elegir">${T('Agregar carpeta')}</button><button class="pill on" data-a="cerrardlg">${T('Listo')}</button></div>`;
  if (!d.open) d.showModal();
}
function verAcerca() {
  const d = $('#dlg');
  d.dataset.q = '';
  d.innerHTML = `<h2>Rocola</h2><p>${T('Un reproductor para tu propia música, con el aire de los que usábamos a comienzos de los 2000.')}</p><p>${T('Idea y dirección de Quichamahuida, persona aficionada a la música y a la programación. El diseño se trabajó junto con Claude, una IA de Anthropic, que escribió el código.')}</p><p>${T('Software libre, licencia GPL 3 o posterior. Letra: Barlow, licencia OFL.')}</p><p>${T('Versión {x}', { x: S.ajus.version })}</p><div class="bot"><button class="pill on" data-a="cerrardlg">${T('Listo')}</button></div>`;
  if (!d.open) d.showModal();
}
const abajo = (b) => { const r = b.getBoundingClientRect(); return [r.left, r.bottom + 4]; };
const grupoIds = (g) => g === 'varios' ? S.var.map((p) => p[0]) : g === 'laptop' ? [...S.sueltasG] : g === 'fav' ? S.fav : /^l\d+$/.test(g) ? S.listas[+g.slice(1)].ids : (S.alb.find((a) => a.id === g)?.ps || []).map((p) => p[0]);

// ---------- acciones ----------
const alternar = (k, g, ids) => py('guardar', { k, si: !g && S.copias[k] === undefined, ids });
const A = {
  play: () => py('play'), prev: () => py('prev'), next: () => py('next'), azar: () => py('azar'), repetir: () => py('repetir'), leer: () => py('leer'), carpetas: () => verCarpetas(), elegir: () => py('carpeta_elegir'), usarmusica: () => py('carpeta_sumar', { r: S.ajus.musica }), cerrardlg: () => $('#dlg').close(),
  quitarcarp: (e, f, b) => { const c = S.carpetas.find((x) => x.id === b.dataset.id); pedir(T('¿Quitar «{x}» de la biblioteca? Tus archivos originales no se tocan. Se borran las copias que Rocola guardó en este equipo desde esa carpeta.', { x: c.n }), [], T('Quitar'), () => py('carpeta_quitar', { id: c.id })); },
  opciones: (e, f, b) => menu(...abajo(b), [[T('Carpetas de música'), verCarpetas], [T('Volver a leer la biblioteca'), () => py('leer')], null, ...[['auto', T('Automático')], ['es', 'Español'], ['en', 'English']].map(([v, n]) => [T('Idioma') + ': ' + n + (S.ajus.idioma === v ? '  ✓' : ''), () => py('idioma', { v })]), null, [T('Acerca de Rocola'), verAcerca]]),
  menueq: (e, f, b) => menu(...abajo(b), [...Object.keys(S.aj).map((n) => [T(n) + (n === S.eq ? '  ✓' : ''), () => { S.eq = n; py('eq', { n }); pintarEq(); }]), null, [T('Guardar como ajuste nuevo'), () => pedir(T('Ajuste nuevo'), [['n', T('Nombre'), '']], T('Guardar'), (d) => py('eq_nuevo', { n: d.n }))], S.ajus.base.includes(S.eq) ? [T('Volver al valor original'), () => py('eq_original')] : [T('Borrar este ajuste'), () => py('eq_borrar')]]),
  fav: () => S.act && py('fav', { id: S.act.id }), comp: () => py('compacto', { si: !S.comp }), mini: () => py('minimizar'), cerrar: () => py('cerrar'),
  tocar: (e, f) => { const v = [...document.querySelectorAll(`.fila[data-g="${f.dataset.g}"]`)].map((x) => x.dataset.id); py('tocar', { ids: S.q && !S.alb.some((a) => a.id === f.dataset.g) ? v : grupoIds(f.dataset.g), id: f.dataset.id }); },
  abrir: (e, f) => { const i = f.dataset.alb; S.abiertos.has(i) ? S.abiertos.delete(i) : S.abiertos.add(i); pintar(); document.querySelector(`.fila[data-alb="${i}"] .t`)?.focus({ preventScroll: true }); },
  tocaralb: (e, f) => py('tocar', { ids: grupoIds(f.dataset.alb) }),
  guardar: (e, f) => { const a = S.alb.find((x) => x.id === f.dataset.alb); alternar(a.id, a.g, grupoIds(a.id)); },
  gvarios: () => { alternar('varios', S.gv, grupoIds('varios')); setTimeout(pintar, 300); },
  menu: (e, f, b) => { const r = b.getBoundingClientRect(); menuPista(f.dataset.id, f.dataset.g, r.left, r.bottom + 4); },
  menualb: (e, f, b) => { const r = b.getBoundingClientRect(); menuAlbum(S.alb.find((a) => a.id === f.dataset.alb), r.left, r.bottom + 4); },
  menulista: (e, f, b) => { const i = +b.dataset.i, l = S.listas[i], r = b.getBoundingClientRect(); menu(r.left, r.bottom + 4, [[T('Reproducir'), () => py('tocar', { ids: l.ids })], [T('Cambiar nombre'), () => pedir(T('Cambiar nombre'), [['n', T('Nombre'), l.n]], T('Guardar'), (d) => py('listas', { h: 'nombre', i, n: d.n }))], [T('Borrar lista'), () => pedir(T('¿Borrar «{x}»? Las canciones no se borran.', { x: l.n }), [], T('Borrar'), () => py('listas', { h: 'borrar', i }))]]); },
  nueva: () => pedir(T('Nueva lista'), [['n', T('Nombre'), '']], T('Crear'), (d) => py('listas', { h: 'crear', n: d.n })),
  todos: () => { S.artista = null; pintar(true); },
  colair: (e, f) => py('cola_ir', { i: +f.dataset.i }), colax: (e, f) => py('cola_quitar', { i: +f.dataset.i })
};
document.addEventListener('click', (e) => {
  if (!e.target.closest('#menu')) cerrarMenu();
  const t = e.target.closest('[data-tab],[data-modo],[data-art],[data-a]');
  if (!t) return;
  const d = t.dataset;
  if (d.tab) { S.v = d.tab; S.q = $('#q').value = ''; S.artista = null; pintar(true); }
  else if (d.modo) { S.modo = d.modo; py('modo', { v: d.modo }); pintar(true); }
  else if (d.art) { S.v = 'Álbumes'; S.artista = d.art; S.q = $('#q').value = ''; pintar(true); }
  else A[d.a](e, t.closest('.fila,.car,.c'), t);
});
// ---------- ventana flotante: se arrastra desde cualquier zona libre y se agranda desde los bordes ----------
const borde = (e) => { if (S.comp) return ''; const m = 13, w = innerWidth, h = innerHeight; return (e.clientY < m ? 'n' : e.clientY > h - m ? 's' : '') + (e.clientX < m ? 'w' : e.clientX > w - m ? 'e' : ''); };
let agarre = null;
document.addEventListener('mousedown', (e) => {
  agarre = null;
  if (e.button || !$('#menu').hidden || $('#dlg').open) return;
  const b = borde(e);
  if (b) { e.preventDefault(); py('mover', { b }); return; }
  if (!e.target.closest('button,input,label,.sc,#menu,#dlg,#aviso')) agarre = [e.clientX, e.clientY];
}, true);
document.addEventListener('mousemove', (e) => {
  if (!(e.buttons & 1)) { agarre = null; const b = borde(e); document.documentElement.style.cursor = b ? b + '-resize' : ''; return; }
  if (agarre && Math.hypot(e.clientX - agarre[0], e.clientY - agarre[1]) > 3) { agarre = null; py('mover', {}); }
}, true);
document.addEventListener('contextmenu', (e) => {
  e.preventDefault();
  const f = e.target.closest('.fila[data-id],[data-alb]');
  if (f) f.dataset.id ? menuPista(f.dataset.id, f.dataset.g, e.clientX, e.clientY) : menuAlbum(S.alb.find((a) => a.id === f.dataset.alb), e.clientX, e.clientY);
});
document.addEventListener('error', (e) => { if (e.target.tagName === 'IMG') e.target.remove(); }, true);
let tq;
$('#q').addEventListener('input', (e) => { clearTimeout(tq); tq = setTimeout(() => { S.q = e.target.value; if (S.v === 'Álbumes') S.artista = null; pintar(true); }, 160); });
$('#vol').addEventListener('input', (e) => py('vol', { v: +e.target.value }));
$('#pos').addEventListener('input', (e) => { S.arrastra = true; ponerPos(+e.target.value); });
$('#pos').addEventListener('change', (e) => { py('pos', { s: +e.target.value }); setTimeout(() => { S.arrastra = false; }, 400); });
$('#bandas').addEventListener('input', (e) => { const i = +e.target.dataset.b; S.aj[S.eq][i] = +e.target.value; e.target.closest('label').querySelector('b').textContent = db(+e.target.value); py('eq', { n: S.eq, v: S.aj[S.eq] }); });
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') { cerrarMenu(); return; }
  if (!$('#menu').hidden && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) { e.preventDefault(); const b = [...$('#menu').querySelectorAll('button')]; b[(b.indexOf(document.activeElement) + (e.key === 'ArrowDown' ? 1 : -1) + b.length) % b.length].focus(); return; }
  if (e.target.matches('input:not([type=range])') || $('#dlg').open) return;
  if (e.key === ' ' && !e.target.matches('button')) { e.preventDefault(); py('play'); }
  if (e.ctrlKey && ['+', '=', '-', '0'].includes(e.key)) { e.preventDefault(); py('zoom', { d: e.key === '0' ? 0 : e.key === '-' ? -0.06 : 0.06 }); }
  if (e.ctrlKey && e.key === 'f') { e.preventDefault(); $('#q').focus(); }
  if (e.ctrlKey && e.key === 'ArrowRight') { e.preventDefault(); py('next'); }
  if (e.ctrlKey && e.key === 'ArrowLeft') { e.preventDefault(); py('prev'); }
});
$('#barras').innerHTML = '<i></i>'.repeat(20);
py('lista');
