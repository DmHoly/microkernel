import { sdk, request } from './sdk.js';

const nav = document.querySelector('#nav'), main = document.querySelector('#content'), crumb = document.querySelector('#crumb');
const logout = document.querySelector('#logout'), themeButton = document.querySelector('#theme');
let epoch = 0, cleanup, controller, cfg;
const ui0 = sdk('kernel');
const NEUTRALS = ['background', 'surface', 'text', 'muted', 'border'];

/* ---------- theme ---------- */
function setMode(mode) {
  document.documentElement.dataset.mode = mode; localStorage.setItem('ukernel-mode', mode);
  themeButton.replaceChildren(ui0.icon(mode === 'dark' ? 'sun' : 'moon'));
  applyTheme();
}
function applyTheme() {
  const root = document.documentElement, theme = cfg?.theme ?? {}, dark = root.dataset.mode === 'dark';
  const set = (k, v) => typeof v === 'string' && v ? root.style.setProperty('--' + k, v) : root.style.removeProperty('--' + k);
  set('brand', theme.brand ?? theme.primary); set('brand-dark', theme.brand_dark);
  for (const key of ['radius', 'font', 'space']) set(key, theme[key]);
  // Legacy neutral overrides only apply to the light theme; dark mode keeps the Core palette.
  for (const key of NEUTRALS) set(key, dark ? undefined : theme[key]);
}
const stored = localStorage.getItem('ukernel-mode');
themeButton.onclick = () => setMode(document.documentElement.dataset.mode === 'dark' ? 'light' : 'dark');
setMode(stored ?? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));

/* ---------- lifecycle ---------- */
function dispose() { epoch++; controller?.abort(); try { cleanup?.() } finally { cleanup = undefined } }

function login() {
  dispose(); nav.replaceChildren(); crumb.replaceChildren(); logout.hidden = true; document.querySelector('#identity').textContent = '';
  main.innerHTML = '<form class="card login"><h1>Sign in</h1><label>Username<input name="username" autocomplete="username" required></label><label>Password<input name="password" type="password" autocomplete="current-password" required></label><button>Sign in</button><p role="alert"></p></form>';
  const form = main.querySelector('form');
  form.onsubmit = async e => {
    e.preventDefault(); const button = form.querySelector('button'); button.disabled = true;
    try { await request('/kernel/api/login', { method: 'POST', body: Object.fromEntries(new FormData(form)) }); await boot() }
    catch (err) { form.querySelector('[role=alert]').textContent = err.message }
    finally { button.disabled = false }
  };
}

function breadcrumb(m) {
  const chain = []; for (let x = m; x; x = cfg.modules.find(y => y.id === x.parent)) chain.unshift(x);
  crumb.replaceChildren();
  chain.forEach((x, i) => {
    if (i) crumb.append(ui0.icon('chevron-right'));
    crumb.append(i === chain.length - 1 ? ui0.element('b', x.title) : ui0.element('span', x.title));
  });
}

async function open(m, button) {
  dispose(); const ticket = epoch; controller = new AbortController();
  nav.querySelectorAll('button').forEach(b => b.setAttribute('aria-current', String(b === button)));
  const root = document.createElement('section'); root.className = 'module'; root.dataset.module = m.id; main.replaceChildren(root);
  window.scrollTo(0, 0); breadcrumb(m);
  try {
    const mod = await import(`/modules/${m.id}/app.js`); if (ticket !== epoch) return;
    const end = await mod.mount(root, sdk(m.id, controller.signal));
    if (ticket !== epoch) { end?.(); return }
    cleanup = end; document.title = `${m.title} · ${cfg.soft.name || 'µKernel'}`;
  } catch (e) { if (ticket === epoch) root.textContent = `Module error: ${e.message}` }
}

/* ---------- navigation tree ---------- */
function tree(parent, container) {
  for (const m of cfg.modules.filter(m => m.parent === parent)) {
    const item = document.createElement(m.ui ? 'button' : 'div');
    if (m.ui) { item.type = 'button'; item.onclick = () => { location.hash = m.id } } else item.className = 'group';
    item.append(ui0.icon(m.icon || (m.kind === 'branch' ? 'folder' : 'box')), document.createTextNode(m.title)); item.dataset.id = m.id;
    container.append(item);
    if (cfg.modules.some(c => c.parent === m.id)) { const kids = document.createElement('div'); kids.className = 'kids'; container.append(kids); tree(m.id, kids) }
  }
}

function route() {
  if (!cfg) return;
  const m = cfg.modules.find(x => x.id === location.hash.slice(1) && x.ui) || cfg.modules.find(x => x.ui);
  if (m) open(m, Array.from(nav.querySelectorAll('button')).find(b => b.dataset.id === m.id));
  else { crumb.replaceChildren(); main.replaceChildren(ui0.emptyState({ title: 'No modules enabled', text: 'Install a module package and list it under [plugins] enabled in soft.toml.', iconName: 'box' })) }
}
window.addEventListener('hashchange', route);

logout.onclick = async () => { await request('/kernel/api/logout', { method: 'POST' }); cfg = undefined; applyTheme(); login() };

async function boot() {
  const session = await request('/kernel/api/session');
  if (!session.user) { login(); return }
  cfg = await request('/kernel/api/config'); applyTheme();
  const identity = document.querySelector('#identity'); identity.replaceChildren(ui0.icon('user'), document.createTextNode(session.user.username));
  logout.hidden = !session.enabled;
  document.querySelector('#brand').textContent = cfg.soft.name || 'µKernel';
  nav.replaceChildren(); tree(null, nav); route();
}
boot().catch(e => { main.textContent = e.message });
