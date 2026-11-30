/* Auto-scrolling strip of real bookkeeping and accounting profiles.
   Source: the same public candidate feed as the carousel (100xrecruiting.com/api/public/candidates/search,
   metro Atlanta), which stafffinancial.com/temps.html also uses. No names or contact details; each item opens
   that candidate's resume. Only bookkeeping and accounting titles are shown. If fewer than 3 profiles
   load, the strip stays hidden. Pauses on hover or focus; no motion under prefers-reduced-motion. */
(function () {
  var API = window.GB_CANDIDATE_SEARCH_URL || 'https://100xrecruiting.com/api/public/candidates/search';
  var MAX = 24;
  var EXCLUDE = /office manager|assistant|asst|owner|founder|co-owner|server|virtual|coach|operations manager|\bVA\b/i;
  var strip = document.querySelector('.ticker');
  if (!strip || !window.fetch) return;
  var rail = strip.querySelector('.ticker-rail');
  var queries = (strip.getAttribute('data-queries') || '').split('|').filter(Boolean);

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function cleanTitle(t) { return String(t || '').replace(/^[^A-Za-z0-9]+/, '').trim(); }
  function city(l) {
    var parts = String(l || '').split(',').map(function (p) { return p.trim(); }).filter(Boolean);
    if (!parts.length) return '';
    var c = parts[0].replace(/\b[a-z]/g, function (x) { return x.toUpperCase(); });
    return parts[1] && /^[a-z]{2}$/i.test(parts[1]) ? c + ', ' + parts[1].toUpperCase() : c;
  }
  function linkOk(url) {
    return fetch(url, { redirect: 'follow' }).then(function (r) {
      if (!r.ok || /\/login(?:\?|$)/.test(r.url)) return false;
      return r.text().then(function (t) { return t.toLowerCase().indexOf('profile not found') < 0; });
    }).catch(function () { return false; });
  }
  function usable(c) {
    var t = cleanTitle(c.title);
    return c.resume_url && /^https:\/\/100xrecruiting\.com\//.test(c.resume_url) && t && t.length <= 48 &&
      !/\s(at|@)\s|@/i.test(t) && /bookkeep/i.test(t) && !EXCLUDE.test(t);
  }
  function item(c, hide) {
    var bits = [city(c.location), Number(c.years) > 0 ? c.years + ' yrs' : ''].filter(Boolean).map(esc).join(' &middot; ');
    return '<a class="tick" href="' + esc(c.resume_url) + '" target="_blank" rel="noopener nofollow"' +
      (hide ? ' tabindex="-1" aria-hidden="true"' : '') + '><span class="tick-dot" aria-hidden="true"></span>' +
      '<strong>' + esc(cleanTitle(c.title)) + '</strong>' + (bits ? '<span>' + bits + '</span>' : '') + '</a>';
  }
  function get(q) {
    var p = new URLSearchParams({ q: q, keywords: q, page: 1, metro: 'atlanta', af: '1' });
    return fetch(API + '?' + p.toString()).then(function (r) { return r.ok ? r.json() : { results: [] }; })
      .then(function (j) { if (j.warming) warming = true; return (j.results || []).filter(usable); })
      .catch(function () { return []; });
  }
  var warming = false, tries = 0;
  function load() {
  tries++;
  Promise.all(queries.map(get)).then(function (lists) {
    var seen = {}, out = [], i = 0, more = true;
    while (out.length < MAX && more) {
      more = false;
      lists.forEach(function (list) {
        var c = list[i];
        if (c) { more = true; if (!seen[c.id] && out.length < MAX) { seen[c.id] = 1; out.push(c); } }
      });
      i++;
    }
    function show(kept) {
    if (kept.length < 3) {               /* keep the build snapshot when a refresh comes back short */
      if (rail.querySelector('.tick')) return;
      if (warming && tries < 4) { warming = false; setTimeout(load, 5000); }
      return;
    }
    var once = kept.map(function (c) { return item(c, false); }).join('');
    var copy = kept.map(function (c) { return item(c, true); }).join('');
    rail.innerHTML = '<div class="ticker-set">' + once + '</div><div class="ticker-set" aria-hidden="true">' + copy + '</div>';
    rail.style.setProperty('--ticker-time', Math.max(40, kept.length * 5) + 's');
    strip.hidden = false;
    }
    if (out.length < 3) { show(out); return; }
    Promise.all(out.map(function (c) {
      return linkOk(c.resume_url).then(function (ok) { return ok ? c : null; });
    })).then(function (checked) { show(checked.filter(Boolean)); });
  });
  }
  load();
})();
