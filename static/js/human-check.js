/* Cloudflare Turnstile box for the Get Started form.
   Same public site key the Staff Financial form uses. www.getbookkeepers.com has to be on that
   key's hostname list or the box shows error 110200 and the inquiry API answers human_check.
   If the box cannot load, the form still tries to send and the API decides. */
(function () {
  if (window.HumanCheck) return;
  var SITE_KEY = '0x4AAAAAAFVLCgI7uu3nWXEb';
  var WAIT_MSG = 'Please complete the "Verify you are human" box above, then send again.';
  var checks = [];

  function render(c) {
    if (c.id != null || !window.turnstile) return;
    var narrow = window.matchMedia('(max-width: 400px)').matches;
    c.id = window.turnstile.render(c.box, {
      sitekey: SITE_KEY, theme: 'light', size: narrow ? 'compact' : 'normal', 'response-field': false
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
    if (form.querySelector('.human-check')) return;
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
    var c = { form: form, box: box, msg: msg, id: null };
    checks.push(c);
    if (window.turnstile) render(c);
  }
  function token(form) {
    var c = checks.filter(function (x) { return x.form === form; })[0];
    try { return (c && c.id != null && window.turnstile && window.turnstile.getResponse(c.id)) || ''; }
    catch (e) { return ''; }
  }
  function blocked(form) {
    var c = checks.filter(function (x) { return x.form === form; })[0];
    if (!c || !window.turnstile || c.id == null) return false;
    if (token(form)) { c.msg.hidden = true; return false; }
    c.msg.hidden = false;
    c.msg.textContent = WAIT_MSG;
    return true;
  }
  function refused(form, json) {
    var c = checks.filter(function (x) { return x.form === form; })[0];
    try { if (c && c.id != null && window.turnstile) window.turnstile.reset(c.id); } catch (e) {}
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
