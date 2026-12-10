// The result travels in the link's #fragment, which browsers never send to the server: this page
// only reads it and draws it. Text goes in with textContent, never as HTML.
(function () {
  'use strict';
  function decode(s) {
    try {
      var b64 = s.replace(/-/g, '+').replace(/_/g, '/');
      while (b64.length % 4) b64 += '=';
      var bytes = atob(b64);
      var arr = new Uint8Array(bytes.length);
      for (var i = 0; i < bytes.length; i++) arr[i] = bytes.charCodeAt(i);
      return JSON.parse(new TextDecoder().decode(arr));
    } catch (e) { return null; }
  }
  function text(id, v) {
    var el = document.getElementById(id);
    if (typeof v === 'string' && v.length < 600) el.textContent = v; else el.hidden = true;
  }
  var r = decode(location.hash.slice(1));
  if (!r || r.v !== 1 || typeof r.h !== 'string') {
    document.getElementById('missing').hidden = false;
    ['place', 'title', 'headline', 'rank', 'sentence', 'credit', 'grid'].forEach(function (id) { document.getElementById(id).hidden = true; });
    return;
  }
  if (typeof r.l === 'string' && /^(en|ms|id)$/.test(r.l)) document.documentElement.lang = r.l;
  text('place', r.m); text('title', r.t); text('headline', r.h); text('rank', r.r); text('sentence', r.s); text('credit', r.c);
  document.title = (typeof r.t === 'string' ? r.t + ' · ' : '') + 'Hall of Ranks';
  // [total, filled, you]: 100 figures filled from the bottom row up, "you" the next one; or a share.
  var g = r.g;
  if (Array.isArray(g) && g[0] === 100 && g[1] >= 0 && g[1] <= 100) {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 100 100');
    for (var i = 0; i < 100; i++) {
      var row = 9 - Math.floor(i / 10), col = i % 10;
      var c = document.createElementNS(ns, 'circle');
      c.setAttribute('cx', String(col * 10 + 5)); c.setAttribute('cy', String(row * 10 + 5)); c.setAttribute('r', '3.6');
      c.setAttribute('class', i < g[1] ? 'm' : (g[2] === true && i === g[1] ? 'y' : 'f'));
      svg.appendChild(c);
    }
    document.getElementById('grid').appendChild(svg);
  } else {
    document.getElementById('grid').hidden = true;
  }
})();
