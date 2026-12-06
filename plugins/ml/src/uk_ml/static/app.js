import { scatterChart } from '/modules/data/components/chart.js';

export async function mount(root, ui) {
  const fit = await ui.api('fit').catch(e => ({ error: e.message }));
  if (fit.error) {
    root.append(ui.pageHeader({ title: 'Regression', description: 'Least-squares line through the shared dataset.' }),
      ui.emptyState({ title: 'Not enough data to fit', text: `${fit.error}. Add observations in the Data workspace.`, iconName: 'trend' }));
    return;
  }
  const sign = fit.intercept < 0 ? '−' : '+', f = v => (+v.toFixed(3)).toString();
  const equation = `y = ${f(fit.slope)}·x ${sign} ${f(Math.abs(fit.intercept))}`;
  const quality = fit.r2 >= 0.95 ? ['Excellent fit', 'success', 'circle-check'] : fit.r2 >= 0.7 ? ['Reasonable fit', 'info', 'info'] : ['Weak fit', 'warning', 'warn'];

  root.append(ui.pageHeader({ title: 'Regression', description: 'Least-squares line through the shared dataset.' }));
  const stats = ui.element('div', undefined, 'grid');
  stats.append(
    ui.stat({ label: 'Slope', value: f(fit.slope) }),
    ui.stat({ label: 'Intercept', value: f(fit.intercept) }),
    ui.stat({ label: 'R²', value: f(fit.r2), tone: { text: quality[0], kind: quality[1], icon: quality[2] } }),
    ui.stat({ label: 'Samples', value: String(fit.samples) }));
  root.append(stats);

  const chart = ui.card(), head = ui.element('div', undefined, 'card-head'), title = ui.element('div');
  title.append(ui.element('h2', 'Fit'), ui.element('p', `${equation} · n = ${fit.samples}`));
  head.append(title, ui.element('span', undefined, 'spacer'), ui.badge('leaf · ml', 'branch'));
  const legend = ui.element('div', undefined, 'legend');
  legend.innerHTML = '<span><i style="background:var(--series-1)"></i>Observations</span><span><i style="background:var(--text);height:2px;border-radius:0;vertical-align:3px"></i>Linear fit</span>';
  chart.append(head, scatterChart({ points: fit.points, fit }), legend);

  const predict = ui.card('Predict'), form = ui.element('form', undefined, 'row'), input = ui.element('input');
  input.type = 'number'; input.step = 'any'; input.required = true; input.placeholder = 'x value'; input.setAttribute('aria-label', 'x value to predict');
  const out = ui.element('p', 'Enter an x value to get ŷ.', 'muted'); out.setAttribute('aria-live', 'polite');
  form.append(input, ui.button('Predict', { iconName: 'trend', submit: true }));
  form.onsubmit = async e => {
    e.preventDefault();
    try { const r = await ui.api(`predict?x=${encodeURIComponent(input.value)}`); out.replaceChildren(document.createTextNode('ŷ = '), ui.element('b', f(r.y))); out.className = '' }
    catch (err) { ui.notify(err.message, 'danger') }
  };
  predict.append(form, out);
  const layout = ui.element('div', undefined, 'grid wide'); layout.append(chart, predict); root.append(layout);
}
