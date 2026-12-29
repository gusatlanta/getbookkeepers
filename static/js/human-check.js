/* LEAD_MATH_v1: a small sum above the send button. 100X signs the question and checks the answer, which
   travels as cf_turnstile_response. If 100X can't be reached the question stays hidden and 100X decides. */
window.LeadMath = window.LeadMath || function (form) {
  var btn = form.querySelector('button[type="submit"]');
  var row = document.createElement('label');
  var text = document.createElement('span');
  var input = document.createElement('input');
  var token = '';
  row.className = 'math-check';
  row.style.cssText = 'display:none;margin:12px 0;font-weight:600';
  input.type = 'text';
  input.inputMode = 'numeric';
  input.autocomplete = 'off';
  input.style.cssText = 'display:block;margin-top:6px;width:7em;padding:10px;font-size:1rem;border:1px solid #c7ced8;border-radius:6px';
  row.appendChild(text);
  row.appendChild(input);
  btn.parentNode.insertBefore(row, btn);
  function fresh() {
    input.value = '';
    fetch('https://100xrecruiting.com/api/public/math-question', { cache: 'no-store' })
      .then(function (r) { return r.json(); })
      .then(function (q) { token = q.token; text.textContent = q.question; row.style.display = 'block'; })
      .catch(function () {});
  }
  fresh();
  return {
    blank: function () {
      if (token && !input.value.trim()) { input.focus(); return true; }
      return false;
    },
    value: function () { return token ? '~math~' + token + '~' + input.value.trim() : ''; },
    fresh: fresh
  };
};

/* Cloudflare Turnstile box. The site key is this site's own widget, written into the form at build time. */
(function () {
  if (window.HumanCheck) return;
  function siteKey(form) { return (form.getAttribute('data-turnstile-sitekey') || '').trim(); }
  var WAIT_MSG = 'Please complete the "Verify you are human" box above, then send again.';
  var checks = [];

  function render(c) {
    var key = siteKey(c.form);
    if (!key || c.id != null || !window.turnstile) return;
    var narrow = window.matchMedia('(max-width: 400px)').matches;
    c.id = window.turnstile.render(c.box, {
      sitekey: key, theme: 'light', size: narrow ? 'compact' : 'normal', 'response-field': false
    });
  }
  window.__humanCheckReady = function () { checks.forEach(render); };
  function load() {
    if (window.turnstile) { window.__humanCheckReady(); return; }
    if (document.querySelector('script[data-turnstile]')) return;
    var s = document.createElement('script');
    s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit&onload=__humanCheckReady';
    s.async = true;
    s.defer = true;
    s.setAttribute('data-turnstile', '1');
    document.head.appendChild(s);
  }
  function attach(form) {
    if (!siteKey(form) || form.querySelector('.human-check')) return;
    var box = document.createElement('div');
    box.className = 'human-check';
    var msg = document.createElement('p');
    msg.className = 'human-check-msg';
    msg.hidden = true;
    var btn = form.querySelector('button[type="submit"]');
    if (btn) form.insertBefore(msg, btn), form.insertBefore(box, msg);
    else form.appendChild(box), form.appendChild(msg);
    if (!form.querySelector('[name="hp_website"]')) {
      var hp = document.createElement('input');
      hp.className = 'hp'; hp.type = 'text'; hp.name = 'hp_website'; hp.tabIndex = -1; hp.autocomplete = 'off';
      form.appendChild(hp);
    }
    var c = { form: form, box: box, msg: msg, id: null, sum: null };
    if (btn) c.sum = window.LeadMath(form);
    if (c.sum) form.insertBefore(btn.previousSibling, msg.previousSibling);   // the sum sits above the box
    checks.push(c);
    if (window.turnstile) render(c);
  }
  function box(c) {
    try { return (c && c.id != null && window.turnstile && window.turnstile.getResponse(c.id)) || ''; }
    catch (e) { return ''; }
  }
  function token(form) {
    var c = checks.filter(function (x) { return x.form === form; })[0];
    var t = box(c);
    return t && c.sum ? t + c.sum.value() : t;
  }
  function blocked(form) {
    var c = checks.filter(function (x) { return x.form === form; })[0];
    if (c && c.sum && c.sum.blank()) { c.msg.hidden = false; c.msg.textContent = 'Please answer the math question, then send again.'; return true; }
    if (!c || !window.turnstile || c.id == null) return false;
    if (token(form)) { c.msg.hidden = true; return false; }
    c.msg.hidden = false;
    c.msg.textContent = WAIT_MSG;
    return true;
  }
  function refused(form, json) {
    var c = checks.filter(function (x) { return x.form === form; })[0];
    try { if (c && c.id != null && window.turnstile) window.turnstile.reset(c.id); } catch (e) {}
    if (c && c.sum) c.sum.fresh();
    if (json && json.error === 'human_check') {
      if (c) { c.msg.hidden = false; c.msg.textContent = (json.message || WAIT_MSG); }
      return true;
    }
    return false;
  }
  window.HumanCheck = { attach: attach, token: token, blocked: blocked, refused: refused };
  function boot() {
    document.querySelectorAll('form[data-human-check]').forEach(attach);
    load();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
