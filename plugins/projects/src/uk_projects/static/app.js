const PRIORITY = { high: ['High', 'danger'], medium: ['Medium', 'warning'], low: ['Low', 'info'] };
const STATUS = { todo: ['To do', ''], doing: ['In progress', 'primary'], done: ['Done', 'success'] };

export async function mount(root, ui) {
  const stats = ui.element('div', undefined, 'grid'), listHost = ui.element('div');
  const form = ui.element('form', undefined, 'row'), input = ui.element('input'), priority = ui.element('select');
  input.required = true; input.maxLength = 200; input.placeholder = 'Describe the task…'; input.setAttribute('aria-label', 'New task'); input.style.flex = '1'; input.style.minWidth = '220px';
  priority.setAttribute('aria-label', 'Priority');
  for (const k of ['low', 'medium', 'high']) { const o = ui.element('option', PRIORITY[k][0]); o.value = k; o.selected = k === 'medium'; priority.append(o) }
  form.append(input, priority, ui.button('Add task', { iconName: 'plus', submit: true }));
  const create = ui.card('New task'); create.append(form);
  const tasksCard = ui.element('section', undefined, 'card flush'), head = ui.element('div', undefined, 'card-head'); head.append(ui.element('h2', 'Tasks')); tasksCard.append(head, listHost);
  root.append(ui.pageHeader({ title: 'Projects', description: 'Plan the work; the Kanban leaf moves it forward.' }), stats, create, tasksCard);

  async function refresh() {
    const tasks = await ui.api('tasks'), done = tasks.filter(t => t.status === 'done').length, doing = tasks.filter(t => t.status === 'doing').length;
    const pct = tasks.length ? Math.round(100 * done / tasks.length) : 0, bar = ui.element('div', undefined, 'progress'), fill = ui.element('i'); fill.style.width = `${pct}%`; bar.append(fill);
    const progress = ui.stat({ label: 'Progress', value: `${pct}%` }); progress.append(bar);
    stats.replaceChildren(ui.stat({ label: 'Tasks', value: String(tasks.length) }), ui.stat({ label: 'In progress', value: String(doing) }), progress);
    listHost.replaceChildren(tasks.length
      ? ui.table([{ label: 'Task', key: 'title' }, { label: 'Priority', render: t => ui.badge(...PRIORITY[t.priority ?? 'medium']) }, { label: 'Status', render: t => ui.badge(...STATUS[t.status]) }], tasks)
      : ui.emptyState({ title: 'No tasks yet', text: 'Create your first task above to see it appear here and on the board.' }));
  }
  form.onsubmit = async e => {
    e.preventDefault();
    try { await ui.api('tasks', { method: 'POST', body: { title: input.value, priority: priority.value } }); input.value = ''; await refresh(); ui.notify('Task added', 'success') }
    catch (err) { ui.notify(err.message, 'danger') }
  };
  await refresh();
}
