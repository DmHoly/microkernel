import { barChart } from '/modules/data/components/chart.js';

export async function mount(root, ui) {
  const s = await ui.api('summary'), n = v => (v === null ? '–' : (+v.toFixed(2)).toString());
  const download = () => {
    const rows = [['metric', 'value'], ['count', s.count], ['mean_y', s.mean_y], ['min_y', s.min_y], ['max_y', s.max_y], ['stdev_y', s.stdev_y]];
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([rows.map(r => r.join(',')).join('\n')], { type: 'text/csv' }));
    a.download = 'summary.csv'; a.click(); URL.revokeObjectURL(a.href); ui.notify('Summary exported', 'success');
  };
  root.append(ui.pageHeader({ title: 'Reporting', description: 'Summary statistics of the shared dataset.', actions: [ui.button('Export CSV', { iconName: 'download', variant: 'secondary', small: true, onClick: download })] }));
  if (!s.count) { root.append(ui.emptyState({ title: 'Nothing to report', text: 'The dataset is empty. Add observations in the Data workspace.', iconName: 'report' })); return }

  const stats = ui.element('div', undefined, 'grid');
  stats.append(ui.stat({ label: 'Observations', value: String(s.count) }), ui.stat({ label: 'Mean y', value: n(s.mean_y) }),
    ui.stat({ label: 'Range y', value: `${n(s.min_y)} – ${n(s.max_y)}` }), ui.stat({ label: 'Std dev y', value: n(s.stdev_y) }));
  const dist = ui.card('Distribution of y');
  dist.append(barChart({ bars: s.histogram.map(b => ({ label: n(b.from), value: b.count })), unit: ' obs.' }));
  const table = ui.element('section', undefined, 'card flush'), head = ui.element('div', undefined, 'card-head');
  head.append(ui.element('h2', 'Summary')); table.append(head, ui.table([{ label: 'Metric', key: 'k' }, { label: 'Value', key: 'v', numeric: true }],
    [{ k: 'count', v: s.count }, { k: 'mean_y', v: n(s.mean_y) }, { k: 'min_y', v: n(s.min_y) }, { k: 'max_y', v: n(s.max_y) }, { k: 'stdev_y', v: n(s.stdev_y) }]));
  const layout = ui.element('div', undefined, 'grid wide'); layout.append(dist, table);
  root.append(stats, layout);
}
