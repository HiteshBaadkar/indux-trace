'use strict';
/* Indux Pipeline operator console. Served by serve.py at /console/, inlined into the page (allowed by its hash).
   Every value from the server is escaped (esc) before it reaches innerHTML; only http(s) URLs become links.
   Every POST carries the session's CSRF token (meta csrf-token) in X-CSRF-Token. */
(() => {
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
const CSRF = ($('meta[name="csrf-token"]') || {}).content || '';
const MODE = ($('meta[name="console-mode"]') || {}).content || '';
const STATUSES = ['New', 'Contacted', 'Meeting', 'Won', 'Not a fit'];
const NAME_RE = /^[A-Za-z0-9][A-Za-z0-9 ._-]{0,39}$/;
const okUrl = u => { try { const x = new URL(String(u)); return x.protocol === 'http:' || x.protocol === 'https:' ? x.href : null } catch (e) { return null } };
const link = (u, t) => { const h = okUrl(u); return h ? `<a href="${esc(h)}" target="_blank" rel="noopener noreferrer">${esc(t)}</a>` : esc(t) };
/* text with web links in it (<https://...> or a bare https://...): links for those, everything else escaped */
function linkify(s) {
  s = String(s ?? ''); const re = /<(https?:\/\/[^\s<>]+)>|(https?:\/\/[^\s<>"]+)/g; let out = '', last = 0, m;
  while ((m = re.exec(s))) {
    let u = m[1] || m[2], tail = '';
    if (!m[1]) { const t = u.match(/[).,;:]+$/); if (t) { tail = t[0]; u = u.slice(0, -tail.length) } }
    out += esc(s.slice(last, m.index)) + link(u, u) + esc(tail); last = m.index + m[0].length;
  }
  return out + esc(s.slice(last));
}
const num = n => n === null || n === undefined || n === '' || !Number.isFinite(+n) ? '-' : (+n).toLocaleString('en-US');
const fd = s => /^\d{4}-\d{2}-\d{2}/.test(s || '') ? new Date(String(s).slice(0, 10) + 'T12:00:00').toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric'}) : (s ? esc(s) : '-');
const fdt = s => { if (!s) return '-'; const d = new Date(s); return isNaN(d) ? esc(s) : d.toLocaleString('en-US', {month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'}) };
function dur(a, b) {
  const s = Math.round(((b ? new Date(b) : new Date()) - new Date(a)) / 1000);
  if (!Number.isFinite(s) || s < 0) return '-';
  return s < 60 ? `${s} s` : s < 3600 ? `${Math.floor(s / 60)} min ${s % 60} s` : `${Math.floor(s / 3600)} h ${Math.floor(s % 3600 / 60)} min`;
}
const store = {
  get(k) { try { return localStorage.getItem('console-' + k) || '' } catch (e) { return '' } },
  set(k, v) { try { localStorage.setItem('console-' + k, v) } catch (e) {} },
};
/* the reviewer's name lives in this tab only: the next person on a shared computer starts blank, never inside someone
   else's verdicts (blind review) */
const tab = {
  get(k) { try { return sessionStorage.getItem('console-' + k) || '' } catch (e) { return '' } },
  set(k, v) { try { sessionStorage.setItem('console-' + k, v) } catch (e) {} },
};
try { localStorage.removeItem('console-reviewer') } catch (e) {}   /* kept there by the first version */
const cap = s => { s = String(s ?? ''); return s ? s[0].toUpperCase() + s.slice(1) : s };
let toastT;
function toast(m, err) { const t = $('#toast'); t.textContent = m; t.className = 'on' + (err ? ' err' : ''); clearTimeout(toastT); toastT = setTimeout(() => t.className = err ? 'err' : '', err ? 6500 : 2800) }

async function api(path, {method = 'GET', body, headers = {}, raw = false} = {}) {
  const h = {Accept: 'application/json', ...headers};
  if (method !== 'GET') { h['X-CSRF-Token'] = CSRF; if (!raw) { h['Content-Type'] = 'application/json'; body = JSON.stringify(body ?? {}) } }
  let r;
  try { r = await fetch('api/' + path, {method, headers: h, body, credentials: 'same-origin', cache: 'no-store'}) }
  catch (e) { throw new Error('The console server did not answer. Is serve.py running?') }
  let j = null; try { j = await r.json() } catch (e) {}
  if (r.status === 401) throw Object.assign(new Error((j && j.error) || 'Signed out: open the console from its key link again.'), {status: 401, data: j});
  if (!r.ok) throw Object.assign(new Error((j && j.error) || `The server said ${r.status}.`), {status: r.status, data: j});
  return j;
}

/* ---- clients, shared by every page ---- */
let CL = null;
async function clients(force) { if (!CL || force) CL = await api('clients'); return CL }
function fillSelect(sel, key) {
  const c = (CL && CL.clients) || [], want = sel.value || store.get(key);
  sel.innerHTML = c.map(x => `<option value="${esc(x.slug)}">${esc((x.cfg && x.cfg.name) || x.slug)} (${esc(x.slug)})</option>`).join('') || '<option value="">No clients yet</option>';
  if (c.some(x => x.slug === want)) sel.value = want;
}

/* ---- router ---- */
const VIEWS = {overview: loadOverview, review: initReview, support: loadSupport, clients: loadClients, statuses: loadStatuses, runs: loadRuns};
const TITLES = {overview: 'Overview', review: 'Review', support: 'Support', clients: 'Clients', statuses: 'Statuses', runs: 'Runs'};
const BASE_TITLE = document.title;
let first = true;
function go() {
  const h = location.hash.slice(1), v = Object.hasOwn(VIEWS, h) ? h : 'overview';
  $$('.view').forEach(s => s.hidden = s.id !== 'v-' + v);
  $$('nav a').forEach(a => a.dataset.v === v ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  document.title = `${TITLES[v]} · ${BASE_TITLE}`;
  if (!first) { const t = $('#h-' + v); if (t) t.focus() }
  first = false;
  VIEWS[v]().catch(e => toast(e.message, true));
}
window.addEventListener('hashchange', go);

/* ---- overview ---- */
const stat = (l, v) => `<div class="stat"><span>${esc(l)}</span><b>${num(v)}</b></div>`;
function clientCard(c) {
  const f = c.funnel || {}, tot = STATUSES.reduce((s, k) => s + (+f[k] || 0), 0), L = c.links || {};
  const bar = tot ? STATUSES.map((k, i) => f[k] ? `<i class="s${i}" style="width:${(100 * f[k] / tot).toFixed(2)}%"></i>` : '').join('') : '';
  const lk = (k, t) => L[k] ? `<a class="btn ghost" href="${esc(L[k])}" target="_blank" rel="noopener">${esc(t)}</a>`
                            : `<span class="btn ghost off" aria-disabled="true">${esc(t)}: not built</span>`;
  return `<article class="card pad client"><header><h3>${esc(c.name)}</h3><span class="mono muted">${esc(c.slug)}</span><span class="grow"></span>
   <span class="muted">Last run ${fd(c.generated)}${c.preview ? ' (team preview)' : ''}</span></header>
   <div class="stats">${stat('Cleared for client', c.delivered)}${stat('New to them', c.new)}${stat('In review', c.in_review)}${stat('Hidden', c.suppressed)}</div>
   <div class="funnel"><span class="lbl">Statuses</span><div class="fbar" role="img" aria-label="${esc(STATUSES.map(k => `${k} ${f[k] || 0}`).join(', '))}">${bar}</div>
   <div class="legend">${STATUSES.map((k, i) => `<span><i class="sw s${i}"></i>${esc(k)} <b>${num(f[k] || 0)}</b></span>`).join('')}</div></div>
   <p class="muted small">Cleared: passed both reviews, so it is in the client's dashboard and digest. Hidden: they marked it Won or Not a fit.<br>
   Last delivery recorded: ${c.last_delivery ? fd(c.last_delivery) : 'none yet (a dry run records none)'}</p>
   <div class="links">${lk('dashboard', 'Client dashboard')}${lk('preview', 'Team preview')}${lk('digest', 'Digest preview')}${lk('pilot', 'Pilot report')}</div>
   ${c.config_error ? `<p class="note">Config problem: ${esc(c.config_error)}</p>` : ''}${c.problem ? `<p class="note">${esc(c.problem)}</p>` : ''}</article>`;
}
const LV = s => s.level === 'green' ? 'OK' : s.level === 'amber' ? 'Check' : /STALE/.test(s.why || '') ? 'Stale' : 'Failed';
async function loadOverview() {
  const box = $('#ov-clients');
  let d;
  try { d = await api('overview') } catch (e) { box.innerHTML = `<p class="note">${esc(e.message)}</p>`; return }
  $('#who-day').textContent = 'Today ' + new Date(d.today + 'T12:00:00').toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric'});
  box.removeAttribute('aria-busy');
  box.innerHTML = d.clients.length ? d.clients.map(clientCard).join('') : '<p class="muted">No clients yet. Add one under Clients.</p>';
  $('#ov-sources tbody').innerHTML = d.sources.map(s => `<tr><td class="src"><b>${esc(s.source)}</b>${s.why ? `<div class="why">${esc(s.why)}</div>` : ''}
    ${s.detail && s.detail !== s.why ? `<details class="why"><summary>Detail</summary>${esc(s.detail)}</details>` : ''}</td>
    <td><span class="lv ${esc(s.level)}">${LV(s)}</span></td><td class="n">${num(s.age)}</td><td class="n hide-xs">${num(s.limit)}</td>
    <td class="hide-s nw">${fd(s.newest)}</td><td class="hide-s nw">${s.last_ok ? fdt(s.last_ok) : '-'}</td></tr>`).join('');
  const h = d.health, w = h ? h.warnings : [];
  $('#ov-health').innerHTML = h ? `<p><b>${fd(h.date)}</b>${h.dry_run ? ' · dry run' : ''} · ${w.length ? `${num(w.length + h.more)} warning${w.length + h.more === 1 ? '' : 's'}` : 'no warnings'}</p>
    ${w.length ? `<ul class="hlist">${w.slice(0, 12).map(x => `<li>${esc(x)}</li>`).join('')}</ul>${w.length + h.more > 12 ? `<p class="muted small">And ${num(w.length + h.more - 12)} more in the report.</p>` : ''}` : ''}
    <p><a class="btn ghost" href="health" target="_blank" rel="noopener">Open report</a></p>`
    : '<p class="muted">No health report yet. Run the week under Runs.</p>';
}
$('#ov-reload').addEventListener('click', () => loadOverview().then(() => toast('Overview reloaded.')));

/* ---- review: the blind queue ---- */
let RV = null;
async function initReview() {
  await clients(); fillSelect($('#rv-client'), 'rv-client');
  if (!$('#rv-name').value) $('#rv-name').value = tab.get('reviewer');
}
function clearQueue() { RV = null; $('#rv-items').innerHTML = ''; $('#rv-progress').hidden = true; $('#rv-rebuild').hidden = true }
$('#rv-form').addEventListener('submit', e => { e.preventDefault(); loadQueue() });
$('#rv-client').addEventListener('change', clearQueue);
/* a new name hides the queue on screen at once: one reviewer's verdicts never stay in view under another's name */
$('#rv-name').addEventListener('input', () => { if (RV && $('#rv-name').value.trim().toLowerCase() !== RV.reviewer.toLowerCase()) clearQueue() });
async function loadQueue() {
  const slug = $('#rv-client').value, who = $('#rv-name').value.trim();
  if (!slug) { toast('Add a client first, under Clients.', true); return }
  if (!who) { toast('Enter your reviewer name first.', true); $('#rv-name').focus(); return }
  if (!NAME_RE.test(who)) { toast('Reviewer name: letters, digits, space, dot, - or _ (up to 40).', true); $('#rv-name').focus(); return }
  tab.set('reviewer', who); store.set('rv-client', slug);
  try { RV = await api(`review?client=${encodeURIComponent(slug)}&reviewer=${encodeURIComponent(who)}`) } catch (e) { toast(e.message, true); return }
  renderReview();
}
function renderProgress() {
  const q = RV, p = $('#rv-progress'); p.hidden = false;
  if (!q.found) { p.innerHTML = '<p class="note">No review queue for this client yet. Run the week, or rebuild this client under Runs.</p>'; return }
  const pct = q.total ? (100 * q.done / q.total).toFixed(1) : 100;
  p.innerHTML = `<div class="card pad progress"><span><b>${num(q.done)} of ${num(q.total)}</b> done by you</span>
    <div class="pbar" role="progressbar" aria-label="Your progress" aria-valuemin="0" aria-valuemax="${q.total}" aria-valuenow="${q.done}"><i style="width:${pct}%"></i></div>
    <span class="muted small">Reviewing as <b>${esc(q.reviewer)}</b> · ${esc(q.name)} · queue from ${fd(q.generated)}</span></div>`;
  if (q.total && q.done === q.total) $('#rv-rebuild').hidden = false;      // all done: the next step is the rebuild
}
function renderReview() {
  renderProgress();
  if (RV.found && !RV.total) { $('#rv-items').innerHTML = '<p class="muted">Nothing is waiting for review for this client.</p>'; return }
  const groups = [], by = new Map();
  RV.items.forEach((it, i) => { it.i = i; if (!by.has(it.ein)) { const g = {...it, list: []}; by.set(it.ein, g); groups.push(g) } by.get(it.ein).list.push(it) });
  $('#rv-items').innerHTML = groups.map(g => `<section class="acct" aria-label="${esc(g.company)}"><h2>${esc(g.company)}</h2>
    <div class="sub">EIN ${esc(g.ein)}${g.where ? ' · ' + esc(g.where) : ''}</div>
    ${g.sentence ? `<div class="shown"><span>Shown to the client as</span>${esc(g.sentence)}</div>` : ''}
    ${g.unmatched ? '<p class="note">Unmatched WARN notice: no Form 5500 employer is linked. Check the filer is a real employer and the facts hold.</p>' : ''}
    ${g.label ? `<p class="note">Open reviewer label in the graph: ${esc(g.label)}</p>` : ''}
    ${g.list.map(itemCard).join('')}</section>`).join('');
}
function itemCard(it) {
  const i = it.i, m = it.mine;
  const facts = it.fields.map(f => f.label === 'Check the date' ? `<dd class="chk"><b>Check the date.</b> ${linkify(f.value)}</dd>`
    : f.label ? `<dt>${esc(f.label)}</dt><dd>${linkify(f.value)}</dd>` : `<dd class="full">${linkify(f.value)}</dd>`).join('');
  const src = okUrl(it.url);
  return `<article class="card pad item${m ? ' done' : ''}" id="it-${i}" aria-label="${esc(it.kind)}, ${esc(it.company)}">
    <div class="ih"><b>${esc(it.kind)}</b><span class="key">${esc(it.key)}</span></div>
    <dl class="facts">${facts}</dl>
    <div class="row">${src ? `<a class="btn ghost" href="${esc(src)}" target="_blank" rel="noopener noreferrer">Open source</a>` : '<span class="note">No web link: mark unsure and say so.</span>'}</div>
    <div class="okmeans"><b>What ok means.</b> ${esc(cap(it.ok_means))}</div>
    ${m && !it.edit ? mineBlock(it) : verdictForm(it)}</article>`;
}
function mineBlock(it) {
  const m = it.mine;
  return `<div class="mine"><span>Your verdict</span><span class="vtag ${esc(m.verdict)}">${esc(m.verdict)}</span><span class="muted small">${fdt(m.at)}</span>
    ${m.note ? `<span class="small">${esc(m.note)}</span>` : ''}<button class="btn ghost" type="button" data-edit="${it.i}">Change</button></div>`;
}
function verdictForm(it) {
  const m = it.mine || {}, n = 'v' + it.i;
  return `<form class="vform" data-i="${it.i}" novalidate>
    <fieldset class="field"><legend>Your verdict</legend><div class="seg">${['ok', 'wrong', 'unsure'].map(v =>
      `<label class="v-${v}"><input type="radio" name="${n}" value="${v}"${m.verdict === v ? ' checked' : ''}> ${v}</label>`).join('')}</div></fieldset>
    <label class="field" for="${n}-note">Note <span class="hint" id="${n}-h">Needed for wrong and unsure: the reason and the source you used (URL, file and row, or filing ID).</span></label>
    <textarea id="${n}-note" name="note" rows="3" maxlength="2000" aria-describedby="${n}-h">${esc(m.note || '')}</textarea>
    <div class="row"><button class="btn" type="submit">Save verdict</button>${it.mine ? `<button class="btn ghost" type="button" data-cancel="${it.i}">Cancel</button>` : ''}
    <span class="muted small" role="status"></span></div></form>`;
}
function renderItem(i) { const el = $('#it-' + i); if (el) el.outerHTML = itemCard(RV.items[i]) }
$('#rv-items').addEventListener('click', e => {
  const b = e.target.closest('[data-edit],[data-cancel]'); if (!b) return;
  const i = +(b.dataset.edit ?? b.dataset.cancel), it = RV.items[i];
  it.edit = 'edit' in b.dataset; renderItem(i);
  const f = $(`#it-${i} ${it.edit ? 'input[type=radio]:checked, input[type=radio]' : '[data-edit]'}`); if (f) f.focus();
});
$('#rv-items').addEventListener('submit', async e => {
  e.preventDefault();
  const f = e.target.closest('form.vform'); if (!f) return;
  const i = +f.dataset.i, it = RV.items[i], st = f.querySelector('[role=status]');
  const v = (f.querySelector('input[type=radio]:checked') || {}).value, note = f.elements.note.value.trim();
  if (!v) { st.textContent = 'Pick ok, wrong or unsure.'; f.querySelector('input[type=radio]').focus(); return }
  if (v !== 'ok' && !note) { st.textContent = `A ${v} verdict needs a note.`; f.elements.note.focus(); return }
  const btn = f.querySelector('button[type=submit]'); btn.disabled = true; st.textContent = 'Saving.';
  try {
    const r = await api('review', {method: 'POST', body: {client: RV.client, reviewer: RV.reviewer, key: it.key, verdict: v, note}});
    it.mine = r.mine; it.edit = false; RV.done = r.done; RV.total = r.total;
    renderItem(i); renderProgress(); $('#rv-rebuild').hidden = false; $('#rv-rebuild-status').textContent = '';
    toast('Verdict saved to the ledger.');
    const next = RV.items.findIndex((x, j) => j > i && !x.mine);
    const el = next >= 0 ? $(`#it-${next} input[type=radio]`) : $('#rv-rebuild-btn'); if (el) el.focus();
  } catch (err) { st.textContent = err.message; btn.disabled = false; toast(err.message, true) }
});
$('#rv-rebuild-btn').addEventListener('click', async () => {
  if (!RV) return;
  const s = $('#rv-rebuild-status'), slug = RV.client;
  const job = await startJob('rebuild', {client: slug}, j => {
    if (j.status === 'ok' && j.summary) { s.textContent = `Done: ${num(j.summary.cleared)} accounts cleared for the client, ${num(j.summary.in_review)} still in review.`; if (RV && RV.client === slug) loadQueue().then(() => { $('#rv-rebuild').hidden = false }) }
    else s.textContent = j.status === 'ok' ? 'The rebuild finished.' : `The rebuild ${j.status}. See its log under Runs.`;
  });
  if (job) s.textContent = 'Rebuilding: client_run.py, then dashboard.py.';
});

/* ---- clients ---- */
let EDIT = null, slugTouched = false;
const slugify = s => String(s).toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 64);
const arr = v => Array.isArray(v) ? v : [];
async function loadClients() {
  let d; try { [d, LG] = await Promise.all([clients(true), api('users').catch(e => ({error: e.message}))]) } catch (e) { $('#cl-list').innerHTML = `<p class="note">${esc(e.message)}</p>`; return }
  if (!$('#cf-signals').children.length)
    $('#cf-signals').innerHTML = Object.entries(d.signal_types).map(([k, l]) => `<label><input type="checkbox" value="${esc(k)}"> <span>${esc(l)}</span></label>`).join('');
  renderClients();
}
function renderClients() { $('#cl-list').innerHTML = CL.clients.map(clientInfo).join('') || '<p class="muted">No clients yet.</p>' }
function clientInfo(c) {
  const g = c.cfg, T = CL.signal_types, S = CL.states;
  const edit = `<button class="btn ghost" type="button" data-cedit="${esc(c.slug)}">Edit</button>`;
  if (!g) return `<article class="card pad"><div class="head"><h3>${esc(c.slug)}</h3>${c.raw ? edit : ''}</div><p class="note">This config has problems: ${esc(c.error)}</p>${loginsBlock(c.slug)}</article>`;
  const w = Object.entries(g.weights || {}), rr = g.require_reviews;
  return `<article class="card pad"><div class="head"><div><h3>${esc(g.name)}</h3><span class="mono muted">${esc(c.slug)}</span></div>${edit}</div>
   <dl class="kvl"><dt>Sells</dt><dd>${g.product ? esc(g.product) : '<span class="muted">Not set</span>'}</dd>
   <dt>Watches</dt><dd>${g.signals.map(s => esc(T[s] || s)).join('; ')}</dd>
   ${w.length ? `<dt>Weights</dt><dd>${w.map(([t, x]) => esc(`${T[t] || t} counts ${x}x`)).join('; ')}</dd>` : ''}
   <dt>Money shown</dt><dd>${g.money === 'cobra' ? 'COBRA cover: three months for each person leaving' : 'None'}</dd>
   <dt>Looks back</dt><dd>${num(g.window_days)} days</dd>
   <dt>Slate</dt><dd>Up to ${num(g.max_accounts)} accounts a week</dd>
   <dt>States</dt><dd>${g.states.length ? g.states.map(s => esc(S[s] || s)).join(', ') : 'Every state'}</dd>
   <dt>Reference customers</dt><dd>${g.examples.length ? g.examples.map(esc).join('; ') : 'None yet'}</dd>
   <dt>Reviews</dt><dd>${rr >= 2 ? `${num(rr)} reviewers must pass every item` : rr === 1 ? '1 reviewer: below the house rule of 2' : 'No review gate: internal tests only'}</dd>
   <dt>Hidden when</dt><dd>${g.suppress.length ? g.suppress.map(esc).join(', ') : 'Never'}</dd>
   ${g.include_unmatched ? '<dt>Unmatched notices</dt><dd>Included, always with 2 reviewers</dd>' : ''}
   <dt>Play</dt><dd><p class="play">${esc(g.play)}</p></dd></dl>${loginsBlock(c.slug)}</article>`;
}
/* ---- team logins: one per person at the client (users.py); a new or reset password is shown once, never again ---- */
let LG = null;
function loginsBlock(slug) {
  if (LG && LG.error) return `<section class="logins"><h4>Team logins</h4><p class="note">${esc(LG.error)}</p></section>`;
  const list = (LG && LG.clients && LG.clients[slug]) || [], id = esc(slug);
  /* an address may break after its @, never inside a word */
  const rows = list.map(u => `<tr${u.disabled ? ' class="off"' : ''}><td><b class="em">${esc(u.email).replace('@', '@<wbr>')}</b>${u.name ? `<span class="sub">${esc(u.name)}</span>` : ''}
    <span class="sub">${u.last_login ? `Last sign-in ${fdt(u.last_login)}` : 'Never signed in'}</span></td>
    <td>${u.disabled ? '<span class="pill p4">Disabled</span>' : '<span class="pill p3">Active</span>'}</td>
    <td class="acts"><div><button class="btn ghost" type="button" data-lreset="${esc(u.email)}" data-lslug="${id}">Reset password</button><button class="btn ghost" type="button" data-ltoggle="${esc(u.email)}" data-lslug="${id}" data-off="${u.disabled ? 0 : 1}">${u.disabled ? 'Enable' : 'Disable'}</button></div></td></tr>`).join('');
  return `<section class="logins" aria-labelledby="lg-h-${id}"><h4 id="lg-h-${id}">Team logins</h4>
   ${list.length ? `<div class="scroll"><table class="t"><thead><tr><th scope="col">Person</th><th scope="col">Login</th><th scope="col"><span class="sr">Actions</span></th></tr></thead><tbody>${rows}</tbody></table></div>`
     : '<p class="muted small">No logins yet. Add one for each person at the client who should see the dashboard.</p>'}
   <div class="once" id="lg-once-${id}" tabindex="-1" hidden></div>
   <form class="lg-add" data-ladd="${id}" novalidate aria-label="Add a login for ${esc(slug)}">
    <label class="field">Email<input name="email" type="email" maxlength="254" autocomplete="off" spellcheck="false" required></label>
    <label class="field">Name (optional)<input name="name" maxlength="60" autocomplete="off"></label>
    <button class="btn" type="submit">Add login</button>
    <p class="errors" role="alert" hidden></p>
   </form></section>`;
}
function showOnce(slug, r, what) {
  const box = $('#lg-once-' + slug); if (!box) return;
  box.innerHTML = `<p><b>${esc(what)}</b> Shown once: copy it now and send it privately. Nobody can see it again, not even here.</p>
   <dl class="kvl"><dt>Sign-in address</dt><dd class="mono">${esc(r.signin_url)}</dd><dt>Email</dt><dd>${esc(r.user.email)}</dd>
   <dt>Password</dt><dd><code class="pw">${esc(r.password)}</code></dd></dl>
   <div class="row"><button class="btn" type="button" data-lcopy="pw">Copy password</button><button class="btn ghost" type="button" data-lcopy="all">Copy sign-in details</button><button class="btn ghost" type="button" data-ldone>Done</button></div>`;
  box._pw = r.password; box._all = `Sign in at ${r.signin_url}\nEmail: ${r.user.email}\nPassword: ${r.password}`;
  box.hidden = false; box.focus();
}
async function copyText(text, el) {
  try { await navigator.clipboard.writeText(text); return true } catch (e) {}
  try { const r = document.createRange(); r.selectNodeContents(el); const s = getSelection(); s.removeAllRanges(); s.addRange(r); return document.execCommand('copy') } catch (e) { return false }
}
async function loginAction(slug, body, done) {
  const r = await api('users', {method: 'POST', body});
  LG = await api('users').catch(e => ({error: e.message})); renderClients();
  if (done) done(r);
  return r;
}
let resetArm = {email: '', at: 0};
$('#cl-list').addEventListener('click', async e => {
  const b = e.target.closest('[data-lreset],[data-ltoggle],[data-lcopy],[data-ldone]'); if (!b) return;
  if (b.hasAttribute('data-ldone')) { const box = b.closest('.once'); box.hidden = true; box.innerHTML = ''; box._pw = box._all = ''; return }
  if (b.dataset.lcopy) { const box = b.closest('.once'); toast(await copyText(b.dataset.lcopy === 'pw' ? box._pw : box._all, $('.pw', box)) ? 'Copied.' : 'Select the password and copy it.', false); return }
  const slug = b.dataset.lslug;
  if (b.dataset.lreset) {
    const em = b.dataset.lreset;
    if (resetArm.email !== em || Date.now() - resetArm.at > 4000) { resetArm = {email: em, at: Date.now()}; b.textContent = 'Press again to reset'; setTimeout(() => { if (b.isConnected) b.textContent = 'Reset password' }, 4000); return }
    resetArm = {email: '', at: 0}; b.disabled = true;
    try { await loginAction(slug, {action: 'reset', email: em}, r => showOnce(slug, r, `New password for ${em}. Their other sign-ins have ended.`)) }
    catch (err) { toast(err.message, true); b.disabled = false }
    return;
  }
  if (b.dataset.ltoggle) {
    const em = b.dataset.ltoggle, off = b.dataset.off === '1'; b.disabled = true;
    try { await loginAction(slug, {action: off ? 'disable' : 'enable', email: em}); toast(off ? `${em} disabled: their sign-ins have ended.` : `${em} enabled.`) }
    catch (err) { toast(err.message, true); b.disabled = false }
  }
});
$('#cl-list').addEventListener('submit', async e => {
  const f = e.target.closest('form[data-ladd]'); if (!f) return;
  e.preventDefault();
  const slug = f.dataset.ladd, email = f.elements.email.value.trim(), name = f.elements.name.value.trim(), errs = $('.errors', f), btn = $('button[type=submit]', f);
  errs.hidden = true; f.elements.email.removeAttribute('aria-invalid');
  if (!email) { errs.textContent = 'Type their email address.'; errs.hidden = false; f.elements.email.setAttribute('aria-invalid', 'true'); f.elements.email.focus(); return }
  btn.disabled = true;
  try { await loginAction(slug, {action: 'add', client: slug, email, name}, r => showOnce(slug, r, `Login made for ${r.user.email}.`)) }
  catch (err) { errs.textContent = err.message; errs.hidden = false; f.elements.email.setAttribute('aria-invalid', 'true'); f.elements.email.focus(); btn.disabled = false }
});
function openForm(c) {
  const f = $('#cl-form'), raw = (c && c.raw) || {}, cfg = (c && c.cfg) || {};
  const val = (k, d) => raw[k] !== undefined ? raw[k] : cfg[k] !== undefined ? cfg[k] : d;
  f.hidden = false; $('#cl-errors').hidden = true; markFields([]);
  $('#cl-form-h').textContent = c ? `Edit ${val('name', c.slug)}` : 'New client';
  $('#cf-name').value = val('name', ''); $('#cf-slug').value = c ? c.slug : ''; $('#cf-slug').readOnly = !!c;
  $('#cf-slug-hint').textContent = c ? 'The slug names the files: it stays.' : 'Lowercase letters, digits, - and _. Names the files. Can\'t change later.';
  $('#cf-product').value = val('product', '');
  $$('input[name=cf-money]').forEach(r => r.checked = r.value === (val('money', null) === 'cobra' ? 'cobra' : 'none'));
  const sig = arr(val('signals', [])); $$('#cf-signals input').forEach(x => x.checked = sig.includes(x.value));
  $('#cf-window').value = val('window_days', 120); $('#cf-max').value = val('max_accounts', 25);
  $('#cf-states').value = arr(val('states', [])).join(', '); $('#cf-examples').value = arr(val('examples', [])).join('\n');
  $('#cf-play').value = val('play', CL.default_play);
  EDIT = c ? {slug: c.slug, sha: c.sha} : null; slugTouched = !!c;
  f.scrollIntoView({block: 'start'}); $('#cf-name').focus();
}
$('#cl-new').addEventListener('click', () => openForm(null));
$('#cl-list').addEventListener('click', e => { const b = e.target.closest('[data-cedit]'); if (b) openForm(CL.clients.find(c => c.slug === b.dataset.cedit)) });
$('#cf-name').addEventListener('input', () => { if (!slugTouched && !EDIT) $('#cf-slug').value = slugify($('#cf-name').value) });
$('#cf-slug').addEventListener('input', () => { slugTouched = true });
$('#cf-cancel').addEventListener('click', () => { $('#cl-form').hidden = true; EDIT = null; $('#cl-new').focus() });
const toInt = v => /^\s*\d+\s*$/.test(String(v)) ? parseInt(v, 10) : String(v);
$('#cl-form').addEventListener('submit', async e => {
  e.preventDefault();
  const errs = $('#cl-errors'), btn = $('#cf-save');
  const fields = {
    name: $('#cf-name').value, product: $('#cf-product').value,
    money: ($('input[name=cf-money]:checked') || {}).value === 'cobra' ? 'cobra' : null,
    signals: $$('#cf-signals input:checked').map(x => x.value),
    window_days: toInt($('#cf-window').value), max_accounts: toInt($('#cf-max').value),
    states: $('#cf-states').value.split(/[\s,;]+/).filter(Boolean).map(s => s.toUpperCase()),
    examples: $('#cf-examples').value.split('\n').map(s => s.trim()).filter(Boolean), play: $('#cf-play').value,
  };
  const body = {mode: EDIT ? 'edit' : 'create', slug: EDIT ? EDIT.slug : $('#cf-slug').value.trim(), fields, sha: EDIT ? EDIT.sha : undefined};
  btn.disabled = true; errs.hidden = true; markFields([]);
  try {
    const r = await api('clients', {method: 'POST', body});
    toast(`${EDIT ? 'Saved' : 'Created'} ${r.slug}. Checked: the config is ok.`);
    $('#cl-form').hidden = true; EDIT = null; await loadClients();
  } catch (err) {
    const p = err.data && err.data.problems;
    errs.innerHTML = `<b>${esc(err.message)}</b>${p && p.length ? `<ul>${p.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}`;
    markFields((err.data && err.data.fields) || []);
    errs.hidden = false; errs.setAttribute('tabindex', '-1'); errs.focus();
  } finally { btn.disabled = false }
});
/* the fields the server found a problem in: marked for screen readers and by colour */
const FIELD_EL = {slug: '#cf-slug', name: '#cf-name', product: '#cf-product', money: '#cf-money', signals: '#cf-signals-set',
                  window_days: '#cf-window', max_accounts: '#cf-max', states: '#cf-states', examples: '#cf-examples', play: '#cf-play'};
function markFields(keys) {
  Object.entries(FIELD_EL).forEach(([k, s]) => { const el = $(s); if (!el) return;
    if (keys.includes(k)) el.setAttribute('aria-invalid', 'true'); else el.removeAttribute('aria-invalid') });
}

/* ---- statuses ---- */
let IMP = null;
async function loadStatuses() { await clients(); fillSelect($('#st-client'), 'st-client'); await showStatuses() }
$('#st-client').addEventListener('change', () => { store.set('st-client', $('#st-client').value); resetImport(); showStatuses() });
async function showStatuses() {
  const slug = $('#st-client').value; if (!slug) return;
  let d; try { d = await api('statuses?client=' + encodeURIComponent(slug)) } catch (e) { toast(e.message, true); return }
  $('#st-counts').innerHTML = STATUSES.map(s => stat(s, d.counts[s] || 0)).join('');
  $('#st-table tbody').innerHTML = d.rows.map(r => `<tr><td><b>${r.name ? esc(r.name) : '<span class="muted">No name</span>'}</b></td>
    <td class="hide-xs mono">${esc(r.ein)}</td><td><span class="pill p${STATUSES.indexOf(r.status)}">${esc(r.status)}</span></td>
    <td class="hide-s nw">${r.at ? fdt(r.at) : '<span class="muted">No status yet</span>'}</td><td class="hide-s">${esc(r.by || '')}</td><td class="hide-s">${esc(r.source || '')}</td></tr>`).join('')
    || '<tr><td colspan="6" class="muted">No accounts for this client yet.</td></tr>';
}
function resetImport() { IMP = null; $('#im-result').hidden = true; $('#im-out').textContent = '' }
function upload(slug, file, by, dry, sha) {
  const qs = new URLSearchParams({client: slug, name: file.name, by, dry: dry ? '1' : '0'}); if (sha) qs.set('sha', sha);
  return api('statuses/import?' + qs, {method: 'POST', body: file, raw: true, headers: {'Content-Type': 'text/csv'}});
}
function showImport(r) {
  $('#im-result').hidden = false; $('#im-out').textContent = [r.error, r.output].filter(Boolean).join('\n\n');
  const c = $('#im-confirm'), can = !!(!r.error && r.dry && r.ok && r.changes > 0);
  c.hidden = !can; c.textContent = `Import ${r.changes} change${r.changes === 1 ? '' : 's'}`;
  $('#im-note').textContent = r.error ? 'Nothing was imported.' : r.refused ? 'Refused: this file was imported before. Nothing changed.'
    : r.dry ? (can ? `${r.file || 'The file'}: nothing is written until you confirm.` : 'Nothing to import: no row would change a status.')
    : `Imported ${num(r.changes)} status change${r.changes === 1 ? '' : 's'}.`;
  if (can) c.focus();
}
$('#im-form').addEventListener('submit', async e => {
  e.preventDefault();
  const f = $('#im-file').files[0], by = $('#im-by').value.trim(), slug = $('#st-client').value, btn = $('#im-check');
  resetImport();
  if (!slug) { toast('Add a client first, under Clients.', true); return }
  if (!f) { toast('Choose a CSV file first.', true); $('#im-file').focus(); return }
  if (f.size > 2 * 1024 * 1024) { showImport({error: 'The file is over 2 MB. Export fewer rows, or only the columns with the company and its status.'}); return }
  if (by && !NAME_RE.test(by)) { toast('Your name: letters, digits, space, dot, - or _ (up to 40).', true); $('#im-by').focus(); return }
  btn.disabled = true;
  try { const r = await upload(slug, f, by, true); IMP = r.ok ? {file: f, sha: r.sha, slug, by} : null; showImport(r) }
  catch (err) { IMP = null; showImport({output: (err.data && err.data.output) || '', error: err.message, changes: 0}) }
  finally { btn.disabled = false }
});
/* a different file, name or client after the dry run: the dry run no longer covers it */
['#im-file', '#im-by'].forEach(s => $(s).addEventListener('input', () => { if (IMP) resetImport() }));
$('#im-file').addEventListener('change', () => { if (IMP) resetImport() });
$('#im-confirm').addEventListener('click', async () => {
  if (!IMP) return; const b = $('#im-confirm'); b.disabled = true;
  try { const r = await upload(IMP.slug, IMP.file, IMP.by, false, IMP.sha); IMP = null; showImport(r); toast(`Imported ${r.changes} status change${r.changes === 1 ? '' : 's'}.`); showStatuses() }
  catch (err) { toast(err.message, true) } finally { b.disabled = false }
});
$('#im-cancel').addEventListener('click', () => { resetImport(); $('#im-file').focus() });

/* ---- runs: one job at a time ---- */
let JOB = null, LOG = '', OFF = 0, POLL = null, LIVE = false;
const DONE = new Map();
function setBusy(on) {
  $$('[data-job], #rn-deliver, #rv-rebuild-btn').forEach(b => b.disabled = on);
  $('#nav-live').hidden = !on;
}
let STARTING = false;
async function startJob(kind, extra = {}, cb) {
  if (STARTING) return null;                     /* a second click while the first is on its way: ignored, never a 409 */
  STARTING = true; setBusy(true);                /* every job button off at once */
  try {
    const r = await api('jobs', {method: 'POST', body: {kind, by: tab.get('reviewer') || undefined, ...extra}});
    if (cb) DONE.set(r.job.id, cb);
    toast('Started: ' + r.job.label); watch(r.job, true); return r.job;
  } catch (e) {
    toast(e.message, true);
    if (e.data && e.data.running) watch(e.data.running, true); else setBusy(!!(JOB && JOB.status === 'running'));
    return null;
  } finally { STARTING = false }
}
function watch(job, live) { clearTimeout(POLL); JOB = job; LOG = ''; OFF = 0; LIVE = !!live || job.status === 'running'; renderJob(); tick() }
async function tick() {
  const id = JOB && JOB.id; if (!id) return;
  let r;
  try { r = await api(`jobs/${encodeURIComponent(id)}?since=${OFF}`) } catch (e) { if (JOB && JOB.id === id) POLL = setTimeout(tick, 3000); return }
  if (!JOB || JOB.id !== id) return;
  if (r.log) LOG = (LOG + r.log).slice(-300000);
  OFF = r.next; JOB = r.job; renderJob();
  if (JOB.status === 'running') { POLL = setTimeout(tick, 1000); return }
  if (r.log) { POLL = setTimeout(tick, 0); return }            // the rest of a long log
  POLL = null;
  if (LIVE) {
    LIVE = false;
    const ex = exitNote(JOB);
    toast(`${JOB.label}: ${JOB.status === 'ok' ? 'finished' : JOB.status}${ex ? ` (${ex})` : ''}.${JOB.status === 'failed' ? ' See its log under Runs.' : ''}`, JOB.status !== 'ok');
    const cb = DONE.get(id); DONE.delete(id); if (cb) cb(JOB);
    refreshRecent();
  }
}
/* what a job's end means, in words: a stopped job's signal number is not news to anyone */
const STATUS_WORD = {ok: 'ok', failed: 'failed', stopped: 'stopped', running: 'running'};
const exitNote = j => j.status === 'failed' && j.exit !== null && j.exit !== undefined ? (j.exit === 'timeout' ? 'stopped after 3 hours' : `exit ${j.exit}`) : '';
function renderJob() {
  const j = JOB, head = $('#rn-job-head'), pre = $('#rn-log');
  if (!j) { head.textContent = 'No job running.'; pre.hidden = true; return }
  setBusy(j.status === 'running' || STARTING);
  const ex = exitNote(j);
  head.innerHTML = `<div class="jh"><b>${esc(j.label)}</b><span class="res ${esc(j.status)}">${esc(STATUS_WORD[j.status] || j.status)}</span>
    <span class="muted">Started ${fdt(j.started)}${j.finished ? ' · took ' + dur(j.started, j.finished) : ` · step ${num(j.step || 1)} of ${num(j.steps.length)}`}${ex ? ' · ' + esc(ex) : ''}</span></div>
    <div class="mono muted">${j.steps.map(s => 'python3 ' + esc(s)).join('<br>')}</div>`;
  const atEnd = pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 8;
  pre.hidden = false; pre.textContent = LOG; if (atEnd) pre.scrollTop = pre.scrollHeight;
  $('#rn-stop').hidden = j.status !== 'running';
}
let RECENT = [];
function renderRecent(list) {
  RECENT = list || [];
  $('#rn-recent tbody').innerHTML = RECENT.map(j => `<tr><td class="nw">${fdt(j.started)}</td><td>${esc(j.label)}${j.by ? ` <span class="muted small">by ${esc(j.by)}</span>` : ''}</td>
    <td><span class="res ${esc(j.status)}">${esc(STATUS_WORD[j.status] || j.status)}</span>${exitNote(j) ? ` <span class="muted small">${esc(exitNote(j))}</span>` : ''}</td>
    <td class="n hide-xs">${dur(j.started, j.finished)}</td><td><button class="btn ghost" type="button" data-log="${esc(j.id)}">Log</button></td></tr>`).join('')
    || '<tr><td colspan="5" class="muted">No runs yet.</td></tr>';
}
async function refreshRecent() { try { const d = await api('jobs'); renderRecent(d.recent) } catch (e) {} }
async function loadRuns() {
  await clients(); fillSelect($('#rn-client'), 'rn-client');
  const d = await api('jobs'); renderRecent(d.recent);
  if (d.running && (!JOB || JOB.id !== d.running.id)) watch(d.running, true);
  else if (!d.running) setBusy(false);
}
$$('[data-job]').forEach(b => b.addEventListener('click', () => {
  const k = b.dataset.job, extra = {};
  if (k.startsWith('week')) extra.no_fetch = $('#rn-nofetch').checked;
  if (k === 'week_deliver') { extra.confirm = 'deliver'; $('#rn-confirm').hidden = true }
  if (['rebuild', 'preview', 'pilot'].includes(k)) { extra.client = $('#rn-client').value; store.set('rn-client', extra.client) }
  startJob(k, extra).then(j => { if (j) $('#rn-job').scrollIntoView({block: 'nearest'}) });
}));
$('#rn-deliver').addEventListener('click', () => { $('#rn-confirm').hidden = false; $('#rn-confirm .btn.warn').focus() });
$('#rn-cancel').addEventListener('click', () => { $('#rn-confirm').hidden = true; $('#rn-deliver').focus() });
$('#rn-confirm').addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); $('#rn-cancel').click() } });
$('#rn-recent').addEventListener('click', e => {
  const b = e.target.closest('[data-log]'); if (!b) return;
  const j = RECENT.find(x => x.id === b.dataset.log); if (!j) return;
  if (JOB && JOB.status === 'running' && JOB.id !== j.id) { toast('A job is running: its log stays here until it finishes.', true); return }
  watch(j, false); $('#rn-log').focus();
});
let stopArm = 0;
$('#rn-stop').addEventListener('click', async () => {
  const b = $('#rn-stop');
  if (Date.now() - stopArm > 4000) { stopArm = Date.now(); b.textContent = 'Press again to stop'; setTimeout(() => b.textContent = 'Stop', 4000); return }
  stopArm = 0; b.textContent = 'Stop';
  try { await api('jobs/stop', {method: 'POST', body: {id: JOB.id}}); toast('Stopping the job.') } catch (e) { toast(e.message, true) }
});

/* ---- support: client messages and our replies (signed Indux Studio for the client) ---- */
let SP = null, SPC = '';
const when = s => { const d = new Date(s); return isNaN(d) ? '' : d.toLocaleString('en-US', {month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit'}) };
function navBadge(n) { const b = $('#nav-sup'); b.hidden = !n; b.textContent = n || '' }
async function pollSupport() { try { const d = await api('support'); navBadge(d.unread); return d } catch (e) { return null } }
async function loadSupport() {
  SP = await api('support'); navBadge(SP.unread);
  const L = SP.threads;
  $('#sp-list').innerHTML = L.length ? L.map(t => `<button type="button" class="sp-item" data-c="${esc(t.client)}" aria-current="${t.client === SPC}">
    <b>${esc(t.name)}</b><time>${esc(when(t.last.at))}</time>${t.unread ? `<span class="nbadge" aria-label="${t.unread} unread">${t.unread}</span>` : ''}
    <span>${t.last.from_team ? 'You: ' : ''}${esc(t.last.body)}</span></button>`).join('')
    : '<p class="muted pad">No messages yet. When a client writes from their dashboard, it shows here.</p>';
  if (SPC && L.some(t => t.client === SPC)) await openThread(SPC);
}
async function openThread(slug) {
  SPC = slug; $$('#sp-list .sp-item').forEach(b => b.setAttribute('aria-current', b.dataset.c === slug));
  const d = await api('support?client=' + encodeURIComponent(slug)), K = d.kinds || {};
  const T = $('#sp-thread');
  T.innerHTML = d.messages.map(m => `<article class="sp-m${m.from_team ? ' team' : ''}"><header><b>${m.from_team ? 'Indux Studio' : esc(m.by || 'Client')}${m.from_team && m.by ? ` <span class="muted">(${esc(m.by)})</span>` : ''}</b><time>${esc(when(m.at))}</time></header>
    ${!m.from_team ? `<span class="kind">${esc(K[m.kind] || m.kind)}${m.account ? ': ' + esc(m.account) : ''}</span>` : ''}<p>${esc(m.body)}</p></article>`).join('') || '<p class="muted">No messages.</p>';
  T.scrollTop = T.scrollHeight;
  $('#sp-form').hidden = false;
  const t = SP && SP.threads.find(x => x.client === slug);
  if (t && t.unread) { await api('support', {method: 'POST', body: {client: slug, action: 'read'}}).catch(() => {}); pollSupport(); t.unread = 0;
    const b = $(`#sp-list .sp-item[data-c="${CSS.escape(slug)}"] .nbadge`); if (b) b.remove() }
}
$('#sp-list').addEventListener('click', e => { const b = e.target.closest('.sp-item'); if (b) openThread(b.dataset.c).catch(err => toast(err.message, true)) });
$('#sp-reload').addEventListener('click', () => loadSupport().catch(e => toast(e.message, true)));
$('#sp-open').addEventListener('click', () => { if (SPC) window.open(`out/${encodeURIComponent(SPC)}/dashboard/`, '_blank', 'noopener') });
$('#sp-form').addEventListener('submit', async e => {
  e.preventDefault(); const body = $('#sp-body').value.trim(), go = $('#sp-go');
  if (!SPC || !body) { toast('Write the reply first.', true); return }
  if (/[\u2012-\u2015\u2E3A\u2E3B]/.test(body)) { toast('No em or en dashes in client messages: use a comma, a colon or "to".', true); return }
  go.disabled = true;
  try { await api('support', {method: 'POST', body: {client: SPC, body}}); $('#sp-body').value = ''; toast('Reply sent. The client sees it in their Help tab.'); await loadSupport() }
  catch (err) { toast(err.message, true) }
  go.disabled = false;
});

/* ---- start ---- */
$('#who-mode').textContent = MODE === 'key' ? 'Indux team' : 'This machine only';
if (MODE === 'key') {
  const so = $('#signout'); so.hidden = false;
  so.addEventListener('click', async () => {
    so.disabled = true;
    try {
      const r = await fetch('/logout', {method: 'POST', credentials: 'same-origin', headers: {Accept: 'application/json'}});
      const j = r.ok ? await r.json() : null;
      location.assign((j && j.next) || '/login?out=1');
    } catch (e) { so.disabled = false; toast('Could not sign out. Check your connection and try again.', true) }
  });
}
$('#who-day').textContent = 'Today ' + new Date().toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric'});
go();
pollSupport(); setInterval(() => { if (document.visibilityState === 'visible') pollSupport() }, 60000);
api('jobs').then(d => { if (d.running) watch(d.running, true) }).catch(() => {});
})();
