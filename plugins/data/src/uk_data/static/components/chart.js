/* Chart components of the `data` branch. Public contract for its leaves:
     import { scatterChart, barChart, sparkline } from '/modules/data/components/chart.js'
   They are drawn in SVG and colored only with Core tokens (--series-*, --grid, --axis, --text, --muted). */
const NS = 'http://www.w3.org/2000/svg';
const svg = (tag, attrs = {}, ...kids) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  e.append(...kids); return e;
};
const text = (t, attrs) => { const e = svg('text', attrs); e.textContent = t; return e };

/** "Nice" axis: returns { lo, hi, ticks } covering [min, max] with round steps. */
export function niceScale(min, max, count = 5, integer = false) {
  if (min === max) { min -= 1; max += 1 }
  const raw = (max - min) / count, mag = 10 ** Math.floor(Math.log10(raw)), f = raw / mag;
  let step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * mag;
  if (integer) step = Math.max(1, Math.ceil(step));
  const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step, ticks = [];
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(+v.toFixed(10));
  return { lo, hi, ticks };
}
const fmt = v => Math.abs(v) >= 1000 ? v.toLocaleString('en') : String(+v.toFixed(2));

/** Redraw `build(width)` whenever the container width changes, so text keeps its true size. */
function responsive(build, initial) {
  const host = document.createElement('div'); let last = 0;
  host.append(build(initial));
  new ResizeObserver(([entry]) => {
    const w = Math.round(entry.contentRect.width);
    if (w > 0 && Math.abs(w - last) > 1) { last = w; host.replaceChildren(build(Math.max(w, 300))) }
  }).observe(host);
  return host;
}

function frame(width, height, label) {
  const wrap = document.createElement('div'); wrap.style.position = 'relative';
  const tip = document.createElement('div');
  tip.style.cssText = 'position:absolute;pointer-events:none;z-index:2;padding:6px 10px;border-radius:8px;font:600 12px var(--font);background:var(--surface);color:var(--text);border:1px solid var(--border-strong);box-shadow:var(--shadow-2);white-space:nowrap;transform:translate(-50%,-120%);display:none';
  const root = svg('svg', { viewBox: `0 0 ${width} ${height}`, class: 'chart', role: 'img', 'aria-label': label });
  wrap.append(root, tip);
  const show = (el, html) => {
    const r = root.getBoundingClientRect(), b = el.getBoundingClientRect(), w = wrap.getBoundingClientRect();
    tip.textContent = html; tip.style.display = 'block';
    tip.style.left = `${b.left - w.left + b.width / 2}px`; tip.style.top = `${b.top - w.top}px`;
  };
  const hide = () => { tip.style.display = 'none' };
  return { wrap, root, show, hide };
}

/** Scatter plot with an optional regression line. points: [{x, y}], fit: {slope, intercept}. */
export function scatterChart(options) { return responsive(w => drawScatter(options, w), 640) }
function drawScatter({ points, fit, height = 300, xLabel = 'x', yLabel = 'y' }, width) {
  const m = { l: 52, r: 16, t: 12, b: 36 };
  const { wrap, root, show, hide } = frame(width, height, `Scatter plot of ${points.length} observations${fit ? ' with a linear fit' : ''}`);
  const xs = points.map(p => p.x), ys = points.map(p => p.y);
  const X = niceScale(Math.min(...xs, 0), Math.max(...xs), 6), Y = niceScale(Math.min(...ys, 0), Math.max(...ys), 5);
  const px = v => m.l + (v - X.lo) / (X.hi - X.lo) * (width - m.l - m.r), py = v => height - m.b - (v - Y.lo) / (Y.hi - Y.lo) * (height - m.t - m.b);
  for (const t of Y.ticks) root.append(svg('line', { x1: m.l, x2: width - m.r, y1: py(t), y2: py(t), stroke: 'var(--grid)' }), text(fmt(t), { x: m.l - 8, y: py(t) + 4, 'text-anchor': 'end' }));
  for (const t of X.ticks) root.append(text(fmt(t), { x: px(t), y: height - m.b + 18, 'text-anchor': 'middle' }));
  root.append(svg('line', { x1: m.l, x2: width - m.r, y1: py(Y.lo), y2: py(Y.lo), stroke: 'var(--axis)' }),
    text(xLabel, { x: width - m.r, y: height - 4, 'text-anchor': 'end' }), text(yLabel, { x: 4, y: m.t + 4 }));
  if (fit) {
    root.append(svg('line', { x1: px(X.lo), y1: py(fit.slope * X.lo + fit.intercept), x2: px(X.hi), y2: py(fit.slope * X.hi + fit.intercept), stroke: 'var(--text)', 'stroke-width': 2, 'stroke-linecap': 'round' }));
  }
  for (const p of points) {
    const c = svg('circle', { cx: px(p.x), cy: py(p.y), r: 5, fill: 'var(--series-1)', stroke: 'var(--surface)', 'stroke-width': 2, tabindex: 0 });
    c.append(svg('title', {}, `${xLabel} ${fmt(p.x)}, ${yLabel} ${fmt(p.y)}`));
    const on = () => { c.setAttribute('r', 7); show(c, `${xLabel} ${fmt(p.x)} · ${yLabel} ${fmt(p.y)}`) }, off = () => { c.setAttribute('r', 5); hide() };
    c.addEventListener('pointerenter', on); c.addEventListener('pointerleave', off); c.addEventListener('focus', on); c.addEventListener('blur', off);
    root.append(c);
  }
  return wrap;
}

/** Vertical bars. bars: [{label, value}]. */
export function barChart(options) { return responsive(w => drawBars(options, w), 640) }
function drawBars({ bars, height = 260, unit = '' }, width) {
  const m = { l: 40, r: 8, t: 12, b: 44 };
  const { wrap, root, show, hide } = frame(width, height, `Bar chart of ${bars.length} bins`);
  const Y = niceScale(0, Math.max(...bars.map(b => b.value), 1), 4, true), py = v => height - m.b - (v - Y.lo) / (Y.hi - Y.lo) * (height - m.t - m.b);
  const slot = (width - m.l - m.r) / bars.length, bw = Math.min(slot - 6, 56);
  for (const t of Y.ticks) root.append(svg('line', { x1: m.l, x2: width - m.r, y1: py(t), y2: py(t), stroke: 'var(--grid)' }), text(fmt(t), { x: m.l - 8, y: py(t) + 4, 'text-anchor': 'end' }));
  bars.forEach((b, i) => {
    const x = m.l + i * slot + (slot - bw) / 2, h = Math.max(py(0) - py(b.value), b.value ? 2 : 0);
    const r = svg('path', { d: `M${x},${py(0)}V${py(0) - h + 4}Q${x},${py(0) - h} ${x + 4},${py(0) - h}H${x + bw - 4}Q${x + bw},${py(0) - h} ${x + bw},${py(0) - h + 4}V${py(0)}Z`, fill: 'var(--series-1)', tabindex: 0 });
    r.append(svg('title', {}, `${b.label}: ${fmt(b.value)}${unit}`));
    const on = () => { r.setAttribute('opacity', .8); show(r, `${b.label} · ${fmt(b.value)}${unit}`) }, off = () => { r.removeAttribute('opacity'); hide() };
    r.addEventListener('pointerenter', on); r.addEventListener('pointerleave', off); r.addEventListener('focus', on); r.addEventListener('blur', off);
    root.append(r, text(b.label, { x: x + bw / 2, y: height - m.b + 18, 'text-anchor': 'middle' }));
  });
  root.append(svg('line', { x1: m.l, x2: width - m.r, y1: py(0), y2: py(0), stroke: 'var(--axis)' }));
  return wrap;
}

/** Tiny trend line for stat tiles. */
export function sparkline(values, { width = 120, height = 32 } = {}) {
  const lo = Math.min(...values), hi = Math.max(...values), span = hi - lo || 1;
  const d = values.map((v, i) => `${i ? 'L' : 'M'}${(i / Math.max(values.length - 1, 1) * (width - 4) + 2).toFixed(1)},${(height - 4 - (v - lo) / span * (height - 8)).toFixed(1)}`).join('');
  return svg('svg', { viewBox: `0 0 ${width} ${height}`, width, height, 'aria-hidden': 'true' }, svg('path', { d, fill: 'none', stroke: 'var(--series-1)', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
}
