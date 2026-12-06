import { sdk, request } from './sdk.js';
import { mountAdmin, ADMIN_PAGES } from './admin.js';

const $ = sel => document.querySelector(sel);
const nav = $('#nav'), topnav = $('#topnav'), main = $('#content'), crumb = $('#crumb'), side = $('#side'), scrim = $('#scrim'), userHost = $('#user');
const ui0 = sdk('kernel'), body = document.body, root = document.documentElement;
let epoch = 0, cleanup, controller, cfg, pub, session, openMenu;
const conf = () => cfg ?? pub;
const NEUTRALS = ['background', 'surface', 'text', 'muted', 'border'];
const store = { get: k => localStorage.getItem('ukernel-' + k), set: (k, v) => localStorage.setItem('ukernel-' + k, v) };

/* ---------- theme ---------- */
function setMode(mode) {
  root.dataset.mode = mode; store.set('mode', mode);
  $('#theme').replaceChildren(ui0.icon(mode === 'dark' ? 'sun' : 'moon'));
  applyTheme();
}
function applyTheme() {
  const theme = conf()?.theme ?? {}, dark = root.dataset.mode === 'dark';
  const set = (k, v) => typeof v === 'string' && v ? root.style.setProperty('--' + k, v) : root.style.removeProperty('--' + k);
  set('brand', theme.brand ?? theme.primary); set('brand-dark', theme.brand_dark);
  for (const key of ['radius', 'font', 'space']) set(key, theme[key]);
  // Legacy neutral overrides only apply to the light theme; dark mode keeps the Core palette.
  for (const key of NEUTRALS) set(key, dark ? undefined : theme[key]);
}
$('#theme').onclick = () => setMode(root.dataset.mode === 'dark' ? 'light' : 'dark');
setMode(store.get('mode') ?? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));

/* ---------- layout: sidebar (collapsible) or header menu ---------- */
const navMode = () => store.get('nav') ?? conf()?.shell?.navigation ?? 'sidebar';
const collapsed = () => (store.get('collapsed') ?? String(conf()?.shell?.collapsed ?? false)) === 'true';
function applyLayout() {
  body.dataset.nav = navMode(); body.dataset.collapsed = String(collapsed());
  const c = $('#collapse'); c.replaceChildren(ui0.icon('panel-left')); c.setAttribute('aria-pressed', String(collapsed()));
  c.setAttribute('aria-label', collapsed() ? 'Expand the sidebar' : 'Collapse the sidebar');
  $('#layout').replaceChildren(ui0.icon(navMode() === 'header' ? 'panel-left' : 'layout-top'));
  $('#menu-open').replaceChildren(ui0.icon('menu'));
}
$('#collapse').onclick = () => { store.set('collapsed', String(!collapsed())); applyLayout() };
$('#layout').onclick = () => { store.set('nav', navMode() === 'header' ? 'sidebar' : 'header'); applyLayout(); renderNav() };
const closeDrawer = () => { side.classList.remove('open'); scrim.hidden = true };
$('#menu-open').onclick = () => { side.classList.add('open'); scrim.hidden = false };
scrim.onclick = closeDrawer;

/* ---------- menus (header navigation and user menu): keyboard accessible disclosure menus ---------- */
function closeMenus() { openMenu?.close(); openMenu = undefined }
document.addEventListener('click', e => { if (openMenu && !openMenu.wrap.contains(e.target)) closeMenus() });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && openMenu) { const t = openMenu.trigger; closeMenus(); t.focus() } });

function makeMenu(trigger, items, { right = false } = {}) {
  const wrap = trigger.parentElement, menu = document.createElement('div');
  menu.className = 'menu' + (right ? ' right' : ''); menu.setAttribute('role', 'menu'); menu.hidden = true;
  const focusables = () => [...menu.querySelectorAll('[role=menuitem]')];
  for (const item of items) {
    if (item.separator) { const s = document.createElement('div'); s.className = 'sep'; s.setAttribute('role', 'separator'); menu.append(s); continue }
    if (item.header) { const h = document.createElement('div'); h.className = 'head'; h.append(...item.header); menu.append(h); continue }
    const b = document.createElement('button'); b.type = 'button'; b.setAttribute('role', 'menuitem'); b.tabIndex = -1;
    if (item.icon) b.append(ui0.icon(item.icon)); b.append(document.createTextNode(item.label));
    if (item.current) b.setAttribute('aria-current', 'true');
    b.onclick = () => { closeMenus(); item.run() }; menu.append(b);
  }
  const close = () => { menu.hidden = true; trigger.setAttribute('aria-expanded', 'false') };
  const open = focusFirst => {
    closeMenus(); menu.hidden = false; trigger.setAttribute('aria-expanded', 'true'); openMenu = { wrap, trigger, close };
    if (focusFirst) focusables()[0]?.focus();
  };
  trigger.setAttribute('aria-haspopup', 'menu'); trigger.setAttribute('aria-expanded', 'false');
  trigger.onclick = () => (menu.hidden ? open(false) : closeMenus());
  trigger.onkeydown = e => { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); open(true) } };
  menu.onkeydown = e => {
    const list = focusables(), i = list.indexOf(document.activeElement);
    if (e.key === 'ArrowDown') { e.preventDefault(); list[(i + 1) % list.length].focus() }
    else if (e.key === 'ArrowUp') { e.preventDefault(); list[(i - 1 + list.length) % list.length].focus() }
    else if (e.key === 'Home') { e.preventDefault(); list[0].focus() }
    else if (e.key === 'End') { e.preventDefault(); list[list.length - 1].focus() }
    else if (e.key === 'Tab') closeMenus();
  };
  wrap.append(menu);
}

/* ---------- navigation model: installed modules plus the Administration section ---------- */
function isAdmin() { return !!session?.user?.permissions?.includes('*') }
function model() {
  const byParent = parent => cfg.modules.filter(m => m.parent === parent).map(m => ({ id: m.id, title: m.title, icon: m.icon || (m.kind === 'branch' ? 'folder' : 'box'), page: m.ui, children: byParent(m.id) }));
  const items = byParent(null);
  if (isAdmin()) items.push({ id: 'kernel', title: 'Administration', icon: 'shield', page: false, section: true, children: ADMIN_PAGES.map(p => ({ id: `kernel/${p.id}`, title: p.title, icon: p.icon, page: true, children: [] })) });
  return items;
}
const find = (items, id) => { for (const i of items) { if (i.id === id) return i; const c = find(i.children, id); if (c) return c } };
const chain = (items, id, trail = []) => { for (const i of items) { const t = [...trail, i]; if (i.id === id) return t; const c = chain(i.children, id, t); if (c) return c } };
const first = items => { for (const i of items) { if (i.page) return i; const c = first(i.children); if (c) return c } };
const currentId = () => location.hash.slice(1);
const expanded = () => new Set(JSON.parse(store.get('expanded') ?? '[]'));
const saveExpanded = set => store.set('expanded', JSON.stringify([...set]));

function renderSidebar(items) {
  nav.replaceChildren(); const open = expanded(), active = chain(items, currentId())?.map(i => i.id) ?? [];
  const row = (item, container) => {
    const wrapper = document.createElement('div'), r = document.createElement('div'); r.className = 'nav-row';
    const b = document.createElement('button'); b.type = 'button'; b.className = 'nav-item'; b.dataset.id = item.id; b.title = item.title;
    b.append(ui0.icon(item.icon), Object.assign(document.createElement('span'), { className: 'label', textContent: item.title }));
    const hasKids = item.children.length > 0, isOpen = open.has(item.id) || active.includes(item.id);
    const kids = document.createElement('div'); kids.className = 'kids'; kids.hidden = !isOpen;
    const toggle = () => { const now = kids.hidden; kids.hidden = !now; chev.setAttribute('aria-expanded', String(now)); const s = expanded(); now ? s.add(item.id) : s.delete(item.id); saveExpanded(s) };
    b.onclick = () => { if (item.page) { location.hash = item.id } else toggle() };
    r.append(b);
    let chev;
    if (hasKids) {
      chev = document.createElement('button'); chev.type = 'button'; chev.className = 'chev'; chev.setAttribute('aria-expanded', String(isOpen)); chev.setAttribute('aria-label', `Toggle ${item.title}`);
      chev.append(ui0.icon('chevron-down')); chev.onclick = toggle; r.append(chev);
    }
    wrapper.append(r); if (hasKids) { wrapper.append(kids); for (const c of item.children) row(c, kids) }
    container.append(wrapper);
  };
  for (const item of items) {
    if (item.section) { const s = document.createElement('div'); s.className = 'nav-section'; s.append(Object.assign(document.createElement('span'), { textContent: item.title })); nav.append(s); const holder = document.createElement('div'); holder.className = 'kids-flat'; nav.append(holder); for (const c of item.children) row(c, holder) }
    else row(item, nav);
  }
}

function renderTopnav(items) {
  topnav.replaceChildren();
  for (const item of items) {
    const wrap = document.createElement('div'); wrap.className = 'menu-wrap';
    const b = document.createElement('button'); b.type = 'button'; b.className = 'top-item'; b.append(ui0.icon(item.icon), document.createTextNode(item.title));
    const active = chain(items, currentId())?.some(i => i.id === item.id); if (active) b.setAttribute('aria-current', 'true');
    wrap.append(b); topnav.append(wrap);
    if (item.children.length) {
      b.append(Object.assign(ui0.icon('chevron-down'), {})); b.lastChild.classList.add('chev-i');
      const entries = [...(item.page ? [{ label: `${item.title}`, icon: item.icon, current: currentId() === item.id, run: () => { location.hash = item.id } }, { separator: true }] : []),
        ...flatten(item.children).map(c => ({ label: c.title, icon: c.icon, current: currentId() === c.id, run: () => { location.hash = c.id } }))];
      makeMenu(b, entries);
    } else b.onclick = () => { closeMenus(); location.hash = item.id };
  }
}
const flatten = items => items.flatMap(i => [i, ...flatten(i.children)]).filter(i => i.page);

function renderNav() {
  closeMenus();
  if (!cfg) { nav.replaceChildren(); topnav.replaceChildren(); return }
  const items = model(); renderSidebar(items); renderTopnav(items);
  markActive();
}
function markActive(items = model()) {
  const id = currentId(), trail = (chain(items, id) ?? []).map(i => i.id);
  nav.querySelectorAll('.nav-item').forEach(b => b.setAttribute('aria-current', String(b.dataset.id === id)));
  nav.querySelectorAll('.nav-row').forEach(r => {
    const kids = r.nextElementSibling;
    if (kids?.classList.contains('kids') && trail.includes(r.querySelector('.nav-item').dataset.id)) { kids.hidden = false; r.querySelector('.chev')?.setAttribute('aria-expanded', 'true') }
  });
}

/* ---------- user menu ---------- */
function renderUser() {
  userHost.replaceChildren(); const user = session?.user; if (!user && !session?.enabled) return;
  const b = document.createElement('button'); b.type = 'button'; b.className = 'user-btn';
  const av = Object.assign(document.createElement('span'), { className: 'avatar', textContent: (user?.username ?? '?').slice(0, 2) });
  b.append(av, Object.assign(document.createElement('span'), { className: 'uname', textContent: user ? user.username : 'Sign in' })); userHost.append(b);
  if (!user) { b.onclick = () => showLogin(); return }
  const head = [Object.assign(document.createElement('b'), { textContent: user.username }), document.createTextNode(session.enabled ? `${user.role} account` : 'Local mode · authentication is off')];
  const items = [{ header: head }, { separator: true }];
  if (session.enabled && !user.guest) items.push({ label: 'Change password', icon: 'key', run: changePassword });
  if (isAdmin()) items.push({ label: 'Accounts', icon: 'users', run: () => { location.hash = 'kernel/accounts' } });
  if (session.enabled && user.guest) items.push({ label: 'Sign in with an account', icon: 'log-in', run: signOut });
  if (session.enabled && !user.guest) items.push({ label: 'Sign out', icon: 'logout', run: signOut });
  makeMenu(b, items, { right: true });
}
async function signOut() { await request('/kernel/api/logout', { method: 'POST' }); cfg = undefined; applyTheme(); boot() }
function changePassword() {
  const current = Object.assign(document.createElement('input'), { type: 'password', autocomplete: 'current-password', required: true });
  const next = Object.assign(document.createElement('input'), { type: 'password', autocomplete: 'new-password', minLength: 12, required: true });
  const form = document.createElement('div'); form.style.display = 'grid'; form.style.gap = '16px';
  form.append(ui0.field('Current password', current), ui0.field('New password', next, 'At least 12 characters.'));
  const save = ui0.button('Change password', { iconName: 'check' });
  const dlg = ui0.dialog({ title: 'Change password', content: form, actions: [ui0.button('Cancel', { variant: 'secondary', onClick: () => dlg.close() }), save] });
  save.onclick = async () => {
    try { await request('/kernel/api/account/password', { method: 'POST', body: { current: current.value, new: next.value } }); dlg.close(); ui0.notify('Password changed', 'success') }
    catch (e) { ui0.notify(e.message, 'danger') }
  };
}

/* ---------- login, first-run setup, guest ---------- */
function showLogin(message) {
  body.dataset.state = 'login'; dispose(); cfg = undefined; nav.replaceChildren(); topnav.replaceChildren(); crumb.replaceChildren(); userHost.replaceChildren(); applyTheme();
  const setup = session.needs_setup, card = document.createElement('div'); card.className = 'card login-card';
  const brand = document.createElement('div'); brand.className = 'brandline'; brand.innerHTML = '<span class="mark"><svg class="i"><use href="#i-tree"/></svg></span>'; brand.append(document.createTextNode($('#brand').textContent));
  const form = document.createElement('form'), user = Object.assign(document.createElement('input'), { name: 'username', autocomplete: 'username', required: true });
  const pass = Object.assign(document.createElement('input'), { name: 'password', type: 'password', autocomplete: setup ? 'new-password' : 'current-password', required: true, minLength: setup ? 12 : 1 });
  const err = Object.assign(document.createElement('p'), { className: 'muted' }); err.setAttribute('role', 'alert'); err.style.color = 'var(--danger)'; err.style.fontSize = '13px'; err.textContent = message ?? '';
  const submit = ui0.button(setup ? 'Create administrator' : 'Sign in', { iconName: setup ? 'shield' : 'log-in', submit: true });
  form.append(ui0.field('Username', user), ui0.field('Password', pass, setup ? 'At least 12 characters. This account gets every permission.' : undefined), submit, err);
  card.append(brand, Object.assign(document.createElement('h1'), { textContent: setup ? 'Welcome: create the administrator' : 'Sign in', style: 'font-size:22px;letter-spacing:-.02em' }));
  if (setup) card.append(ui0.notice('No account exists yet. The first account becomes the administrator; this step is only available from this machine.', { iconName: 'shield' }));
  card.append(form);
  form.onsubmit = async e => {
    e.preventDefault(); submit.disabled = true;
    try { await request(setup ? '/kernel/api/setup' : '/kernel/api/login', { method: 'POST', body: { username: user.value, password: pass.value } }); await boot() }
    catch (ex) { err.textContent = ex.message } finally { submit.disabled = false }
  };
  if (session.guest_enabled && !setup) {
    const or = document.createElement('div'); or.className = 'or'; or.textContent = 'or';
    card.append(or, ui0.button('Continue as guest', { iconName: 'user', variant: 'secondary', onClick: async () => { try { await request('/kernel/api/guest', { method: 'POST' }); await boot() } catch (ex) { err.textContent = ex.message } } }));
  }
  const wrap = document.createElement('div'); wrap.className = 'login-wrap'; wrap.append(card); main.replaceChildren(wrap); user.focus();
}

/* ---------- pages ---------- */
function dispose() { epoch++; controller?.abort(); try { cleanup?.() } finally { cleanup = undefined } }
function breadcrumb(items, id) { crumb.replaceChildren(); (chain(items, id) ?? []).forEach((x, i, all) => { if (i) crumb.append(ui0.icon('chevron-right')); crumb.append(i === all.length - 1 ? ui0.element('b', x.title) : ui0.element('span', x.title)) }) }

async function open(item) {
  dispose(); const ticket = epoch; controller = new AbortController(); closeDrawer(); closeMenus();
  const section = document.createElement('section'); section.className = 'module'; section.dataset.module = item.id.startsWith('kernel/') ? 'kernel' : item.id; main.replaceChildren(section);
  window.scrollTo(0, 0); const items = model(); breadcrumb(items, item.id); markActive(items); if (navMode() === 'header') renderTopnav(items);
  try {
    const kernel = item.id.startsWith('kernel/');
    const end = kernel ? await mountAdmin(item.id.slice(7), section, sdk('kernel', controller.signal), session)
                       : await (await import(`/modules/${item.id}/app.js`)).mount(section, sdk(item.id, controller.signal));
    if (ticket !== epoch) { end?.(); return }
    cleanup = end; document.title = `${item.title} · ${cfg.soft.name || 'µKernel'}`;
  } catch (e) { if (ticket === epoch) section.textContent = `Module error: ${e.message}` }
}

function route() {
  if (!cfg) return;
  const items = model(), item = (find(items, currentId())?.page ? find(items, currentId()) : undefined) ?? first(items);
  if (item) open(item);
  else { crumb.replaceChildren(); renderNav(); main.replaceChildren(ui0.emptyState({ title: 'No modules enabled', text: 'Install a module package and list it under [plugins] enabled in soft.toml.', iconName: 'box' })) }
}
window.addEventListener('hashchange', route);

async function boot() {
  pub = await request('/kernel/api/public'); session = await request('/kernel/api/session');
  $('#brand').textContent = $('#top-brand-name').textContent = pub.soft.name || 'µKernel';
  if (!session.user) { cfg = undefined; applyTheme(); applyLayout(); showLogin(); return }
  cfg = await request('/kernel/api/config'); delete body.dataset.state; applyTheme(); applyLayout();
  renderUser(); renderNav(); route();
}
boot().catch(e => { main.textContent = e.message });
