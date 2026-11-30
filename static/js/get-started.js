/* Posts the Get Started form to the same public inquiry API Staff Financial uses.
   source=getbookkeepers is sent on the payload and in the notes the API stores.
   Hire type is free text in those notes (Temp, Contract, Temp-to-Hire, Direct Hire, Payrolling).
   A successful send fires generate_lead on this site's existing GA4 tag. */
(function () {
  var form = document.getElementById('get-started-form');
  if (!form) return;
  var params = new URLSearchParams(location.search);
  ['role', 'location'].forEach(function (key) {
    var el = form.querySelector('[name="' + (key === 'role' ? 'role_title' : key) + '"]');
    if (el && params.get(key)) el.value = params.get(key);
  });
  var hire = params.get('hire_type');
  if (hire) {
    var sel = form.querySelector('[name="hire_type"]');
    if (sel) Array.prototype.forEach.call(sel.options, function (o) { if (o.value === hire || o.text === hire) sel.value = o.value || o.text; });
  }
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (window.HumanCheck && HumanCheck.blocked(form)) return;
    var btn = form.querySelector('button[type="submit"]');
    var okEl = form.querySelector('.alert-success');
    var errEl = form.querySelector('.form-error');
    var orig = btn ? btn.textContent : '';
    if (errEl) errEl.hidden = true;
    if (btn) { btn.disabled = true; btn.textContent = 'Sending…'; }
    var d = Object.fromEntries(new FormData(form));
    var name = ((d.first_name || '') + ' ' + (d.last_name || '')).trim();
    var notes = [
      'Source: getbookkeepers',
      d.role_title ? 'Role: ' + d.role_title : '',
      d.hire_type ? 'Type: ' + d.hire_type : '',
      d.location ? 'Location: ' + d.location : '',
      d.timeline ? 'Timeline: ' + d.timeline : '',
      d.your_title ? 'Submitter title: ' + d.your_title : '',
      d.phone ? 'Phone: ' + d.phone : '',
      d.notes ? 'Notes: ' + d.notes : ''
    ].filter(Boolean).join('\n');
    fetch('https://100xrecruiting.com/api/public/inquiry', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        employer_name: name,
        employer_email: d.email || '',
        employer_company: d.company || '',
        inquiry_type: 'talent-request',
        source: 'getbookkeepers',
        notes: notes,
        hp_website: d.hp_website || '',
        turnstile_widget: 'getbookkeepers',
        cf_turnstile_response: window.HumanCheck ? HumanCheck.token(form) : ''
      })
    }).then(function (r) { return r.json().catch(function () { return {}; }); })
      .then(function (json) {
        if (window.HumanCheck && HumanCheck.refused(form, json)) {
          if (btn) { btn.disabled = false; btn.textContent = orig; }
          return;
        }
        if (!json.ok) throw new Error(json.error || 'server error');
        form.reset();
        if (okEl) okEl.hidden = false;
        if (btn) btn.textContent = 'Sent';
        if (window.gtag) gtag('event', 'generate_lead', { cta: 'get-started-submit', page: location.pathname, source: 'getbookkeepers' });
      })
      .catch(function () {
        if (btn) { btn.disabled = false; btn.textContent = orig; }
        if (errEl) errEl.hidden = false;
      });
  });
})();
