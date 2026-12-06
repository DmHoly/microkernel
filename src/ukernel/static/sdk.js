export async function request(url, options = {}) {
  const headers = new Headers(options.headers); headers.set('X-UKernel-Request', '1');
  if (options.body && typeof options.body !== 'string') { headers.set('Content-Type', 'application/json'); options = { ...options, body: JSON.stringify(options.body) }; }
  const r = await fetch(url, { ...options, headers, credentials: 'same-origin' });
  if (!r.ok) { const err = await r.json().catch(() => ({ detail: r.statusText })); throw Error(typeof err.detail === 'string' ? err.detail : `API ${r.status}`); }
  return r.status === 204 ? null : r.json();
}

const NS = 'http://www.w3.org/2000/svg';

/** Build an element. `text` is always rendered as text, never as HTML. */
function element(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

/** Inline SVG icon from the shell sprite. `name` is a sprite id without the `i-` prefix. */
function icon(name, cls = '') {
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('class', `i ${cls}`.trim()); svg.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS(NS, 'use'); use.setAttribute('href', `#i-${name}`);
  svg.append(use); return svg;
}

function badge(text, tone = '', iconName) {
  const b = element('span', undefined, `badge ${tone}`.trim());
  if (iconName) b.append(icon(iconName));
  b.append(document.createTextNode(text)); return b;
}

function button(label, { iconName, variant = '', small = false, submit = false, onClick, aria } = {}) {
  const b = element('button', undefined, `${variant} ${small ? 'sm' : ''}`.trim()); b.type = submit ? 'submit' : 'button';
  if (iconName) b.append(icon(iconName));
  if (label) b.append(document.createTextNode(label));
  if (aria) b.setAttribute('aria-label', aria);
  if (onClick) b.addEventListener('click', onClick); return b;
}

export function sdk(id, signal) {
  const ui = {
    api: (path, options = {}) => request(`/api/${id}/${path.replace(/^\//, '')}`, { signal, ...options }),
    element, icon, badge, button, signal,
    notify(message, tone = '') {
      const n = document.querySelector('#toast');
      n.className = tone; n.replaceChildren(...(tone ? [icon(tone === 'danger' ? 'warn' : 'circle-check')] : []), document.createTextNode(message));
      n.hidden = false; clearTimeout(n.timer); n.timer = setTimeout(() => n.hidden = true, 4000);
    },
    card(title) {
      const e = element('section', undefined, 'card');
      if (title) e.append(element('h2', title)); return e;
    },
    pageHeader({ title, description, actions = [] }) {
      const h = element('div', undefined, 'page-h'), left = element('div');
      left.append(element('h1', title)); if (description) left.append(element('p', description));
      h.append(left, element('span', undefined, 'spacer'), ...actions); return h;
    },
    stat({ label, value, detail, tone, iconName }) {
      const c = element('div', undefined, 'card stat');
      c.append(element('span', label, 'l'), element('span', value, 'v'));
      if (detail !== undefined || tone) {
        const d = element('span', undefined, 'd');
        if (tone) d.append(badge(tone.text, tone.kind, tone.icon ?? iconName));
        if (detail !== undefined) d.append(document.createTextNode(detail)); c.append(d);
      }
      return c;
    },
    table(columns, rows) {
      const wrap = element('div', undefined, 'table-wrap'), t = element('table'), head = element('tr');
      for (const c of columns) { const th = element('th', c.label); if (c.numeric) th.className = 'n'; head.append(th); }
      const thead = element('thead'); thead.append(head); t.append(thead); const body = element('tbody');
      for (const row of rows) {
        const tr = element('tr');
        for (const c of columns) {
          const td = element('td'); if (c.numeric) td.className = 'n';
          const v = c.render ? c.render(row) : row[c.key];
          td.append(v instanceof Node ? v : document.createTextNode(v ?? '')); tr.append(td);
        }
        body.append(tr);
      }
      t.append(body); wrap.append(t); return wrap;
    },
    tabs(items, onChange) {
      const t = element('div', undefined, 'tabs'); t.setAttribute('role', 'tablist');
      const select = key => { for (const b of t.children) b.setAttribute('aria-selected', String(b.dataset.key === key)); onChange?.(key); };
      for (const [i, item] of items.entries()) {
        const b = element('button', item.label); b.type = 'button'; b.dataset.key = item.key; b.setAttribute('role', 'tab');
        b.setAttribute('aria-selected', String(i === 0)); b.addEventListener('click', () => select(item.key)); t.append(b);
      }
      return t;
    },
    notice(text, { tone = '', iconName = 'info' } = {}) {
      const n = element('div', undefined, `notice ${tone}`.trim()); n.setAttribute('role', 'note');
      n.append(icon(iconName), element('span', text)); return n;
    },
    field(label, control, help) {
      const f = element('label', undefined, 'field'); f.append(document.createTextNode(label), control);
      if (help) f.append(element('small', help)); return f;
    },
    /** Modal dialog (native <dialog>: focus trap and Escape handling come from the browser). */
    dialog({ title, content, actions = [], onClose }) {
      const d = element('dialog'); d.setAttribute('aria-label', title);
      const head = element('div', undefined, 'dialog-head'), body = element('div', undefined, 'dialog-body'), foot = element('div', undefined, 'dialog-foot');
      head.append(element('h2', title), button('', { iconName: 'x', variant: 'ghost', small: true, aria: 'Close', onClick: () => d.close() }));
      body.append(content); foot.append(...actions); d.append(head, body, foot); document.body.append(d);
      d.addEventListener('close', () => { d.remove(); onClose?.() });
      d.showModal(); return d;
    },
    emptyState({ title, text, action, iconName = 'folder' }) {
      const e = element('div', undefined, 'empty'), ico = element('span', undefined, 'ico'); ico.append(icon(iconName));
      e.append(ico, element('b', title)); if (text) e.append(element('span', text)); if (action) e.append(action); return e;
    },
  };
  return ui;
}
