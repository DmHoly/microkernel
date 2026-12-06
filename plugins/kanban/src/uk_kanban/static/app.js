const COLUMNS = [['todo', 'To do'], ['doing', 'In progress'], ['done', 'Done']];
const PRIORITY = { high: ['High', 'danger'], medium: ['Medium', 'warning'], low: ['Low', 'info'] };

export async function mount(root, ui) {
  const board = ui.element('div', undefined, 'board');
  const style = document.createElement('style');
  style.textContent = `
    [data-module=kanban] .board{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:var(--space-4);align-items:start}
    [data-module=kanban] .col{background:var(--surface-2);border-radius:var(--radius-lg);padding:var(--space-3);display:grid;gap:var(--space-2);align-content:start;min-height:160px;border:2px solid transparent;transition:border-color var(--dur-fast) var(--ease),background var(--dur-fast) var(--ease)}
    [data-module=kanban] .col.over{border-color:var(--primary);background:var(--primary-soft)}
    [data-module=kanban] .col h2{margin:2px 6px 4px;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);display:flex;justify-content:space-between;font-weight:600}
    [data-module=kanban] .task{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:var(--space-3);display:grid;gap:10px;box-shadow:var(--shadow-1);font-size:14px;cursor:grab;transition:box-shadow var(--dur-fast) var(--ease)}
    [data-module=kanban] .task:hover{box-shadow:var(--shadow-2)}
    [data-module=kanban] .task.dragging{opacity:.5}
    [data-module=kanban] .task .m{display:flex;align-items:center;gap:6px}
    [data-module=kanban] .task .m .spacer{flex:1}`;
  root.append(style, ui.pageHeader({ title: 'Kanban', description: 'Drag cards between columns, or use the arrow buttons.' }), board);

  async function move(id, status) {
    try { await ui.api(`tasks/${id}`, { method: 'PATCH', body: { status } }); await refresh() } catch (e) { ui.notify(e.message, 'danger') }
  }
  function card(task, i) {
    const c = ui.element('div', undefined, 'task'); c.draggable = true; c.dataset.id = task.id;
    c.addEventListener('dragstart', e => { e.dataTransfer.setData('text/plain', task.id); e.dataTransfer.effectAllowed = 'move'; c.classList.add('dragging') });
    c.addEventListener('dragend', () => c.classList.remove('dragging'));
    const meta = ui.element('div', undefined, 'm'); meta.append(ui.badge(...PRIORITY[task.priority ?? 'medium']), ui.element('span', undefined, 'spacer'));
    if (i > 0) meta.append(ui.button('', { iconName: 'arrow-left', variant: 'ghost', small: true, aria: `Move “${task.title}” to ${COLUMNS[i - 1][1]}`, onClick: () => move(task.id, COLUMNS[i - 1][0]) }));
    if (i < COLUMNS.length - 1) meta.append(ui.button('', { iconName: 'arrow-right', variant: 'ghost', small: true, aria: `Move “${task.title}” to ${COLUMNS[i + 1][1]}`, onClick: () => move(task.id, COLUMNS[i + 1][0]) }));
    c.append(ui.element('span', task.title), meta); return c;
  }
  async function refresh() {
    const tasks = await ui.api('tasks'); board.replaceChildren();
    if (!tasks.length) { board.replaceChildren(ui.emptyState({ title: 'The board is empty', text: 'Create tasks in the Projects module; they appear here.', iconName: 'kanban' })); return }
    COLUMNS.forEach(([status, label], i) => {
      const col = ui.element('div', undefined, 'col'), mine = tasks.filter(t => t.status === status);
      col.dataset.status = status; col.append(ui.element('h2', label)); col.firstChild.append(ui.element('span', String(mine.length)));
      col.addEventListener('dragover', e => { e.preventDefault(); col.classList.add('over') });
      col.addEventListener('dragleave', () => col.classList.remove('over'));
      col.addEventListener('drop', e => { e.preventDefault(); col.classList.remove('over'); const id = e.dataTransfer.getData('text/plain'); if (id && tasks.find(t => t.id === id)?.status !== status) move(id, status) });
      for (const t of mine) col.append(card(t, i));
      board.append(col);
    });
  }
  await refresh();
  return () => style.remove();
}
