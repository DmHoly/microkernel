/* Built-in Administration section of the shell: overview, accounts and rights, module inventory, security log.
   Served by the Core; every endpoint it calls requires an administrator. */
import { request } from './sdk.js';

export const ADMIN_PAGES = [
  { id: 'overview', title: 'Overview', icon: 'activity' },
  { id: 'accounts', title: 'Accounts', icon: 'users' },
  { id: 'modules', title: 'Modules', icon: 'box' },
  { id: 'events', title: 'Security log', icon: 'list' },
];

const api = (path, options) => request(`/kernel/api/admin/${path}`, options);
const when = ts => (ts ? new Date(ts * 1000).toLocaleString() : '–');
const ROLES = { admin: ['Administrator', 'primary'], member: ['Member', 'info'], guest: ['Guest', ''], custom: ['Custom', 'warning'] };

function chips(ui, list, empty = '–') {
  const wrap = ui.element('div', undefined, 'chips');
  if (!list.length) wrap.append(ui.element('span', empty, 'muted'));
  for (const item of list) wrap.append(ui.badge(item));
  return wrap;
}
function duration(seconds) {
  const d = Math.floor(seconds / 86400), h = Math.floor(seconds % 86400 / 3600), m = Math.floor(seconds % 3600 / 60);
  return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${m}m`;
}
const sizeOf = bytes => (bytes > 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`);

export function mountAdmin(page, root, ui, session) {
  const pages = { overview, accounts, modules, events };
  if (!pages[page]) throw Error(`Unknown administration page: ${page}`);
  return pages[page](root, ui, session);
}

/* ---------- overview ---------- */
async function overview(root, ui) {
  const o = await api('overview');
  root.append(ui.pageHeader({ title: 'Administration', description: 'Status of this µKernel instance.' }));
  if (!o.auth.enabled) {
    const n = ui.notice('Authentication is off: every visitor is a local administrator. Accounts you prepare here are stored but not enforced until you set enabled = true under [auth] in soft.toml and restart.', { tone: 'warning', iconName: 'warn' });
    root.append(n);
  } else if (o.auth.setup_open) root.append(ui.notice('No account exists yet. The first-run setup is open to this machine.', { tone: 'warning', iconName: 'warn' }));
  const stats = ui.element('div', undefined, 'grid');
  stats.append(
    ui.stat({ label: 'Kernel', value: `v${o.version}`, detail: `Python ${o.python}` }),
    ui.stat({ label: 'Uptime', value: duration(o.uptime_seconds), detail: `${o.modules} modules loaded` }),
    ui.stat({ label: 'Active sessions', value: String(o.sessions) }),
    ui.stat({ label: 'Accounts', value: String(o.accounts.total), detail: `${o.accounts.active} active · ${o.accounts.admins} administrator${o.accounts.admins === 1 ? '' : 's'}` }));
  const status = (on, yes = 'Enabled', no = 'Disabled') => ui.badge(on ? yes : no, on ? 'success' : '', on ? 'check' : undefined);
  const security = ui.element('section', undefined, 'card flush'), sh = ui.element('div', undefined, 'card-head'); sh.append(ui.element('h2', 'Authentication'));
  security.append(sh, ui.table([{ label: 'Setting', key: 'k' }, { label: 'Value', render: r => r.v }], [
    { k: 'Authentication', v: status(o.auth.enabled) }, { k: 'Guest access', v: status(o.auth.guest) },
    { k: 'First-run setup', v: status(o.auth.setup_open, 'Open', 'Closed') },
    { k: 'Sign-ins, last 24 h', v: String(o.last_24h.logins) }, { k: 'Failed attempts, last 24 h', v: ui.badge(String(o.last_24h.failed), o.last_24h.failed ? 'warning' : '') }]));
  const storage = ui.element('section', undefined, 'card flush'), th = ui.element('div', undefined, 'card-head'); th.append(ui.element('h2', 'Storage'));
  const path = ui.element('code', o.storage.path); path.style.wordBreak = 'break-all';
  storage.append(th, ui.table([{ label: 'Item', key: 'k' }, { label: 'Value', render: r => r.v }], [{ k: 'SQLite file', v: path }, { k: 'Size', v: sizeOf(o.storage.bytes) }]));
  const grid = ui.element('div', undefined, 'grid two'); grid.append(security, storage);
  root.append(stats, grid);
}

/* ---------- accounts ---------- */
async function accounts(root, ui, session) {
  let list = [], perms;
  const host = ui.element('div'), stats = ui.element('div', undefined, 'grid');
  root.append(ui.pageHeader({ title: 'Accounts', description: 'Create accounts, assign a role and fine-tune permissions.',
    actions: [ui.button('New account', { iconName: 'plus', onClick: () => editor() })] }));
  if (!session.enabled) root.append(ui.notice('Authentication is off, so accounts are not enforced yet. Enable it in soft.toml ([auth] enabled = true) to require sign-in.', { tone: 'warning', iconName: 'warn' }));
  perms = await api('permissions');
  root.append(stats, guestCard(), host);

  function guestCard() {
    const c = ui.card('Guest access');
    c.append(ui.element('p', perms.guest.enabled ? 'Visitors can continue as a guest without an account, with these permissions:' : 'Guest sign-in is off. Set guest = true under [auth] in soft.toml to offer a "Continue as guest" button.', 'muted'));
    if (perms.guest.enabled) c.append(chips(ui, perms.guest.permissions, 'No permission'));
    return c;
  }

  async function refresh() {
    list = await api('accounts');
    stats.replaceChildren(ui.stat({ label: 'Accounts', value: String(list.length) }),
      ui.stat({ label: 'Administrators', value: String(list.filter(a => a.permissions.includes('*') && a.active).length) }),
      ui.stat({ label: 'Disabled', value: String(list.filter(a => !a.active).length) }));
    const card = ui.element('section', undefined, 'card flush'), head = ui.element('div', undefined, 'card-head'); head.append(ui.element('h2', 'All accounts'));
    card.append(head, list.length ? ui.table([
      { label: 'Account', render: a => { const w = ui.element('div', undefined, 'row nowrap'); w.style.gap = '10px'; w.append(ui.element('span', a.username.slice(0, 2), 'avatar'), ui.element('b', a.username)); return w } },
      { label: 'Role', render: a => ui.badge(...ROLES[a.role]) },
      { label: 'Access', render: a => a.permissions.includes('*') ? ui.badge('All permissions', 'primary') : chips(ui, a.permissions.slice(0, 4).concat(a.permissions.length > 4 ? [`+${a.permissions.length - 4}`] : []), 'None') },
      { label: 'Status', render: a => ui.badge(a.active ? 'Active' : 'Disabled', a.active ? 'success' : 'danger') },
      { label: 'Created', render: a => when(a.created) },
      { label: '', render: a => { const w = ui.element('div', undefined, 'row'); w.style.cssText = 'gap:4px;justify-content:flex-end;flex-wrap:nowrap';
        w.append(ui.button('Edit', { iconName: 'pencil', variant: 'ghost', small: true, aria: `Edit ${a.username}`, onClick: () => editor(a) }),
                 ui.button('', { iconName: 'trash', variant: 'ghost', small: true, aria: `Delete ${a.username}`, onClick: () => remove(a) })); return w } },
    ], list) : ui.emptyState({ title: 'No account yet', text: 'Create the first one with the button above.', iconName: 'users' }));
    host.replaceChildren(card);
  }

  function remove(account) {
    const dlg = ui.dialog({ title: 'Delete account', content: ui.element('p', `Delete “${account.username}”? Their sessions end immediately. This cannot be undone.`),
      actions: [ui.button('Cancel', { variant: 'secondary', onClick: () => dlg.close() }),
        ui.button('Delete', { variant: 'danger', iconName: 'trash', onClick: async () => { try { await api(`accounts/${encodeURIComponent(account.username)}`, { method: 'DELETE' }); dlg.close(); ui.notify('Account deleted', 'success'); await refresh() } catch (e) { ui.notify(e.message, 'danger') } } })] });
  }

  function editor(existing) {
    const creating = !existing, form = ui.element('div'); form.style.cssText = 'display:grid;gap:16px';
    const username = Object.assign(ui.element('input'), { value: existing?.username ?? '', disabled: !creating, autocomplete: 'off', maxLength: 64 });
    const password = Object.assign(ui.element('input'), { type: 'password', autocomplete: 'new-password', minLength: 12, placeholder: creating ? 'At least 12 characters' : 'Leave empty to keep the current one' });
    const generate = ui.button('Generate', { variant: 'secondary', small: true, iconName: 'key', onClick: () => {
      const alphabet = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789', bytes = crypto.getRandomValues(new Uint8Array(18));
      password.type = 'text'; password.value = Array.from(bytes, b => alphabet[b % alphabet.length]).join(''); ui.notify('Password generated: copy it now, it is not shown again') } });
    const pwRow = ui.element('div', undefined, 'row'); pwRow.style.flexWrap = 'nowrap'; password.style.flex = '1'; pwRow.append(password, generate);
    const role = ui.element('select'); for (const [k, [label]] of Object.entries(ROLES)) { const o = ui.element('option', label); o.value = k; role.append(o) } role.value = existing?.role ?? 'member';
    const active = Object.assign(ui.element('input'), { type: 'checkbox', checked: existing?.active ?? true });
    const activeLabel = ui.element('label', undefined, 'check'); activeLabel.append(active, document.createTextNode('Account is active (can sign in)'));
    const boxes = new Map(), perm = ui.element('div'); perm.style.cssText = 'display:grid;gap:12px';
    const fieldset = ui.element('fieldset', undefined, 'perms'); fieldset.append(ui.element('legend', 'Permissions'));
    for (const group of perms.groups) {
      const g = ui.element('div'); g.style.cssText = 'display:grid;gap:6px'; g.append(ui.element('b', group.title));
      for (const p of group.permissions) {
        const box = Object.assign(ui.element('input'), { type: 'checkbox', value: p }); boxes.set(p, box);
        const l = ui.element('label', undefined, 'check'); l.append(box, document.createTextNode(p)); g.append(l);
        box.onchange = () => { role.value = 'custom' };
      }
      fieldset.append(g);
    }
    if (!perms.groups.length) fieldset.append(ui.element('span', 'The enabled modules declare no permission.', 'muted'));
    const setPreset = r => { const wanted = new Set(r === 'admin' ? [] : (r === 'custom' ? existing?.permissions ?? [] : perms.roles[r])); for (const [p, box] of boxes) box.checked = wanted.has(p); fieldset.disabled = r === 'admin' };
    role.onchange = () => setPreset(role.value);
    setPreset(role.value); if (existing && role.value !== 'admin') for (const [p, box] of boxes) box.checked = existing.permissions.includes(p);
    form.append(...(creating ? [ui.field('Username', username, 'Letters, digits, dot, dash, underscore or @.')] : []), ui.field(creating ? 'Password' : 'New password', pwRow),
      ui.field('Role', role, 'A role is a preset; adjust the permissions below to make it custom.'), fieldset, ...(creating ? [] : [activeLabel]));
    const save = ui.button(creating ? 'Create account' : 'Save changes', { iconName: 'check' });
    const dlg = ui.dialog({ title: creating ? 'New account' : `Edit ${existing.username}`, content: form, actions: [ui.button('Cancel', { variant: 'secondary', onClick: () => dlg.close() }), save] });
    save.onclick = async () => {
      const selected = [...boxes].filter(([, b]) => b.checked).map(([p]) => p), body = { role: role.value };
      if (role.value !== 'admin') body.permissions = selected;
      try {
        if (creating) await api('accounts', { method: 'POST', body: { ...body, username: username.value, password: password.value } });
        else await api(`accounts/${encodeURIComponent(existing.username)}`, { method: 'PATCH', body: { ...body, active: active.checked, ...(password.value ? { password: password.value } : {}) } });
        dlg.close(); ui.notify(creating ? 'Account created' : 'Account updated', 'success'); await refresh();
      } catch (e) { ui.notify(e.message, 'danger') }
    };
    (creating ? username : password).focus();
  }
  await refresh();
}

/* ---------- modules ---------- */
async function modules(root, ui) {
  const list = await api('modules');
  root.append(ui.pageHeader({ title: 'Modules', description: 'Installed modules, their place in the tree and the capabilities they provide or require.' }));
  const stats = ui.element('div', undefined, 'grid');
  stats.append(ui.stat({ label: 'Modules', value: String(list.length) }), ui.stat({ label: 'Branches', value: String(list.filter(m => m.kind === 'branch').length) }),
    ui.stat({ label: 'Leaves', value: String(list.filter(m => m.kind === 'leaf').length) }), ui.stat({ label: 'Capabilities', value: String(new Set(list.flatMap(m => m.provides)).size) }));
  const card = ui.element('section', undefined, 'card flush');
  card.append(ui.table([
    { label: 'Module', render: m => { const w = ui.element('div', undefined, 'row nowrap'); w.style.gap = '10px'; w.append(ui.icon(m.icon || (m.kind === 'branch' ? 'folder' : 'box')), ui.element('b', m.title), ui.element('code', m.id)); return w } },
    { label: 'Kind', render: m => ui.badge(m.kind, m.kind === 'branch' ? 'branch' : '') },
    { label: 'Parent', render: m => m.parent ?? '–' }, { label: 'Version', render: m => m.version },
    { label: 'Package', render: m => m.package ?? 'in-process' },
    { label: 'Provides', render: m => chips(ui, m.provides) }, { label: 'Requires', render: m => chips(ui, m.requires) }, { label: 'Permissions', render: m => chips(ui, m.permissions) },
  ], list));
  root.append(stats, card);
}

/* ---------- security log ---------- */
const EVENTS = { login: ['Sign-in', 'success'], 'login.failed': ['Failed sign-in', 'danger'], 'login.throttled': ['Throttled', 'danger'], 'login.guest': ['Guest sign-in', ''],
  logout: ['Sign-out', ''], setup: ['First-run setup', 'primary'], 'account.create': ['Account created', 'info'], 'account.update': ['Account updated', 'info'],
  'account.delete': ['Account deleted', 'warning'], 'password.change': ['Password change', 'info'] };

async function events(root, ui) {
  const host = ui.element('div');
  async function refresh() {
    const rows = await api('events?limit=200'), card = ui.element('section', undefined, 'card flush'), head = ui.element('div', undefined, 'card-head');
    head.append(ui.element('h2', `Last ${rows.length} events`));
    card.append(head, rows.length ? ui.table([
      { label: 'When', render: e => when(e.ts) }, { label: 'Event', render: e => { const [label, tone] = EVENTS[e.action] ?? [e.action, '']; return ui.badge(label, e.ok ? tone : 'danger') } },
      { label: 'Actor', render: e => e.actor ?? '–' }, { label: 'Target', render: e => e.target ?? '–' }, { label: 'Address', render: e => ui.element('code', e.ip ?? '–') },
    ], rows) : ui.emptyState({ title: 'No event yet', text: 'Sign-ins and account changes appear here.', iconName: 'list' }));
    host.replaceChildren(card);
  }
  root.append(ui.pageHeader({ title: 'Security log', description: 'Sign-ins, failed attempts and account changes. The most recent 5,000 events are kept.',
    actions: [ui.button('Refresh', { iconName: 'refresh', variant: 'secondary', small: true, onClick: refresh })] }), host);
  await refresh();
}
