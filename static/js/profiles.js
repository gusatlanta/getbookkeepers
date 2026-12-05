/* Candidate profile carousel.
   Source: the public candidate search feed that https://www.stafffinancial.com/temps.html uses
   (100xrecruiting.com/api/public/candidates/search, metro Atlanta). Profiles leave off names at the source:
   no names or contact details. Each card opens that candidate's resume. Nothing is invented here;
   if the feed fails or returns fewer than 3 profiles, the section stays hidden. */
(function () {
  var API = window.GB_CANDIDATE_SEARCH_URL || 'https://100xrecruiting.com/api/public/candidates/search';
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
  var EXCLUDE = /office manager|assistant|asst|owner|founder|co-owner|server|virtual|coach|operations manager|\bVA\b/i;
  var must = section.getAttribute('data-title-must');
  var mustRe = must ? new RegExp(must, 'i') : null;
  function cityOf(l) { return String(l || '').split(',')[0].trim().toLowerCase(); }
  function inCities(c) {
    var raw = section.getAttribute('data-cities');
    if (!raw) return true;
    return raw.split('|').indexOf(cityOf(c.location)) >= 0;
  }
  var SKILL_OK = /bookkeep|account|payroll|reconcil|audit|\btax\b|invoice|payable|receivable|ledger|billing|quickbooks|\bqbo\b|excel|\bword\b|outlook|powerpoint|\boffice\b|sheets|\bsap\b|oracle|netsuite|dynamics|xero|freshbooks|\bsage\b|peachtree|\badp\b|paychex|gusto|intacct|blackline|workday|expensify|concur|yardi|appfolio|buildium|\bsql\b|software|spreadsheet|\bgaap\b|journal|general ledger|\bgl\b|\bap\b|\bar\b|fixed asset|bank rec|\berp\b|microsoft/i;
  function skillOk(s) {
    s = String(s || '');
    return s.length <= 28 && !/[$]|rate|per hour|\bfee\b/i.test(s) && SKILL_OK.test(s);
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
      !/\s(at|@)\s|@/i.test(t) && /bookkeep/i.test(t) && !EXCLUDE.test(t) && (!mustRe || mustRe.test(t)) && inCities(c);
  }
  function card(c) {
    var chips = [];
    (c.systems || []).concat(c.skills || []).forEach(function (s) {
      if (chips.length < 4 && chips.indexOf(s) < 0 && String(s).length <= 28 && skillOk(s)) chips.push(s);
    });
    var years = Number(c.years) > 0 ? c.years + ' yrs experience' : '';
    var meta = [cleanLoc(c.location), years].filter(Boolean).map(esc).join(' &middot; ');
    return '<a class="profile" href="' + esc(c.resume_url) + '" target="_blank" rel="noopener nofollow">' +
      '<img class="card-logo" src="/images/logo.svg" alt="" width="210" height="28">' +
      '<span class="profile-kicker">Profile</span>' +
      '<strong class="profile-title">' + esc(cleanTitle(c.title)) + '</strong>' +
      (meta ? '<span class="profile-meta">' + meta + '</span>' : '') +
      (chips.length ? '<span class="chips">' + chips.map(function (s) { return '<span class="chip">' + esc(s) + '</span>'; }).join('') + '</span>' : '') +
      '<span class="profile-cta">View resume &rarr;</span></a>';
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
    while (out.length < MAX && more) {           /* round-robin across role queries */
      more = false;
      lists.forEach(function (list) {
        var c = list[i];
        if (c) { more = true; if (!seen[c.id] && out.length < MAX) { seen[c.id] = 1; out.push(c); } }
      });
      i++;
    }
    function show(kept) {
    if (kept.length < 3) {               /* keep the build snapshot when a refresh comes back short */
      if (track.querySelector('.profile')) return;
      if (warming && tries < 4) { warming = false; setTimeout(load, 5000); }
      return;
    }
    track.innerHTML = kept.map(card).join('');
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
    }
    if (out.length < 3) { show(out); return; }
    Promise.all(out.map(function (c) {
      return linkOk(c.resume_url).then(function (ok) { return ok ? c : null; });
    })).then(function (checked) { show(checked.filter(Boolean)); });
  });
  }
  load();
})();
