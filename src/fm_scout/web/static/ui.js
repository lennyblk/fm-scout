// Briques d'interface. Les données (noms, clubs) passent toujours par textContent, jamais par innerHTML.

export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  setProps(el, props);
  append(el, children);
  return el;
}

const SVG_NS = "http://www.w3.org/2000/svg";
export function s(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v);
  }
  append(el, children);
  return el;
}

function setProps(el, props) {
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else if (k === "dataset") Object.assign(el.dataset, v);
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k in el && typeof v !== "string") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
}

function append(el, children) {
  for (const c of children.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
}

// ---------- Libellés ----------
export const POS_FR = {
  GK: "GB", DR: "DD", DC: "DC", DL: "DG", WBR: "PD", WBL: "PG", DM: "MDC", MR: "MD", MC: "MC",
  ML: "MG", AMR: "MOD", AMC: "MOC", AML: "MOG", ST: "BU",
};
export const POS_NAME = {
  GK: "Gardien", DR: "Défenseur droit", DC: "Défenseur central", DL: "Défenseur gauche",
  WBR: "Piston droit", WBL: "Piston gauche", DM: "Milieu défensif", MR: "Milieu droit", MC: "Milieu central",
  ML: "Milieu gauche", AMR: "Ailier droit", AMC: "Milieu offensif", AML: "Ailier gauche", ST: "Buteur",
};
const ROLE_FR = {
  gardien: "Gardien", gardien_libero: "Gardien libéro", defenseur_central: "Défenseur central",
  defenseur_relanceur: "Défenseur relanceur", lateral_defensif: "Latéral défensif",
  lateral_offensif: "Latéral offensif", lateral_inverse: "Latéral inversé", sentinelle: "Sentinelle",
  meneur_recule: "Meneur reculé", box_to_box: "Box-to-box", mezzala: "Mezzala", meneur_avance: "Meneur avancé",
  ailier: "Ailier", attaquant_interieur: "Attaquant intérieur", avant_centre_pivot: "Avant-centre pivot",
  attaquant_avance: "Attaquant avancé",
};
export const roleName = (r) => ROLE_FR[r] || (r ? r.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase()) : "—");
export const posFr = (p) => POS_FR[p] || p;
export const STATUS_FR = {
  star_player: "Star de l'équipe", important_player: "Joueur important", regular_starter: "Titulaire régulier",
  squad_player: "Joueur de rotation", impact_sub: "Remplaçant de luxe", fringe_player: "Joueur marginal",
  emergency_backup: "Doublure d'urgence", breakthrough_prospect: "Espoir prometteur",
  future_prospect: "Espoir", youngster: "Jeune", b_team_regular: "Titulaire réserve",
  first_choice_goalkeeper: "Gardien n°1", cup_goalkeeper: "Gardien de coupe", backup: "Remplaçant",
  surplus_to_requirements: "Indésirable",
};

// ---------- Formats ----------
const nf1 = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });
const nf0 = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 });
export const num = (x, d = 0) => (x === null || x === undefined ? "—" : (d ? nf1 : nf0).format(x));
export function money(x) {
  if (x === null || x === undefined) return "—";
  const a = Math.abs(x);
  if (a >= 1e6) return `${nf1.format(x / 1e6)} M€`;
  if (a >= 1e3) return `${nf0.format(x / 1e3)} K€`;
  return `${nf0.format(x)} €`;
}
export const wage = (x) => (x === null || x === undefined ? "—" : `${money(x)}/sem`);
const months = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const monthsLong = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
export function fdate(iso, long = false) {
  if (!iso) return "—";
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return `${d} ${(long ? monthsLong : months)[m - 1]} ${y}`;
}
export const monthName = (iso) => (iso ? monthsLong[Number(iso.slice(5, 7)) - 1] : "");
export function time(iso) {
  if (!iso) return "";
  return iso.slice(11, 16);
}
export const signed = (x, d = 1) => (x === null || x === undefined ? "—" : `${x > 0 ? "+" : ""}${num(x, d)}`);

// ---------- Visuels ----------
function initials(name) {
  const parts = (name || "?").split(/\s+/).filter(Boolean);
  return ((parts[0] || "?")[0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
}

export function avatar(p, size = "") {
  const el = h("span", { class: `avatar ${size}`, "aria-hidden": "true" }, initials(p.name));
  if (p.id || p.player_id) {
    const img = h("img", { alt: "", loading: "lazy", src: `/img/face/${p.id || p.player_id}` });
    img.onerror = () => img.remove();
    el.append(img);
  }
  return el;
}

export function clubLogo(id, size = "") {
  if (!id) return null;
  const img = h("img", { class: `logo ${size}`, alt: "", loading: "lazy", src: `/img/club/${id}` });
  img.onerror = () => img.remove();
  return img;
}

export function flag(nation, codes = {}) {
  if (!nation) return null;
  const code = codes[nation];
  const wrap = h("span", { title: code || "" });
  const img = h("img", { class: "flag", alt: code || "", loading: "lazy", src: `/img/flag/${nation}` });
  img.onerror = () => img.replaceWith(h("span", { class: "flag-code" }, code || ""));
  wrap.append(img);
  return wrap;
}

export const playerHref = (id) => `#/joueur/${id}`;

export function person(p, codes, { sub = true, size = "" } = {}) {
  const id = p.id || p.player_id;
  const details = [];
  if (p.club_id) details.push(clubLogo(p.club_id));
  details.push(h("span", {}, p.club || (p.club === "" ? "Libre" : "")));
  if (p.age) details.push(h("span", { class: "faint" }, `· ${Math.floor(p.age)} ans`));
  const fl = flag(p.nation, codes);
  if (fl) details.push(fl);
  return h("a", { class: "person", href: playerHref(id) },
    avatar({ ...p, id }, size),
    h("span", { class: "who" },
      h("span", { class: "name" }, p.name),
      sub ? h("span", { class: "sub" }, details) : null));
}

export function meter(value, max, { mark = null, thin = false, label = "" } = {}) {
  const pct = Math.max(0, Math.min(100, ((value || 0) / max) * 100));
  const el = h("div", { class: `meter${thin ? " thin" : ""}`, role: "img", "aria-label": label });
  el.append(h("span", { class: "fill", style: { width: `${pct}%` } }));
  if (mark !== null && mark !== undefined) {
    el.append(h("span", { class: "mark", style: { left: `calc(${Math.min(100, (mark / max) * 100)}% - 1px)` } }));
  }
  return el;
}

export function capa(ca, pa) {
  if (ca === null || ca === undefined) return h("span", { class: "faint" }, "—");
  return h("span", { class: "capa", title: `CA ${ca} / PA ${pa ?? "?"}` },
    meter(ca, 200, { mark: pa, thin: true, label: `CA ${ca}, PA ${pa}` }),
    h("span", { class: "num" }, `${num(ca)}`, h("span", { class: "faint" }, ` / ${pa ? num(pa) : "?"}`)));
}

export function chip(text, cls = "") {
  return h("span", { class: `chip ${cls}` }, text);
}

export function tile(label, value, note = null) {
  return h("div", { class: "tile" },
    h("div", { class: "label" }, label),
    h("div", { class: "value" }, value),
    note ? h("div", { class: "note" }, note) : null);
}

// ---------- Infobulle partagée ----------
const tip = () => document.getElementById("tooltip");
export function showTip(x, y, title, rows) {
  const el = tip();
  el.replaceChildren(
    title ? h("div", { class: "tt-title" }, title) : null,
    ...rows.map((r) => h("div", { class: "tt-row" },
      r.color ? h("i", { style: { background: r.color } }) : null,
      h("b", {}, r.value), h("span", { class: "muted" }, r.label || ""))));
  el.classList.add("on");
  const pad = 14;
  const w = el.offsetWidth, hgt = el.offsetHeight;
  let left = x + pad, top = y + pad;
  if (left + w > window.innerWidth - 8) left = x - w - pad;
  if (top + hgt > window.innerHeight - 8) top = y - hgt - pad;
  el.style.left = `${left}px`;
  el.style.top = `${top}px`;
}
export function hideTip() { tip().classList.remove("on"); }

export function tipOn(el, getContent) {
  const show = (e) => {
    const [title, rows] = getContent();
    const r = el.getBoundingClientRect();
    const x = e.clientX ?? r.right, y = e.clientY ?? r.top;
    showTip(x, y, title, rows);
  };
  el.addEventListener("pointermove", show);
  el.addEventListener("focus", show);
  el.addEventListener("pointerleave", hideTip);
  el.addEventListener("blur", hideTip);
  return el;
}

export function toast(text) {
  const el = document.getElementById("toast");
  el.textContent = text;
  el.classList.add("on");
  clearTimeout(toast.t);
  toast.t = setTimeout(() => el.classList.remove("on"), 3500);
}

export function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}
