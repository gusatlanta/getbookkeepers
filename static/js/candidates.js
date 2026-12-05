/* Results for /candidates/?title=...
   The search URL is window.GB_CANDIDATE_SEARCH_URL, set from one value in build.py. */
(function () {
  var root = document.getElementById('talentApp');
  if (!root || !window.fetch) return;
  var API = window.GB_CANDIDATE_SEARCH_URL || root.getAttribute('data-search-url');
  var KEEP = /bookkeep|accounts payable|accounts receivable|\bpayroll\b|\bbilling\b|staff accountant|full[\s-]?charge|accounting clerk/i;
  var DROP = /office manager|\bassistant\b|\basst\b|\bowner\b|\bfounder\b|director of finance|financial analyst|\bcontroller\b|\bcfo\b|operations manager|\bvirtual\b|\bcoach\b|\bserver\b|\bVA\b/i;
  var SKILL_OK = /bookkeep|account|payroll|reconcil|audit|\btax\b|invoice|payable|receivable|ledger|billing|quickbooks|\bqbo\b|excel|\bword\b|outlook|powerpoint|\boffice\b|sheets|\bsap\b|oracle|netsuite|dynamics|xero|freshbooks|\bsage\b|peachtree|\badp\b|paychex|gusto|intacct|software|spreadsheet|\bgaap\b|\berp\b|microsoft/i;
  var YEAR_LABEL = { '0-2': 'Less than 3 years', '3-5': '3 to 5 years', '6-10': '6 to 10 years', '11-15': '11 to 15 years', '16+': '16 or more years' };
  var EDU_LABEL = { certification: 'Certification', 'not-listed': 'Not listed' };
  var titleQ = (new URLSearchParams(location.search).get('title') || 'Bookkeeper').trim();
  var applied = { location: {}, skills: {}, edu: {}, years: {} };
  var POOL_MAX = 24;
  var pool = [];
  var byId = {};
  var countEl = document.getElementById('talentCount');
  var grid = document.getElementById('talentGrid');
  var emptyEl = document.getElementById('talentEmpty');

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function cleanTitle(t) { return String(t || '').replace(/^[^A-Za-z0-9]+/, '').trim(); }
  function usable(c) {
    var t = cleanTitle(c.title);
    return c.resume_url && /^https:\/\/100xrecruiting\.com\//.test(c.resume_url) && t && t.length <= 48 &&
      !/\s(at|@)\s|@/i.test(t) && KEEP.test(t) && !DROP.test(t);
  }
  function yearKey(v) {
    var n = Number(v);
    if (!isFinite(n) || n < 0) return '';
    if (n < 3) return '0-2';
    if (n <= 5) return '3-5';
    if (n <= 10) return '6-10';
    if (n <= 15) return '11-15';
    return '16+';
  }
  function eduKey(c) {
    var blob = (c.skills || []).concat(c.systems || []).join(' ');
    if (/\bcpa\b|certif/i.test(blob)) return 'certification';
    return 'not-listed';
  }
  function cityOf(c) {
    var parts = String(c.location || '').split(',').map(function (p) { return p.trim(); }).filter(Boolean);
    if (!parts.length) return '';
    var city = parts[0].replace(/\b[a-z]/g, function (x) { return x.toUpperCase(); });
    return parts[1] && /^[a-z]{2}$/i.test(parts[1]) ? city + ', ' + parts[1].toUpperCase() : city;
  }
  function skillsOf(c) {
    var out = [];
    (c.skills || []).concat(c.systems || []).forEach(function (s) {
      s = String(s || '').trim();
      if (out.length < 4 && s && s.length <= 28 && SKILL_OK.test(s) && !/[$]|rate|per hour|\bfee\b/i.test(s) && out.indexOf(s) < 0) out.push(s);
    });
    return out;
  }
  function sleep(ms) { return new Promise(function (resolve) { setTimeout(resolve, ms); }); }
  function fetchJson(url, attempt) {
    return fetch(url).then(function (r) {
      if (!r.ok) {
        var err = new Error('search failed');
        err.status = r.status;
        throw err;
      }
      return r.json();
    }).catch(function (err) {
      if ((attempt || 0) < 2) return sleep(400 * Math.pow(2, attempt || 0)).then(function () { return fetchJson(url, (attempt || 0) + 1); });
      throw err;
    });
  }
  function fetchWarm(url, started) {
    if (!started) started = Date.now();
    countEl.textContent = 'Loading candidates\u2026';
    if (busyEl) busyEl.hidden = true;
    emptyEl.hidden = true;
    return fetchJson(url).then(function (j) {
      if (j && j.warming && !(j.results && j.results.length)) {
        if (Date.now() - started >= 60000) {
          var warm = new Error('warming');
          throw warm;
        }
        return sleep(3000).then(function () { return fetchWarm(url, started); });
      }
      return j;
    });
  }
  function fetchPages(q) {
    var rows = [];
    function one(n) {
      var p = new URLSearchParams({ q: q, keywords: q, page: String(n), metro: 'atlanta', af: '1' });
      return fetchWarm(API + '?' + p).then(function (j) {
        (j.results || []).forEach(function (c) { if (usable(c)) rows.push(c); });
        if (rows.length < POOL_MAX && n < (j.pages || 1) && n < 4 && (j.results || []).length) return one(n + 1);
      }).catch(function (err) {
        if (rows.length) return;
        throw err;
      });
    }
    return one(1).then(function () { return rows; });
  }
  function tally(list, keyFn) {
    var map = {};
    list.forEach(function (c) {
      var key = keyFn(c);
      var keys = Array.isArray(key) ? key : [key];
      keys.forEach(function (k) { if (k) map[k] = (map[k] || 0) + 1; });
    });
    return map;
  }
  function activeCount() {
    return ['location', 'skills', 'edu', 'years'].reduce(function (n, k) { return n + Object.keys(applied[k]).length; }, 0);
  }
  function fill(name, map, labels) {
    var panel = document.getElementById('panel-' + name);
    var keys = Object.keys(map).sort(function (a, b) { return map[b] - map[a] || a.localeCompare(b); });
    panel.innerHTML = keys.map(function (k) {
      var label = (labels && labels[k]) || k;
      return '<label><input type="checkbox" data-facet="' + name + '" value="' + esc(k) + '"' +
        (applied[name][k] ? ' checked' : '') + '> ' + esc(label) + ' <span class="facet-count">' + map[k] + '</span></label>';
    }).join('') || '<p class="facet-empty">None in this set <span class="facet-count">0</span></p>';
    var badge = document.querySelector('[data-count="' + name + '"]');
    if (badge) badge.textContent = String(Object.keys(applied[name]).length || keys.length);
  }
  function renderFilters() {
    fill('location', tally(pool, cityOf));
    var skills = {};
    pool.forEach(function (c) { skillsOf(c).forEach(function (s) { skills[s] = (skills[s] || 0) + 1; }); });
    fill('skills', skills);
    fill('edu', tally(pool, eduKey), EDU_LABEL);
    fill('years', tally(pool, function (c) { return yearKey(c.years); }), YEAR_LABEL);
    var clear = document.querySelector('[data-count="clear"]');
    if (clear) clear.textContent = String(activeCount());
  }
  function passes(c) {
    var loc = cityOf(c);
    if (Object.keys(applied.location).length && !applied.location[loc]) return false;
    if (Object.keys(applied.skills).length) {
      var have = {};
      skillsOf(c).forEach(function (s) { have[s] = 1; });
      if (!Object.keys(applied.skills).some(function (s) { return have[s]; })) return false;
    }
    if (Object.keys(applied.edu).length && !applied.edu[eduKey(c)]) return false;
    if (Object.keys(applied.years).length && !applied.years[yearKey(c.years)]) return false;
    return true;
  }
  function card(c) {
    var title = esc(cleanTitle(c.title));
    var where = esc(cityOf(c));
    var years = Number(c.years) > 0 ? esc(c.years + ' years of experience') : '';
    var chips = skillsOf(c).map(function (s) { return '<span class="chip">' + esc(s) + '</span>'; }).join('');
    return '<article class="talent-card"><img class="card-logo" src="/images/logo.svg" alt="" width="210" height="28">' +
      '<h3>' + title + '</h3>' +
      (where ? '<p class="talent-where">' + where + '</p>' : '') +
      (years ? '<p class="talent-years">' + years + '</p>' : '') +
      (chips ? '<p class="chips">' + chips + '</p>' : '') +
      '<button type="button" class="btn-go talent-request" data-request="' + esc(c.id) + '">Request r\u00e9sum\u00e9</button></article>';
  }
  var busyEl = document.getElementById('talentBusy');
  function showBusy() {
    pool = [];
    grid.innerHTML = '';
    emptyEl.hidden = true;
    emptyEl.textContent = '';
    countEl.textContent = '';
    if (busyEl) busyEl.hidden = false;
  }
  function paint() {
    if (busyEl) busyEl.hidden = true;
    renderFilters();
    var rows = pool.filter(passes);
    countEl.textContent = rows.length + (rows.length === 1 ? ' candidate' : ' candidates') + ' for ' + titleQ;
    var shown = rows.slice(0, 12);
    grid.innerHTML = shown.map(card).join('');
    emptyEl.hidden = rows.length > 0;
    emptyEl.textContent = rows.length ? '' : 'No candidates matched that search.';
  }
  document.getElementById('talentFilters').addEventListener('click', function (e) {
    var open = e.target.closest('[data-filter]');
    if (open) {
      var name = open.getAttribute('data-filter');
      var panel = document.getElementById('panel-' + name);
      var show = panel.hidden;
      root.querySelectorAll('.talent-panel').forEach(function (p) { p.hidden = true; });
      root.querySelectorAll('.talent-pill').forEach(function (b) { b.setAttribute('aria-expanded', 'false'); });
      panel.hidden = !show;
      open.setAttribute('aria-expanded', show ? 'true' : 'false');
      return;
    }
    if (e.target.id === 'clearFilters' || e.target.closest('#clearFilters')) {
      applied = { location: {}, skills: {}, edu: {}, years: {} };
      paint();
    }
  });
  document.getElementById('talentFilters').addEventListener('change', function (e) {
    var box = e.target;
    if (!box.getAttribute || !box.getAttribute('data-facet')) return;
    var facet = box.getAttribute('data-facet');
    if (box.checked) applied[facet][box.value] = 1;
    else delete applied[facet][box.value];
    paint();
  });
  function run() {
    if (busyEl) busyEl.hidden = true;
    emptyEl.hidden = true;
    grid.innerHTML = '';
    countEl.textContent = 'Loading candidates\u2026';
    fetchPages(titleQ).then(function (rows) {
      var seen = {}, uniq = [];
      rows.forEach(function (c) { if (!seen[c.id]) { seen[c.id] = 1; uniq.push(c); } });
      if (!uniq.length) { pool = []; paint(); return; }
      pool = uniq.slice(0, POOL_MAX);
      byId = {};
      pool.forEach(function (c) { byId[c.id] = c; });
      paint();
    }).catch(function () { showBusy(); });
  }

  /* Request résumé: candidate on the left, a short two-column form on the right.
     Same public inquiry API and fields Staff Financial uses (candidate_inquiry on 100X). Only adds an inquiry. */
  var INQUIRY_API = 'https://100xrecruiting.com/api/public/inquiry';
  var dlg = document.getElementById('requestDialog');
  var rform = document.getElementById('requestForm');
  var active = null;
  function openRequest(c) {
    if (!dlg || !c) return;
    active = c;
    var chips = skillsOf(c).map(function (s) { return '<span class="chip">' + esc(s) + '</span>'; }).join('');
    var years = Number(c.years) > 0 ? '<p class="talent-years">' + esc(c.years + ' years of experience') + '</p>' : '';
    var where = cityOf(c) ? '<p class="talent-where">' + esc(cityOf(c)) + '</p>' : '';
    document.getElementById('requestCandidate').innerHTML =
      '<img class="card-logo" src="/images/logo.svg" alt="" width="210" height="28">' +
      '<h3>' + esc(cleanTitle(c.title)) + '</h3>' + where + years + (chips ? '<p class="chips">' + chips + '</p>' : '') +
      '<p class="request-note">Names, contact details, employers, and schools stay private until you ask.</p>';
    if (rform) {
      rform.reset();
      rform.hidden = false;
      var ok = document.getElementById('requestSent'); if (ok) ok.hidden = true;
      var er = document.getElementById('requestError'); if (er) er.hidden = true;
      var btn = rform.querySelector('button[type="submit"]'); if (btn) { btn.disabled = false; btn.textContent = 'Submit'; }
      if (window.HumanCheck) HumanCheck.attach(rform);
    }
    dlg.hidden = false;
    document.body.style.overflow = 'hidden';
    var first = rform && rform.querySelector('input[name="name"]'); if (first) first.focus();
  }
  function closeRequest() {
    if (!dlg || dlg.hidden) return;
    dlg.hidden = true;
    document.body.style.overflow = '';
    active = null;
  }
  grid.addEventListener('click', function (e) {
    var b = e.target.closest('[data-request]');
    if (b) openRequest(byId[b.getAttribute('data-request')]);
  });
  if (dlg) {
    dlg.addEventListener('click', function (e) { if (e.target === dlg || e.target.closest('[data-close-request]')) closeRequest(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeRequest(); });
  }
  if (rform) rform.addEventListener('submit', function (e) {
    e.preventDefault();
    if (!active) return;
    if (window.HumanCheck && HumanCheck.blocked(rform)) return;
    var btn = rform.querySelector('button[type="submit"]');
    var errEl = document.getElementById('requestError');
    var d = Object.fromEntries(new FormData(rform));
    if (!d.name || !d.email || !d.company || String(d.email).indexOf('@') < 0) {
      if (errEl) { errEl.textContent = 'Please add your name, company, and a work email.'; errEl.hidden = false; }
      return;
    }
    if (errEl) errEl.hidden = true;
    if (btn) { btn.disabled = true; btn.textContent = 'Sending\u2026'; }
    var need = (d.need || '').trim();
    var notes = 'Request résumé. Source: getbookkeepers\nCandidate: ' + cleanTitle(active.title) + (cityOf(active) ? ', ' + cityOf(active) : '') +
      '\nCandidate id: ' + active.id + (d.phone ? '\nPhone: ' + d.phone : '') + (need ? '\nNeeds: ' + need : '');
    fetch(INQUIRY_API, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        candidate_id: active.id,
        name: d.name, employer_name: d.name,
        employer_company: d.company,
        employer_email: d.email, email: d.email,
        phone: d.phone || '',
        notes: notes, message: notes,
        inquiry_type: 'candidate_inquiry',
        source: 'getbookkeepers',
        turnstile_widget: 'getbookkeepers',
        hp_website: d.hp_website || '',
        cf_turnstile_response: window.HumanCheck ? HumanCheck.token(rform) : ''
      })
    }).then(function (r) { return r.json().catch(function () { return {}; }); })
      .then(function (json) {
        if (window.HumanCheck && HumanCheck.refused(rform, json)) { if (btn) { btn.disabled = false; btn.textContent = 'Submit'; } return; }
        if (!json.ok) throw new Error(json.error || 'server error');
        rform.hidden = true;
        var ok = document.getElementById('requestSent'); if (ok) ok.hidden = false;
        if (window.gtag) gtag('event', 'generate_lead', { cta: 'request-resume', page: location.pathname, source: 'getbookkeepers' });
      })
      .catch(function () {
        if (btn) { btn.disabled = false; btn.textContent = 'Submit'; }
        if (errEl) { errEl.textContent = 'The request did not send. Call 404-250-0790 or 678-777-5627.'; errEl.hidden = false; }
      });
  });
  var again = document.getElementById('tryAgain');
  if (again) again.addEventListener('click', run);
  run();
})();
