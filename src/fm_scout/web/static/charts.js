// Graphiques SVG : traits fins, extrémités arrondies de 4px, grille discrète, infobulle au survol.
import { s, h, num, showTip, hideTip } from "./ui.js";

const fill = (color) => ({ style: `fill:${color}` });

function roundedBar(x, y, w, hgt, r = 4) {
  // Arrondi côté valeur seulement, carré sur la ligne de base.
  w = Math.max(w, 0.5);
  const rr = Math.min(r, w, hgt / 2);
  return `M${x},${y}h${w - rr}a${rr},${rr} 0 0 1 ${rr},${rr}v${hgt - 2 * rr}a${rr},${rr} 0 0 1 -${rr},${rr}h-${w - rr}z`;
}

/** Barres horizontales de score avec une ligne de référence. rows: {label, value, color, tip} */
export function scoreBars(rows, reference, { min = 40, max = 90, labelWidth = 104 } = {}) {
  const W = 360, rowH = 28, top = 24, bottom = 22;
  const H = top + rows.length * rowH + bottom;
  const x0 = labelWidth, x1 = W - 46;
  const x = (v) => x0 + ((Math.min(Math.max(v, min), max) - min) / (max - min)) * (x1 - x0);
  const svg = s("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": rows.map((r) => `${r.label} ${num(r.value, 1)}`).join(", ") + (reference ? `, référence ${num(reference, 1)}` : "") });
  for (let t = min; t <= max; t += 10) {
    svg.append(s("line", { class: "grid", x1: x(t), x2: x(t), y1: top - 6, y2: H - bottom }));
    svg.append(s("text", { x: x(t), y: H - 6, "text-anchor": "middle" }, String(t)));
  }
  svg.append(s("line", { class: "axis", x1: x0, x2: x0, y1: top - 6, y2: H - bottom }));
  rows.forEach((r, i) => {
    const y = top + i * rowH + 7, bh = 14;
    svg.append(s("text", { x: 0, y: y + 11, style: "fill:var(--ink-2);font-size:12px" }, r.label));
    if (r.value === null || r.value === undefined) {
      svg.append(s("text", { x: x0 + 8, y: y + 11, style: "fill:var(--ink-3)" }, "personne"));
      return;
    }
    const bar = s("path", { d: roundedBar(x0, y, x(r.value) - x0, bh), ...fill(r.color || "var(--series-1)") });
    svg.append(bar);
    svg.append(s("text", { x: W, y: y + 11, "text-anchor": "end", class: "num", style: "fill:var(--ink);font-weight:650;font-size:12px" }, num(r.value, 1)));
    const hit = s("rect", { class: "hit", x: 0, y: y - 6, width: W, height: rowH, tabindex: 0 });
    const show = (e) => showTip(e.clientX ?? hit.getBoundingClientRect().right, e.clientY ?? hit.getBoundingClientRect().top,
      r.tip || r.label, [{ value: num(r.value, 1), label: "score", color: r.color || "var(--series-1)" },
        ...(reference ? [{ value: `${r.value >= reference ? "+" : ""}${num(r.value - reference, 1)}`, label: "vs référence" }] : [])]);
    hit.addEventListener("pointermove", show);
    hit.addEventListener("focus", show);
    hit.addEventListener("pointerleave", hideTip);
    hit.addEventListener("blur", hideTip);
    svg.append(hit);
  });
  if (reference) {
    const rx = x(reference);
    svg.append(s("line", { x1: rx, x2: rx, y1: top - 8, y2: H - bottom, style: "stroke:var(--ink);stroke-width:2" }));
    svg.append(s("text", { x: rx, y: top - 11, "text-anchor": "middle", style: "fill:var(--ink);font-weight:600" }, `Réf. ${num(reference, 1)}`));
  }
  return svg;
}

/** Barres horizontales de montants (salaires) : la ligne mise en avant en couleur 2, une ligne de repère. */
export function amountBars(rows, { reference = null, refLabel = "", format = (v) => String(v) } = {}) {
  const W = 520, rowH = 22, top = 22, bottom = 8, labelWidth = 150;
  const H = top + rows.length * rowH + bottom;
  const max = Math.max(...rows.map((r) => r.value), reference || 0) * 1.05 || 1;
  const x0 = labelWidth, x1 = W - 70;
  const x = (v) => x0 + (v / max) * (x1 - x0);
  const svg = s("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": rows.map((r) => `${r.label} ${format(r.value)}`).join(", ") });
  rows.forEach((r, i) => {
    const y = top + i * rowH + 4, bh = 13;
    const color = r.highlight ? "var(--series-2)" : "var(--series-1)";
    svg.append(s("text", { x: labelWidth - 8, y: y + 10, "text-anchor": "end",
      style: `fill:${r.highlight ? "var(--ink)" : "var(--ink-2)"};font-size:12px;font-weight:${r.highlight ? 650 : 400}` }, r.label));
    svg.append(s("path", { d: roundedBar(x0, y, x(r.value) - x0, bh), ...fill(color), style: `fill:${color};opacity:${r.highlight ? 1 : 0.55}` }));
    svg.append(s("text", { x: W, y: y + 10, "text-anchor": "end", class: "num",
      style: `fill:var(--ink);font-size:12px;font-weight:${r.highlight ? 650 : 500}` }, format(r.value)));
    const hit = s("rect", { class: "hit", x: 0, y: y - 4, width: W, height: rowH, tabindex: 0 });
    const show = (e) => showTip(e.clientX ?? hit.getBoundingClientRect().right, e.clientY ?? hit.getBoundingClientRect().top,
      r.label, [{ value: format(r.value), label: "par semaine", color }]);
    hit.addEventListener("pointermove", show);
    hit.addEventListener("focus", show);
    hit.addEventListener("pointerleave", hideTip);
    hit.addEventListener("blur", hideTip);
    svg.append(hit);
  });
  if (reference) {
    const rx = x(reference);
    svg.append(s("line", { x1: rx, x2: rx, y1: top - 6, y2: H - bottom, style: "stroke:var(--ink);stroke-width:2;stroke-dasharray:4 3" }));
    svg.append(s("text", { x: rx, y: top - 9, "text-anchor": "middle", style: "fill:var(--ink);font-weight:600;font-size:11px" }, refLabel));
  }
  return svg;
}

/** Radar 0-20. axes: [{label, values:[...par série]}], series: [{name, color}] */
export function radar(axes, series, { max = 20, size = 320 } = {}) {
  const pad = 62, R = (size - pad * 2) / 2, cx = size / 2, cy = size / 2;
  const n = axes.length;
  const pt = (i, v) => {
    const a = -Math.PI / 2 + (i * 2 * Math.PI) / n;
    const r = (Math.max(0, Math.min(v ?? 0, max)) / max) * R;
    return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  };
  const svg = s("svg", { class: "chart", viewBox: `0 0 ${size} ${size}`, role: "img",
    "aria-label": axes.map((a) => `${a.label} ${a.values.map((v) => num(v, 1)).join(" / ")}`).join(", ") });
  for (const ring of [5, 10, 15, 20]) {
    const d = axes.map((_, i) => pt(i, ring)).map(([x, y], i) => `${i ? "L" : "M"}${x},${y}`).join("") + "Z";
    svg.append(s("path", { d, class: "grid", style: "fill:none" }));
  }
  axes.forEach((a, i) => {
    const [x, y] = pt(i, max);
    svg.append(s("line", { class: "grid", x1: cx, y1: cy, x2: x, y2: y }));
    const [lx, ly] = pt(i, max * 1.2);
    const anchor = Math.abs(lx - cx) < 8 ? "middle" : lx > cx ? "start" : "end";
    svg.append(s("text", { x: lx, y: ly + 4, "text-anchor": anchor, style: "fill:var(--ink-2);font-size:11px" }, a.label));
  });
  series.forEach((se, k) => {
    const pts = axes.map((a, i) => pt(i, a.values[k]));
    const d = pts.map(([x, y], i) => `${i ? "L" : "M"}${x},${y}`).join("") + "Z";
    svg.append(s("path", { d, style: `fill:${se.color};fill-opacity:0.12;stroke:${se.color};stroke-width:2;stroke-linejoin:round` }));
  });
  series.forEach((se, k) => {
    axes.forEach((a, i) => {
      const [x, y] = pt(i, a.values[k]);
      svg.append(s("circle", { cx: x, cy: y, r: 4, style: `fill:${se.color};stroke:var(--surface-1);stroke-width:2` }));
    });
  });
  // Zones de survol par axe (secteur entier) : toutes les séries à la fois.
  axes.forEach((a, i) => {
    const a0 = -Math.PI / 2 + ((i - 0.5) * 2 * Math.PI) / n, a1 = -Math.PI / 2 + ((i + 0.5) * 2 * Math.PI) / n;
    const rr = R * 1.1;
    const d = `M${cx},${cy}L${cx + rr * Math.cos(a0)},${cy + rr * Math.sin(a0)}A${rr},${rr} 0 0 1 ${cx + rr * Math.cos(a1)},${cy + rr * Math.sin(a1)}Z`;
    const hit = s("path", { d, class: "hit", tabindex: 0 });
    const show = (e) => showTip(e.clientX ?? hit.getBoundingClientRect().right, e.clientY ?? hit.getBoundingClientRect().top,
      a.label, series.map((se, k) => ({ value: num(a.values[k], 1), label: se.name, color: se.color })));
    hit.addEventListener("pointermove", show);
    hit.addEventListener("focus", show);
    hit.addEventListener("pointerleave", hideTip);
    hit.addEventListener("blur", hideTip);
    svg.append(hit);
  });
  const wrap = h("div", {});
  if (series.length > 1) {
    wrap.append(h("div", { class: "legend", style: { marginBottom: "6px" } },
      series.map((se) => h("span", {}, h("i", { style: { background: se.color } }), se.name))));
  }
  wrap.append(svg);
  return wrap;
}

/** Courbe dans le temps avec réticule. points: [{label, value, detail}] */
export function lineChart(points, { min = null, max = null, unit = "", name = "" } = {}) {
  const W = 440, H = 190, L = 34, Rr = 40, T = 12, B = 24;
  const vals = points.map((p) => p.value).filter((v) => v !== null && v !== undefined);
  const lo = min ?? Math.floor(Math.min(...vals) - 0.3), hi = max ?? Math.ceil(Math.max(...vals) + 0.3);
  const x = (i) => L + (points.length === 1 ? (W - L - Rr) / 2 : (i * (W - L - Rr)) / (points.length - 1));
  const y = (v) => T + (1 - (v - lo) / (hi - lo || 1)) * (H - T - B);
  const svg = s("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `${name} : ` + points.map((p) => `${p.label} ${num(p.value, 2)}`).join(", ") });
  const step = (hi - lo) / 4;
  for (let k = 0; k <= 4; k++) {
    const v = lo + k * step;
    svg.append(s("line", { class: "grid", x1: L, x2: W - Rr, y1: y(v), y2: y(v) }));
    svg.append(s("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end", class: "num" }, num(v, 1)));
  }
  points.forEach((p, i) => svg.append(s("text", { x: x(i), y: H - 6, "text-anchor": "middle" }, p.label)));
  const valid = points.map((p, i) => [p, i]).filter(([p]) => p.value !== null && p.value !== undefined);
  if (valid.length) {
    const line = valid.map(([p, i], k) => `${k ? "L" : "M"}${x(i)},${y(p.value)}`).join("");
    const area = `${line}L${x(valid[valid.length - 1][1])},${H - B}L${x(valid[0][1])},${H - B}Z`;
    svg.append(s("path", { d: area, style: "fill:var(--series-1);fill-opacity:0.1" }));
    svg.append(s("path", { d: line, style: "fill:none;stroke:var(--series-1);stroke-width:2;stroke-linejoin:round;stroke-linecap:round" }));
    valid.forEach(([p, i]) => svg.append(s("circle", { cx: x(i), cy: y(p.value), r: 4, style: "fill:var(--series-1);stroke:var(--surface-1);stroke-width:2" })));
    const [lp, li] = valid[valid.length - 1];
    svg.append(s("text", { x: x(li) + 8, y: y(lp.value) + 4, style: "fill:var(--ink);font-weight:650" }, num(lp.value, 2)));
  }
  const cross = s("line", { x1: 0, x2: 0, y1: T, y2: H - B, style: "stroke:var(--axis);stroke-width:1;opacity:0" });
  svg.append(cross);
  const overlay = s("rect", { class: "hit", x: L, y: T, width: W - L - Rr, height: H - T - B });
  overlay.addEventListener("pointermove", (e) => {
    const box = svg.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    let best = 0;
    points.forEach((_, i) => { if (Math.abs(x(i) - px) < Math.abs(x(best) - px)) best = i; });
    cross.setAttribute("x1", x(best)); cross.setAttribute("x2", x(best)); cross.style.opacity = 1;
    const p = points[best];
    showTip(e.clientX, e.clientY, p.label, [{ value: `${num(p.value, 2)}${unit}`, label: name, color: "var(--series-1)" },
      ...(p.detail || []).map((d) => ({ value: d.value, label: d.label }))]);
  });
  overlay.addEventListener("pointerleave", () => { cross.style.opacity = 0; hideTip(); });
  svg.append(overlay);
  return svg;
}
