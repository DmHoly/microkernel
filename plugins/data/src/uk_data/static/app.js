import { scatterChart } from '/modules/data/components/chart.js';

const num = v => (v === '' || v === null || Number.isNaN(Number(v)) ? null : Number(v));

/** Parse "x,y" lines (comma, semicolon or tab separated; an optional text header is skipped). */
export function parseCsv(textValue) {
  const rows = [];
  for (const line of textValue.split(/\r?\n/)) {
    const cells = line.trim().split(/[;,\t]/).map(s => s.trim());
    if (cells.length < 2) continue;
    const x = num(cells[0]), y = num(cells[1]);
    if (x !== null && y !== null) rows.push({ x, y });
  }
  return rows;
}

export async function mount(root, ui) {
  let saved = await ui.api('rows'), rows = saved.map(r => ({ ...r })), dirty = false;
  const file = ui.element('input'); file.type = 'file'; file.accept = '.csv,.txt,text/csv'; file.hidden = true;
  const status = ui.element('span'); const save = ui.button('Save changes', { iconName: 'check', onClick: persist });
  const stats = ui.element('div', undefined, 'grid'), tableHost = ui.element('div', undefined, 'table-wrap'), chartHost = ui.element('div');

  const header = ui.pageHeader({
    title: 'Data workspace', description: 'The shared dataset behind regression and reporting.',
    actions: [ui.button('Import CSV', { iconName: 'upload', variant: 'secondary', small: true, onClick: () => file.click() }),
              ui.button('Add row', { iconName: 'plus', small: true, onClick: () => { rows.push({ x: rows.length ? rows[rows.length - 1].x + 1 : 1, y: 0 }); touch(); renderAll() } })],
  });
  const dataCard = ui.element('section', undefined, 'card flush'), head = ui.element('div', undefined, 'card-head');
  head.append(ui.element('h2', 'Dataset'), ui.element('span', undefined, 'spacer'), status, save);
  dataCard.append(head, tableHost);
  const plotCard = ui.card('Preview'); plotCard.append(chartHost);
  const layout = ui.element('div', undefined, 'grid split'); layout.append(dataCard, plotCard);
  root.append(header, file, stats, layout);

  function touch() { dirty = true; renderStatus() }
  function renderStatus() { status.replaceChildren(dirty ? ui.badge('Unsaved changes', 'warning') : ui.badge('Saved', 'success', 'check')); save.disabled = !dirty }
  function valid() { return rows.filter(r => Number.isFinite(r.x) && Number.isFinite(r.y)) }

  function renderStats() {
    const ys = valid().map(r => r.y), mean = ys.length ? ys.reduce((a, b) => a + b, 0) / ys.length : null;
    const sd = ys.length ? Math.sqrt(ys.reduce((a, b) => a + (b - mean) ** 2, 0) / ys.length) : null;
    stats.replaceChildren(
      ui.stat({ label: 'Observations', value: String(valid().length), detail: rows.length !== valid().length ? `${rows.length - valid().length} invalid` : 'rows in the dataset' }),
      ui.stat({ label: 'Mean y', value: mean === null ? '–' : mean.toFixed(2) }),
      ui.stat({ label: 'Std dev y', value: sd === null ? '–' : sd.toFixed(2) }));
  }
  function renderTable() {
    const t = ui.table([{ label: '#', render: (_, i) => '' }, { label: 'x', numeric: true }, { label: 'y', numeric: true }, { label: '' }], []);
    const body = t.querySelector('tbody');
    rows.forEach((r, i) => {
      const tr = ui.element('tr'), idx = ui.element('td', String(i + 1)); tr.append(idx);
      for (const k of ['x', 'y']) {
        const input = ui.element('input'); input.type = 'number'; input.step = 'any'; input.value = r[k]; input.setAttribute('aria-label', `${k} of row ${i + 1}`);
        input.oninput = () => { r[k] = input.value === '' ? NaN : Number(input.value); touch(); renderStats(); renderChart() };
        const td = ui.element('td', undefined, 'n'); td.append(input); tr.append(td);
      }
      const del = ui.button('', { iconName: 'trash', variant: 'ghost', small: true, aria: `Delete row ${i + 1}`, onClick: () => { rows.splice(i, 1); touch(); renderAll() } });
      const td = ui.element('td'); td.append(del); tr.append(td); body.append(tr);
    });
    tableHost.style.maxHeight = '420px'; tableHost.replaceChildren(rows.length ? t : ui.emptyState({ title: 'No rows', text: 'Add a row or import a CSV file.', iconName: 'table' }));
  }
  function renderChart() {
    const pts = valid();
    chartHost.replaceChildren(pts.length ? scatterChart({ points: pts }) : ui.element('p', 'Nothing to plot yet.', 'muted'));
  }
  function renderAll() { renderStats(); renderTable(); renderChart(); renderStatus() }

  async function persist() {
    const ok = valid();
    if (ok.length !== rows.length) { ui.notify('Fix or remove invalid rows before saving', 'danger'); return }
    try { saved = await ui.api('rows', { method: 'PUT', body: ok }); rows = saved.map(r => ({ ...r })); dirty = false; renderAll(); ui.notify(`Dataset saved · ${saved.length} rows`, 'success') }
    catch (e) { ui.notify(e.message, 'danger') }
  }
  file.onchange = async () => {
    const f = file.files[0]; if (!f) return;
    const parsed = parseCsv(await f.text());
    if (!parsed.length) ui.notify('No numeric "x,y" rows found in that file', 'danger');
    else { rows = parsed; touch(); renderAll(); ui.notify(`Imported ${parsed.length} rows — review, then save`) }
    file.value = '';
  };
  renderAll();
}
