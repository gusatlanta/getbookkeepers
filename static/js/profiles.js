/* Blinded candidate profile carousel.
   Source: the public candidate search feed that https://www.stafffinancial.com/temps.html uses
   (100xrecruiting.com/api/public/candidates/search, metro Atlanta). Profiles are blinded at the source:
   no names or contact details. Each card opens that candidate's blinded resume. Nothing is invented here;
   if the feed fails or returns fewer than 3 profiles, the section stays hidden.
   Home (data-focus="bookkeepers") applies the display filter in candidate-focus.js. Other pages
   keep the role queries from their own data-queries attribute. */
(function () {
  var API = 'https://100xrecruiting.com/api/public/candidates/search';
  var MAX = 14;
  var section = document.querySelector('.profiles');
  if (!section || !window.fetch) return;
  var track = section.querySelector('.profiles-track');
  var queries = (section.getAttribute('data-queries') || '').split('|').filter(Boolean);

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function cleanTitle(t) { return String(t || '').replace(/^[^A-Za-z0-9]+/, '').trim(); }
  function cleanLoc(l) {
    return String(l || '').split(',').map(function (part) {
      part = part.trim();
      if (/^[a-z]{2}$/i.test(part)) return part.toUpperCase();
      return part.replace(/\b[a-z]/g, function (c) { return c.toUpperCase(); });
    }).join(', ');
  }
  function focused() { return section.getAttribute('data-focus') === 'bookkeepers'; }
  function usable(c) {
    var t = cleanTitle(c.title);
    var ok = c.resume_url && /^https:\/\/100xrecruiting\.com\//.test(c.resume_url) && t && t.length <= 60 &&
      !/\s(at|@)\s|@/i.test(t);
    if (!ok) return false;
    if (!focused()) return true;
    return !!(window.gbFocus && window.gbFocus.passesTitle(c));
  }
  function card(c) {
    var chips = [];
    (c.systems || []).concat(c.skills || []).forEach(function (s) {
      if (chips.length < 4 && chips.indexOf(s) < 0 && String(s).length <= 28) chips.push(s);
    });
    var years = Number(c.years) > 0 ? c.years + ' yrs experience' : '';
    var meta = [cleanLoc(c.location), years].filter(Boolean).map(esc).join(' &middot; ');
    return '<a class="profile" href="' + esc(c.resume_url) + '" target="_blank" rel="noopener nofollow">' +
      '<span class="profile-kicker">Blinded profile</span>' +
      '<strong class="profile-title">' + esc(cleanTitle(c.title)) + '</strong>' +
      (meta ? '<span class="profile-meta">' + meta + '</span>' : '') +
      (chips.length ? '<span class="chips">' + chips.map(function (s) { return '<span class="chip">' + esc(s) + '</span>'; }).join('') + '</span>' : '') +
      '<span class="profile-cta">View blinded resume &rarr;</span></a>';
  }
  var FIRST = 18;
  function candidateWord(n) { return n === 1 ? 'candidate' : 'candidates'; }
  function mountMore(all, first) {
    var bar = document.createElement('div');
    bar.className = 'profiles-more';
    var count = document.createElement('p');
    count.className = 'profiles-count';
    count.setAttribute('aria-live', 'polite');
    function write(visible) {
      count.textContent = visible < all.length
        ? 'Showing ' + visible + ' of ' + all.length + ' ' + candidateWord(all.length)
        : all.length + ' ' + candidateWord(all.length);
    }
    write(first);
    bar.appendChild(count);
    if (all.length > first) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'show-more';
      btn.textContent = 'Show more';
      btn.addEventListener('click', function () {
        track.innerHTML = all.map(card).join('');
        write(all.length);
        btn.remove();
      });
      bar.appendChild(btn);
    }
    track.insertAdjacentElement('afterend', bar);
  }
  function one(q, page) {
    var p = new URLSearchParams({ q: q, keywords: q, page: page, metro: 'atlanta', af: '1' });
    return fetch(API + '?' + p.toString()).then(function (r) { return r.ok ? r.json() : { results: [] }; })
      .then(function (j) { if (j.warming) warming = true; return j; })
      .catch(function () { return { results: [] }; });
  }
  function get(q) {
    if (focused() && window.gbFocus) return window.gbFocus.fetchAll(q).then(function (rows) { return (rows || []).filter(usable); });
    return one(q, 1).then(function (j) { return (j.results || []).filter(usable); });
  }
  var warming = false, tries = 0;
  function load() {
  tries++;
  var cap = focused() ? 100000 : MAX;
  Promise.all(queries.map(get)).then(function (lists) {
    var seen = {}, out = [], i = 0, more = true;
    while (out.length < cap && more) {           /* round-robin across role queries */
      more = false;
      lists.forEach(function (list) {
        var c = list[i];
        if (c) { more = true; if (!seen[c.id] && out.length < cap) { seen[c.id] = 1; out.push(c); } }
      });
      i++;
    }
    var ready = focused() && window.gbFocus ? window.gbFocus.keep(out) : Promise.resolve(out);
    ready.then(function (kept) {
    if (section.dataset.gbReady) return;
    if (focused() && window.gbFocus && window.gbFocus.wasWarming()) warming = true;
    var shown = focused() ? (kept || []) : (kept || []).slice(0, MAX);
    if (shown.length < 3) {               /* the feed answers "warming" while its cache fills; try again shortly */
      if (warming && tries < 4) { warming = false; setTimeout(load, 5000); }
      return;
    }
    section.dataset.gbReady = '1';
    var first = focused() ? Math.min(shown.length, FIRST) : shown.length;
    track.innerHTML = shown.slice(0, first).map(card).join('');
    if (focused()) mountMore(shown, first);
    section.hidden = false;
    var step = function () { return Math.max(260, track.clientWidth * 0.8); };
    section.querySelectorAll('.pbtn').forEach(function (b) {
      b.addEventListener('click', function () { track.scrollBy({ left: step() * Number(b.getAttribute('data-dir')), behavior: 'smooth' }); });
    });
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      var paused = false;
      ['mouseenter', 'focusin', 'touchstart'].forEach(function (e) { track.addEventListener(e, function () { paused = true; }, { passive: true }); });
      ['mouseleave', 'focusout'].forEach(function (e) { track.addEventListener(e, function () { paused = false; }); });
      setInterval(function () {
        if (paused || document.hidden) return;
        var end = track.scrollLeft + track.clientWidth >= track.scrollWidth - 4;
        track.scrollTo({ left: end ? 0 : track.scrollLeft + 280, behavior: 'smooth' });
      }, 3500);
    }
    });
  });
  }
  load();
})();
