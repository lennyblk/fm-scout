import {
  h, POS_NAME, STATUS_FR, posFr, roleName, num, money, wage, fdate, monthName, time, signed,
  avatar, clubLogo, flag, person, meter, capa, chip, tile, toast, tipOn, playerHref,
} from "./ui.js";
import { scoreBars, radar, lineChart, amountBars } from "./charts.js";
import { NATION_FR } from "./nations.js";

const main = document.getElementById("main");
const app = { status: null, version: 0, cache: new Map(), search: {}, route: null };

// ---------- Données ----------
async function api(path) {
  const res = await fetch(path);
  let body = {};
  try { body = await res.json(); } catch { /* corps vide */ }
  if (!res.ok) throw new Error(body.error || `Erreur ${res.status}`);
  return body;
}
async function cached(path) {
  if (!app.cache.has(path)) app.cache.set(path, api(path).catch((e) => { app.cache.delete(path); throw e; }));
  return app.cache.get(path);
}
const codes = () => app.status?.nation_codes || {};

// ---------- Synchronisation avec la save ----------
async function poll() {
  try {
    const st = await api("/api/status");
    const previous = app.version;
    app.status = st;
    renderSidebar();
    if (st.version && st.version !== previous) {
      app.version = st.version;
      app.cache.clear();
      if (previous) toast(`Nouvelle sauvegarde chargée · ${time(st.saved_at)}`);
      render(Boolean(previous));
    } else if (!st.version) {
      renderWaiting();
    }
  } catch {
    app.status = { ...(app.status || {}), error: "Serveur FM Scout arrêté. Relance l'application." };
    renderSidebar();
  }
  setTimeout(poll, 2500);
}

function renderSidebar() {
  const st = app.status || {};
  const card = document.getElementById("club-card");
  if (st.club) {
    card.replaceChildren(
      clubLogo(st.club_id, "crest") || avatar({ name: st.club }),
      h("div", {}, h("div", { class: "club-name" }, st.club), h("div", { class: "club-date" }, fdate(st.game_date, true))));
  } else {
    card.replaceChildren(h("div", { class: "muted" }, "Aucune partie chargée"));
  }
  const sync = document.getElementById("sync");
  sync.className = "sync" + (st.loading ? " loading" : st.error && !st.version ? " error" : "");
  const text = st.loading ? ["Lecture de la save…", "≈ 10 secondes"]
    : st.error && !st.version ? ["Problème", st.error]
      : st.version ? ["À jour", `${st.save} · sauvée à ${time(st.saved_at)}`]
        : ["En attente de la save", ""];
  sync.replaceChildren(h("span", { class: "dot" }), h("span", {}, h("strong", {}, text[0]), text[1]));
}

function renderWaiting() {
  const st = app.status || {};
  if (st.error && !st.loading) {
    main.replaceChildren(h("div", { class: "loading-screen" }, h("div", { class: "error-box", style: { maxWidth: "560px", textAlign: "left" } },
      h("strong", {}, "Impossible de lire la save"), h("p", { class: "muted" }, st.error),
      h("p", { class: "faint" }, "Sauvegarde ta partie dans FM : la page se mettra à jour toute seule."))));
  } else {
    main.replaceChildren(h("div", { class: "loading-screen" }, h("div", {}, h("div", { class: "spinner" }),
      h("div", {}, "Lecture de ta sauvegarde FM…"), h("div", { class: "faint" }, "Ça prend une dizaine de secondes."))));
  }
}

// ---------- Routeur ----------
function parseRoute() {
  const parts = location.hash.replace(/^#\/?/, "").split("/");
  return { page: parts[0] || "reco", arg: parts[1] ? decodeURIComponent(parts[1]) : null };
}

async function render(refresh = false) {
  if (!app.version) return renderWaiting();
  const route = parseRoute();
  const same = app.route && app.route.page === route.page && app.route.arg === route.arg;
  app.route = route;
  document.querySelectorAll("#nav a").forEach((a) => a.classList.toggle("active", a.dataset.route === route.page));
  if (refresh && same) main.classList.add("refreshing");
  else main.replaceChildren(h("div", { class: "loading-screen" }, h("div", { class: "spinner" })));
  try {
    const pages = { reco: pageReco, effectif: pageSquad, recherche: pageSearch, joueur: pagePlayer, unites: pageUnits, contrats: pageContracts };
    const view = await (pages[route.page] || pageReco)(route.arg);
    if (parseRoute().page !== route.page || parseRoute().arg !== route.arg) return; // navigation entre-temps
    main.replaceChildren(view);
    if (!refresh || !same) window.scrollTo(0, 0);
  } catch (e) {
    main.replaceChildren(h("div", { class: "error-box" }, h("strong", {}, "Erreur"), h("p", { class: "muted" }, e.message)));
  } finally {
    main.classList.remove("refreshing");
  }
}

window.addEventListener("hashchange", () => render());
document.getElementById("theme-toggle").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
  document.documentElement.dataset.theme = next;
  localStorage.setItem("theme", next);
  render(true);
});

document.getElementById("quit").addEventListener("click", async () => {
  if (!confirm("Arrêter FM Scout ? Relance-le depuis ton Dock ou ton raccourci.")) return;
  try {
    const res = await fetch("/api/shutdown", { method: "POST" });
    if (!res.ok) throw new Error((await res.json()).error);
    main.replaceChildren(h("div", { class: "loading-screen" }, h("div", {}, h("h2", {}, "FM Scout est arrêté"),
      h("p", { class: "muted" }, "Tu peux fermer cet onglet."))));
  } catch (e) { toast(e.message); }
});

// ---------- Tableau triable ----------
function sortableTable(columns, rows, { sort = null, onRow = null, plain = false, onSort = null } = {}) {
  let state = sort || { key: null, dir: -1 };
  const wrap = h("div", { class: "table-wrap" });
  const draw = () => {
    const col = columns.find((c) => c.key === state.key);
    const sorted = col && !onSort ? [...rows].sort((a, b) => {
      const va = col.sort ? col.sort(a) : null, vb = col.sort ? col.sort(b) : null;
      if (va === vb) return 0;
      if (va === null || va === undefined) return 1;
      if (vb === null || vb === undefined) return -1;
      return (va > vb ? 1 : -1) * state.dir;
    }) : rows;
    const head = h("tr", {}, columns.map((c) => {
      const th = h("th", { class: `${c.num ? "num r" : ""} ${c.sort ? "sortable" : ""}`, scope: "col" }, c.label);
      if (c.sort) {
        th.tabIndex = 0;
        if (c.key === state.key) th.setAttribute("aria-sort", state.dir > 0 ? "ascending" : "descending");
        const go = () => { state = { key: c.key, dir: c.key === state.key ? -state.dir : (c.asc ? 1 : -1) }; if (onSort) onSort(state); else draw(); };
        th.addEventListener("click", go);
        th.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } });
      }
      return th;
    }));
    const body = h("tbody", {}, sorted.map((r) => {
      const tr = h("tr", {}, columns.map((c) => h("td", { class: c.num ? "num r" : "" }, c.cell(r))));
      if (onRow && !plain) tr.addEventListener("click", (e) => { if (!e.target.closest("a")) onRow(r); });
      return tr;
    }));
    wrap.replaceChildren(h("table", { class: plain ? "plain" : "" }, h("thead", {}, head), body));
  };
  draw();
  return wrap;
}

const go = (id) => { location.hash = playerHref(id); };
const posChips = (list) => h("span", { class: "chips" }, (list || []).map((p) => chip(posFr(p), "pos")));

// ---------- Recommandations ----------

async function pageReco() {
  const season = 0;  // toujours la saison en cours : le plan des saisons suivantes ne compte pas
  localStorage.removeItem("season");
  const budget = localStorage.getItem("budget") || "";
  const data = await cached(`/api/recommend?season=${season}&budget=${encodeURIComponent(budget)}`);
  const st = app.status;

  const input = h("input", { class: "input", id: "budget", placeholder: `${money(st.budget)} (save) · ex. 11,4M`, value: budget, style: { width: "190px" } });
  const apply = () => { localStorage.setItem("budget", input.value.trim()); render(); };
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") apply(); });
  input.addEventListener("change", () => { if (input.value.trim() !== budget) apply(); });  // sans devoir cliquer OK

  const spentPct = data.budget ? data.spent / data.budget : 0;
  const budgetNote = budget ? "Saisi à la main" : data.budget_month ? `Relevé de fin ${monthName(data.budget_month)} : la save n'en garde qu'un par mois` : "";
  const view = h("div", {},
    h("div", { class: "page-head" },
      h("div", {}, h("h1", {}, "Recommandations"),
        h("p", {}, `${data.club} · ${data.from_planner ? "d'après ton plan d'effectif, onglet saison en cours" : "d'après ton effectif actuel"}`)),
      h("div", { class: "filters", style: { margin: 0 } },
        h("div", { class: "field" }, h("label", { for: "budget" }, "Budget transferts"),
          h("div", { style: { display: "flex", gap: "6px" } }, input,
            h("button", { class: "btn", type: "button", onclick: apply }, "OK"),
            budget ? h("button", { class: "btn ghost", type: "button", onclick: () => { input.value = ""; apply(); } }, "Budget de la save") : null)))),
    h("div", { class: "tiles" },
      tile("Budget transferts", money(data.budget), budgetNote),
      tile("Marge salariale", wage(data.wage_room), "Budget salaires − masse salariale"),
      h("div", { class: "tile" }, h("div", { class: "label" }, "Plan d'achat"),
        h("div", { class: "value" }, money(data.spent)),
        h("div", { style: { marginTop: "8px" } }, meter(data.spent, data.budget || 1, { label: `${Math.round(spentPct * 100)} % du budget` })),
        h("div", { class: "note" }, `${Math.round(spentPct * 100)} % du budget, marge de prix incluse`)),
      tile("Postes à renforcer", String(data.needs.length), data.later.length ? `+ ${data.later.length} moins urgents` : "")));

  if (data.swaps?.length) {
    view.append(h("div", { class: "callout", role: "note" }, h("span", { class: "icon", "aria-hidden": "true" }, "!"),
      h("div", {}, h("strong", {}, "À inverser dans ton plan : ta doublure est meilleure que ton titulaire"),
        h("ul", {}, data.swaps.map((n) => h("li", {}, chip(posFr(n.position), "pos"), " ",
          ` ${placeRoles(n.roles)} : mets `,
          h("a", { class: "name-link", href: playerHref(n.backup.player_id) }, h("strong", {}, n.backup.name)),
          ` (${num(n.backup.score, 1)}, ta doublure) devant `,
          h("a", { class: "name-link", href: playerHref(n.starter.player_id) }, n.starter.name), ` (${num(n.starter.score, 1)}, ton n°1)`))),
        h("div", { class: "muted", style: { fontSize: "12px", marginTop: "6px" } },
          "Dans l'onglet saison en cours du plan d'effectif. Poste à 3 cases (DC, MDC, MC, MOC, BU) : avec un seul joueur à ce poste dans ta tactique, c'est la case du milieu ; avec deux, celles de droite et de gauche."))));
  }

  view.append(h("div", { class: "section-title" }, "Postes prioritaires"));
  const maxPrio = Math.max(1, ...data.needs.map((n) => n.priority));
  view.append(data.needs.length
    ? h("div", { class: "needs" }, data.needs.map((n, i) => needCard(n, i, maxPrio)))
    : h("div", { class: "empty" }, "Rien à renforcer : ton plan d'effectif est au niveau des clubs comparables."));

  const rest = (title, list) => list.length ? h("div", { class: "card", style: { marginTop: "16px" } },
    h("h3", {}, title),
    h("div", { class: "chips" }, list.map((n) => {
      const c = chip(`${posFr(n.position)}${n.priority > 0 ? ` · ${num(n.priority)}` : ""}`, "outline");
      c.tabIndex = 0;
      return tipOn(c, () => [POS_NAME[n.position], [
        { value: n.starter ? n.starter.name : "personne", label: n.starter ? `titulaire · ${num(n.starter.score, 1)}` : "" },
        ...(n.reasons.length ? n.reasons.map((r) => ({ value: "", label: r })) : [{ value: "", label: "au niveau" }])]]);
    }))) : null;
  view.append(h("div", { class: "grid-2" }, rest("Moins urgent", data.later), rest("Rien à signaler", data.ok)));
  return view;
}

// Rôles de la place dans ta tactique (sinon : meilleur rôle de chaque joueur au poste).
const placeRoles = (roles) => roles?.length ? roles.map(roleName).join(" + ") : "meilleur rôle";

function needCard(n, i, maxPrio) {
  const picked = n.candidates.find((c) => c.player_id === n.pick);
  const rows = [
    { label: "Titulaire", value: n.starter?.score, tip: n.starter ? `${n.starter.name} · titulaire` : "Titulaire" },
    { label: "Doublure", value: n.backup?.score, tip: n.backup ? `${n.backup.name} · doublure` : "Doublure" },
  ];
  if (picked) rows.push({ label: "Recrue proposée", value: picked.role_score, color: "var(--series-2)", tip: `${picked.name} · recrue` });
  const holder = (label, p) => h("div", { style: { display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px", padding: "6px 0" } },
    p ? person({ ...p, id: p.player_id, club: label }, codes()) : h("span", { class: "muted" }, `${label} : personne`),
    p ? h("span", { class: "num", style: { fontWeight: 650 } }, num(p.score, 1)) : null);

  return h("article", { class: "card need" },
    h("div", { class: "need-head" },
      h("span", { class: "need-rank" }, String(i + 1)),
      h("div", { class: "need-title" }, chip(posFr(n.position), "pos"), POS_NAME[n.position] || n.position,
        h("span", { class: "muted", style: { fontWeight: 500, fontSize: "14px" } }, ` · ${placeRoles(n.roles)}`)),
      h("div", { class: "need-prio" }, h("span", {}, "Priorité ", h("strong", { style: { color: "var(--ink)" } }, num(n.priority))),
        meter(n.priority, maxPrio, { label: `priorité ${num(n.priority)}` }))),
    h("div", { class: "need-body" },
      h("div", {},
        holder("Titulaire", n.starter), holder("Doublure", n.backup),
        h("div", { style: { marginTop: "10px" } },
          picked ? h("div", { class: "legend", style: { marginBottom: "4px" } },
            h("span", {}, h("i", { class: "box", style: { background: "var(--series-1)" } }), "Ton effectif"),
            h("span", {}, h("i", { class: "box", style: { background: "var(--series-2)" } }), "Recrue proposée")) : null,
          scoreBars(rows, n.reference)),
        n.reasons.length ? h("ul", { class: "reasons" }, n.reasons.map((r) => h("li", {}, r))) : null),
      h("div", {},
        h("div", { class: "card-head" }, h("h3", {}, "Recrues possibles"),
          h("span", { class: "faint", style: { fontSize: "12px" } }, n.candidates[0] ? `comparées à ton ${n.candidates[0].for}` : "")),
        n.candidates.length ? h("div", {},
          h("div", { class: "cand-head" }, h("span", {}, "Joueur"), h("span", {}, "Rôle"), h("span", {}, "Gain"), h("span", {}, "Prix prévu"), h("span", {}, "CA / PA")),
          n.candidates.map((c) => candidateRow(c, c.player_id === n.pick)))
          : h("div", { class: "empty" }, "Aucune recrue réaliste dans ce budget."))));
}

function candidateRow(c, picked) {
  const row = h("div", { class: `cand${picked ? " picked" : ""}`, onclick: (e) => { if (!e.target.closest("a")) go(c.player_id); } },
    h("div", { style: { minWidth: 0 } }, person({ ...c, id: c.player_id }, codes())),
    h("div", {}, h("span", { class: "v" }, num(c.role_score, 1)), h("span", { class: "k" }, roleName(c.role))),
    h("div", {}, h("span", { class: "gain num" }, signed(c.upgrade)),
      c.growth ? h("span", { class: "k" }, `potentiel +${num(c.growth, 1)}`) : null),
    h("div", {}, h("span", { class: "v num" }, money(c.planned_fee)), h("span", { class: "k" }, wage(c.wage_max)),
      picked ? h("span", { class: "badge-plan" }, "Dans le plan") : null),
    h("div", {}, capa(c.ca, c.pa)));
  return row;
}

// ---------- Effectif ----------
const GROUPS = { Tous: null, Gardiens: ["GK"], Défenseurs: ["DC", "DL", "DR", "WBL", "WBR"],
  Milieux: ["DM", "MC", "ML", "MR", "AMC"], Attaquants: ["AML", "AMR", "ST"] };
const LINE_Y = { GK: 91, DR: 70, DC: 78, DL: 70, WBR: 58, WBL: 58, DM: 57, MR: 44, MC: 45, ML: 44, AMR: 28, AMC: 30, AML: 28, ST: 11 };
const SIDE_X = { DR: 87, WBR: 87, MR: 87, AMR: 85, DL: 13, WBL: 13, ML: 13, AML: 15 };
const LINES = [["DR", "DC", "DL", "WBR", "WBL"], ["DM"], ["MR", "MC", "ML"], ["AMR", "AMC", "AML"], ["ST"]];
const shape = (formation) => LINES.map((l) => formation.filter((p) => l.includes(p)).length).filter(Boolean).join("-");

function pitchPositions(formation) {
  // Les doublons d'un poste vont de droite à gauche, comme dans la tactique de FM.
  const count = {}, seen = {};
  formation.forEach((p) => { count[p] = (count[p] || 0) + 1; });
  return formation.map((p) => {
    const k = (seen[p] = (seen[p] || 0) + 1) - 1, n = count[p];
    const x = SIDE_X[p] ?? (n === 1 ? 50 : 50 + (n === 2 ? 17 : 24) * (1 - (2 * k) / (n - 1)));
    return { x, y: LINE_Y[p] ?? 50 };
  });
}

function pitch(data) {
  const lines = h("div", {});
  lines.innerHTML = `<svg class="lines" viewBox="0 0 68 100" preserveAspectRatio="none" aria-hidden="true">
    <rect x="3" y="3" width="62" height="94" rx="1"/><line x1="3" y1="50" x2="65" y2="50"/><circle cx="34" cy="50" r="8"/>
    <rect x="17" y="3" width="34" height="15"/><rect x="25" y="3" width="18" height="6"/>
    <rect x="17" y="82" width="34" height="15"/><rect x="25" y="91" width="18" height="6"/></svg>`;
  const el = h("div", { class: "pitch", role: "img", "aria-label": "Onze de départ d'après le plan d'effectif" }, lines.firstChild);
  const pos = pitchPositions(data.formation);
  data.lineup.forEach((slot, i) => {
    const st = slot.starter;
    const node = st
      ? h("a", { href: playerHref(st.player_id), style: { display: "contents" } },
        avatar({ id: st.player_id, name: st.name }, "md"),
        h("span", { class: "nm" }, st.name.split(" ").slice(-1)[0]),
        h("span", { class: "sc" }, `${posFr(slot.position)} · ${num(st.score, 1)}`))
      : [h("span", { class: "avatar md" }, "?"), h("span", { class: "nm" }, "Personne"), h("span", { class: "sc" }, posFr(slot.position))];
    el.append(h("div", { class: `slot${st ? "" : " empty-slot"}`, style: { left: `${pos[i].x}%`, top: `${pos[i].y}%` } },
      node, slot.backup ? h("span", { class: "bk" }, `↳ ${slot.backup.name}`) : null));
  });
  return el;
}

async function pageSquad() {
  const data = await cached("/api/squad");
  let group = sessionStorage.getItem("group") || "Tous";
  const holder = h("div", {});
  const columns = [
    { key: "name", label: "Joueur", sort: (r) => r.name, asc: true, cell: (r) => person(r, codes(), { sub: false }) },
    { key: "pos", label: "Poste", sort: (r) => (r.natural || [])[0], asc: true, cell: (r) => posChips(r.natural) },
    { key: "age", label: "Âge", num: true, sort: (r) => r.age, cell: (r) => num(r.age) },
    { key: "nat", label: "", cell: (r) => flag(r.nation, codes()) || "" },
    { key: "ca", label: "CA / PA", sort: (r) => r.ca, cell: (r) => capa(r.ca, r.pa) },
    { key: "role", label: "Meilleur rôle", sort: (r) => r.role_score, cell: (r) => r.role ? h("span", {}, h("strong", { class: "num" }, num(r.role_score, 1)), " ", h("span", { class: "muted" }, roleName(r.role))) : "—" },
    { key: "cond", label: "Forme", num: true, sort: (r) => r.condition, cell: (r) => r.condition === null ? "—" : h("span", { title: `Condition ${r.condition} %, rythme ${r.sharpness ?? "?"} %` }, `${r.condition} %`) },
    { key: "apps", label: "Matchs", num: true, sort: (r) => r.season?.apps, cell: (r) => num(r.season?.apps) },
    { key: "goals", label: "Buts", num: true, sort: (r) => r.season?.goals, cell: (r) => num(r.season?.goals) },
    { key: "assists", label: "PD", num: true, sort: (r) => r.season?.assists, cell: (r) => num(r.season?.assists) },
    { key: "rating", label: "Note", num: true, sort: (r) => r.season?.rating, cell: (r) => r.season?.rating ? num(r.season.rating, 2) : "—" },
    { key: "value", label: "Valeur", num: true, sort: (r) => r.value, cell: (r) => money(r.value) },
    { key: "wage", label: "Salaire", num: true, sort: (r) => r.wage, cell: (r) => wage(r.wage) },
    { key: "contract", label: "Contrat", sort: (r) => r.contract_end, asc: true, cell: (r) => fdate(r.contract_end) },
  ];
  const drawTable = () => {
    const keep = GROUPS[group];
    const rows = data.players.filter((p) => !keep || keep.includes((p.natural || p.positions || [])[0]));
    holder.replaceChildren(sortableTable(columns, rows, { sort: { key: "ca", dir: -1 }, onRow: (r) => go(r.id) }));
  };
  const seg = h("div", { class: "seg", role: "group", "aria-label": "Lignes" }, Object.keys(GROUPS).map((g) =>
    h("button", { type: "button", class: g === group ? "on" : "", "aria-pressed": String(g === group), onclick: (e) => {
      group = g; sessionStorage.setItem("group", g);
      e.currentTarget.parentElement.querySelectorAll("button").forEach((b) => { b.classList.toggle("on", b === e.currentTarget); b.setAttribute("aria-pressed", String(b === e.currentTarget)); });
      drawTable();
    } }, g)));
  drawTable();
  const totals = data.players.reduce((a, p) => ({ value: a.value + (p.value || 0), wage: a.wage + (p.wage || 0) }), { value: 0, wage: 0 });
  const ages = data.players.map((p) => p.age).filter(Boolean);
  return h("div", {},
    h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "Effectif"),
      h("p", {}, `${data.players.length} joueurs en équipe première · onze et doublures d'après ton plan d'effectif`))),
    h("div", { class: "tiles", style: { marginBottom: "16px" } },
      tile("Valeur de l'effectif", money(totals.value)),
      tile("Masse salariale", wage(totals.wage)),
      tile("Âge moyen", num(ages.reduce((a, b) => a + b, 0) / (ages.length || 1), 1)),
      tile("Formation", shape(data.formation), "Lue dans ta tactique principale")),
    h("div", { class: "pitch-wrap" },
      h("div", {}, pitch(data)),
      lineupList(data)),
    h("div", { class: "section-title" }, "Tout l'effectif"),
    h("div", { class: "filters" }, seg), holder);
}

function lineupList(data) {
  // Le onze lu à côté du terrain : titulaire, doublure et écart à la référence.
  const rows = data.lineup.map((s, i) => ({ ...s, i }));
  const cols = [
    { key: "pos", label: "Poste", cell: (r) => chip(posFr(r.position), "pos") },
    { key: "role", label: "Rôle", cell: (r) => h("span", { class: "muted" }, placeRoles(r.roles)) },
    { key: "st", label: "Titulaire", cell: (r) => r.starter ? h("a", { class: "name-link", href: playerHref(r.starter.player_id) }, r.starter.name) : h("span", { class: "faint" }, "personne") },
    { key: "sc", label: "Score", num: true, cell: (r) => r.starter ? num(r.starter.score, 1) : "—" },
    { key: "ref", label: "vs réf.", num: true, cell: (r) => {
      if (!r.starter || r.reference === null) return "—";
      const d = r.starter.score - r.reference;
      return h("span", { class: d >= 0 ? "gain" : "", style: d < 0 ? { color: "var(--critical-text)", fontWeight: 650 } : {} }, signed(d));
    } },
    { key: "bk", label: "Doublure", cell: (r) => r.backup ? h("a", { class: "name-link muted", href: playerHref(r.backup.player_id) }, `${r.backup.name} · ${num(r.backup.score, 1)}`) : h("span", { class: "faint" }, "—") },
  ];
  return h("div", { style: { minWidth: 0 } }, h("div", { class: "card-head" }, h("h3", {}, "Onze du plan d'effectif"),
    h("span", { class: "faint", style: { fontSize: "12px" } }, "vs réf. = écart au titulaire médian des clubs comparables")),
    sortableTable(cols, rows, { plain: true }));
}

// ---------- Recherche ----------
async function pageSearch() {
  const [meta, nationList] = await Promise.all([cached("/api/meta"), cached("/api/nations").catch(() => [])]);
  const natName = (id) => { const c = codes()[id]; return (c && NATION_FR[c]) || c || `Nation ${id}`; };
  const nationOptions = nationList.map((n) => [String(n.id), `${natName(n.id)} (${num(n.count)})`])
    .sort((a, b) => a[1].localeCompare(b[1], "fr"));
  const f = app.search;
  const field = (label, el) => h("div", { class: "field" }, h("label", {}, label), el);
  const sel = (key, options) => {
    const el = h("select", { class: "select" }, options.map(([v, l]) => h("option", { value: v, selected: String(f[key] ?? "") === v }, l)));
    el.addEventListener("change", () => { f[key] = el.value; });
    return el;
  };
  const inp = (key, ph, cls = "small") => {
    const el = h("input", { class: `input ${cls}`, placeholder: ph, value: f[key] ?? "" });
    el.addEventListener("input", () => { f[key] = el.value; });
    el.addEventListener("keydown", (e) => { if (e.key === "Enter") run(); });
    return el;
  };
  const nameBox = h("input", { class: "input search-name", type: "search", placeholder: "Nom ou prénom (ex. kaua santos)", value: f.name ?? "", autofocus: true });
  let timer;
  nameBox.addEventListener("input", () => {
    f.name = nameBox.value;
    clearTimeout(timer);
    const v = nameBox.value.trim();
    if (!v || v.length >= 2) timer = setTimeout(run, 250);
  });
  nameBox.addEventListener("keydown", (e) => { if (e.key === "Enter") { clearTimeout(timer); run(); } });
  const free = h("input", { type: "checkbox", checked: Boolean(f.free) });
  free.addEventListener("change", () => { f.free = free.checked; });
  const positions = ["GK", "DR", "DC", "DL", "WBR", "WBL", "DM", "MC", "MR", "ML", "AMC", "AMR", "AML", "ST"];
  const results = h("div", {});
  const PAGE = 50;
  let page = 0, order = null;

  async function run(keepPage = false) {
    if (keepPage !== true) page = 0;
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(f)) if (v !== "" && v !== undefined && v !== false && v !== null) q.set(k, v);
    q.set("limit", PAGE); q.set("offset", page * PAGE);
    if (order) { q.set("sort", order.key); q.set("desc", order.dir < 0); }
    results.replaceChildren(h("div", { class: "loading-screen", style: { minHeight: "20vh" } }, h("div", { class: "spinner" })));
    try {
      const data = await cached(`/api/search?${q}`);
      const columns = [
        { key: "name", label: "Joueur", sort: (r) => r.name, asc: true, cell: (r) => person({ ...r, id: r.player_id }, codes()) },
        { key: "pos", label: "Postes", cell: (r) => posChips((r.positions || []).slice(0, 3)) },
        { key: "role", label: "Rôle", sort: (r) => r.role_score, cell: (r) => r.role ? h("span", {}, h("strong", { class: "num" }, num(r.role_score, 1)), " ", h("span", { class: "muted" }, roleName(r.role))) : "—" },
        { key: "ca", label: "CA / PA", sort: (r) => r.ca, cell: (r) => capa(r.ca, r.pa) },
        { key: "fee", label: "Prix", num: true, sort: (r) => r.fee_max, cell: (r) => money(r.fee_max) },
        { key: "wage", label: "Salaire", num: true, sort: (r) => r.wage_max, cell: (r) => wage(r.wage_max) },
        { key: "contract", label: "Contrat", sort: (r) => r.contract_end, asc: true, cell: (r) => fdate(r.contract_end) },
      ];
      const pages = Math.max(1, Math.ceil(data.total / PAGE));
      const goPage = (n) => { page = Math.min(Math.max(n, 0), pages - 1); run(true); window.scrollTo({ top: 0 }); };
      const pager = () => pages <= 1 ? null : h("div", { class: "pager" },
        h("button", { class: "btn", type: "button", disabled: page === 0, onclick: () => goPage(0) }, "«"),
        h("button", { class: "btn", type: "button", disabled: page === 0, onclick: () => goPage(page - 1) }, "‹ Précédent"),
        h("span", { class: "muted" }, `Page ${page + 1} / ${num(pages)}`),
        h("button", { class: "btn", type: "button", disabled: page >= pages - 1, onclick: () => goPage(page + 1) }, "Suivant ›"),
        h("button", { class: "btn", type: "button", disabled: page >= pages - 1, onclick: () => goPage(pages - 1) }, "»"));
      const from = page * PAGE + 1, to = page * PAGE + data.players.length;
      results.replaceChildren(
        h("p", { class: "muted" }, `${num(data.total)} joueurs correspondent${data.total ? ` · ${num(from)}–${num(to)}` : ""}`),
        data.players.length ? sortableTable(columns, data.players, { sort: order, onRow: (r) => go(r.player_id), onSort: (s) => { order = s; run(); } }) : h("div", { class: "empty" }, "Aucun joueur ne correspond."),
        pager());
    } catch (e) {
      results.replaceChildren(h("div", { class: "error-box" }, e.message));
    }
  }

  const view = h("div", {},
    h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "Recherche"), h("p", {}, "Tous les joueurs de la save, hors ton club (sauf recherche par nom)"))),
    h("div", { class: "search-bar" }, nameBox),
    h("div", { class: "filters" },
      field("Poste", sel("pos", [["", "Tous"], ...positions.map((p) => [p, `${posFr(p)} · ${POS_NAME[p]}`])])),
      field("Rôle", sel("role", [["", "Tous"], ...meta.roles.map((r) => [r.name, roleName(r.name)])])),
      field("Nationalité", sel("nat", [["", "Toutes"], ...nationOptions])),
      field("Âge min", inp("min_age", "16")), field("Âge max", inp("max_age", "28")),
      field("Prix max", inp("max_fee", "10M")), field("Salaire max", inp("max_wage", "50K")),
      field("CA min", inp("min_ca", "120")), field("PA min", inp("min_pa", "150")),
      h("label", { class: "check" }, free, "Libres seulement"),
      h("button", { class: "btn primary", type: "button", onclick: run }, "Rechercher")),
    results);
  if (Object.values(f).some((v) => v !== "" && v !== undefined && v !== false && v !== null)) run();
  else results.append(h("div", { class: "empty" }, "Tape un nom, ou choisis des critères puis lance la recherche."));
  setTimeout(() => nameBox.focus(), 0);
  return view;
}

// ---------- Fiche joueur ----------
const RADAR = {
  field: [
    ["Vitesse", ["pace", "acceleration"]], ["Physique", ["strength", "stamina", "natural_fitness", "balance"]],
    ["Défense", ["tackling", "marking", "positioning"]], ["Jeu aérien", ["heading", "jumping_reach"]],
    ["Passes", ["passing", "vision"]], ["Technique", ["technique", "first_touch", "dribbling"]],
    ["Attaque", ["finishing", "off_the_ball", "composure"]], ["Mental", ["decisions", "anticipation", "concentration", "teamwork", "work_rate"]],
  ],
  keeper: [
    ["Réflexes", ["reflexes", "agility"]], ["Prise de balle", ["handling"]],
    ["Jeu aérien", ["aerial_reach", "command_of_area", "jumping_reach"]], ["Sorties", ["rushing_out", "one_on_ones"]],
    ["Relance", ["kicking", "throwing", "passing"]], ["Communication", ["communication"]],
    ["Mental", ["concentration", "decisions", "anticipation", "positioning"]], ["Physique", ["pace", "acceleration", "strength"]],
  ],
};
const KINDS_FR = { overall: "Total", league: "Championnat", cup: "Coupe", continental: "Europe", international: "Sélection", non_competitive: "Amicaux" };
const CLAUSE_FR = {
  minimum_fee_release: "Clause libératoire", minimum_fee_release_foreign: "Clause (clubs étrangers)",
  minimum_fee_release_domestic: "Clause (clubs du pays)", minimum_fee_release_domestic_higher_division: "Clause (division supérieure)",
  relegation_release: "Clause si relégation", non_promotion_release: "Clause si pas de montée",
};
const SEVERITY_FR = { slight: ["Légère", "good"], minor: ["Mineure", "warning"], moderate: ["Modérée", "serious"], major: ["Grave", "critical"] };
const POSMAP = { gk: [50, 91], dr: [85, 74], dc: [50, 76], dl: [15, 74], wbr: [85, 60], dm: [50, 61], wbl: [15, 60],
  mr: [85, 46], mc: [50, 46], ml: [15, 46], amr: [85, 29], amc: [50, 30], aml: [15, 29], stc: [50, 12] };

function attrMap(p) {
  const m = {};
  for (const list of Object.values(p.attributes)) for (const a of list) m[a.key] = a.value;
  return m;
}
const avg = (m, keys) => { const v = keys.map((k) => m[k]).filter((x) => x !== null && x !== undefined); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };

async function pagePlayer(id) {
  const p = await cached(`/api/player/${encodeURIComponent(id)}`);
  const main0 = (p.natural || p.positions || [])[0];
  // Face à ton titulaire au même poste (joueur d'un autre club).
  let mine = null, slot = null;
  if (!p.is_mine && main0) {
    try {
      const squad = await cached("/api/squad");
      slot = squad.lineup.find((s) => s.position === main0 && s.starter) || null;
      if (slot) mine = await cached(`/api/player/${slot.starter.player_id}`);
    } catch { /* comparaison facultative */ }
  }
  const attrs = attrMap(p);
  const keeper = (p.positions || []).includes("GK");
  const best = p.roles[0];
  const keys = new Set(Object.entries(best?.weights || {}).filter(([, w]) => w >= 2).map(([k]) => k));

  const contractLeft = p.contract_end && p.game_date ? (new Date(p.contract_end) - new Date(p.game_date)) / (365.25 * 864e5) : null;
  const clause = p.release_clauses[0];
  const hero = h("section", { class: "hero" },
    avatar(p, "lg"),
    h("div", { style: { minWidth: 0 } },
      h("h1", {}, p.name),
      h("div", { class: "meta" },
        h("span", {}, clubLogo(p.club_id, "md"), h("strong", { style: { color: "var(--ink)" } }, p.club || "Libre")),
        p.nation ? h("span", {}, flag(p.nation, codes()), codes()[p.nation] || "") : null,
        h("span", {}, `${num(p.age)} ans · né le ${fdate(p.birth_date, true)}`),
        p.height ? h("span", {}, `${p.height} cm`) : null,
        p.right_foot ? h("span", {}, footLabel(p)) : null),
      h("div", { class: "chips" },
        (p.natural || []).map((x) => chip(posFr(x), "pos")),
        (p.accomplished || []).map((x) => chip(posFr(x), "outline")),
        p.squad_status ? chip(STATUS_FR[p.squad_status] || p.squad_status) : null,
        p.on_loan ? chip(`Prêté par ${p.loan_parent || "?"}`, "status warning") : null,
        injuryNow(p) ? chip(injuryNow(p), "status critical") : null)),
    h("div", { class: "hero-kpis" },
      tile("Valeur", money(p.value)),
      tile("Salaire", wage(p.wage)),
      tile("Contrat", fdate(p.contract_end), contractLeft !== null ? `${num(contractLeft, 1)} an${contractLeft >= 2 ? "s" : ""} restant${contractLeft >= 2 ? "s" : ""}` : null),
      tile("Clause libératoire", clause ? money(clause.value) : "Aucune", clause ? CLAUSE_FR[clause.kind] || "" : null),
      h("a", { class: "btn", href: `#/contrats/${p.id}`, style: { gridColumn: "1 / -1", textAlign: "center" } },
        p.club === app.status?.club ? "Analyser une prolongation" : "Analyser une offre de contrat")));

  // Capacité et forme
  const capacity = h("div", { class: "card" },
    h("h3", {}, "Capacité"),
    p.ca !== null ? h("div", {},
      h("div", { style: { display: "flex", alignItems: "baseline", gap: "10px" } },
        h("span", { style: { fontSize: "34px", fontWeight: 700 } }, num(p.ca)),
        h("span", { class: "muted" }, `actuelle · potentiel ${num(p.pa)}`)),
      h("div", { style: { margin: "10px 0 6px" } }, meter(p.ca, 200, { mark: p.pa, label: `CA ${p.ca} sur 200, PA ${p.pa}` })),
      h("div", { class: "legend" }, h("span", {}, h("i", { class: "box", style: { background: "var(--series-1)" } }), "Actuelle (CA)"),
        h("span", {}, h("i", { style: { background: "var(--ink)", width: "3px", height: "12px" } }), "Potentiel (PA)"), h("span", { class: "faint" }, "sur 200")))
      : h("p", { class: "muted" }, "CA/PA cachées : active show_hidden dans config.toml."),
    p.condition !== null ? h("dl", { class: "kv", style: { marginTop: "18px" } },
      h("dt", {}, "Condition physique"), h("dd", {}, `${p.condition} %`),
      h("dt", {}, "Rythme"), h("dd", {}, p.sharpness !== null ? `${p.sharpness} %` : "—"),
      h("dt", {}, "Réputation"), h("dd", {}, num(p.reputation))) : null,
    mine && slot ? h("div", { style: { marginTop: "16px", paddingTop: "14px", borderTop: "1px solid var(--border)" } },
      h("div", { class: "muted", style: { fontSize: "12px", marginBottom: "6px" } }, `Ton titulaire en ${posFr(main0)}`),
      h("div", { style: { display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px" } },
        person({ ...mine, id: mine.id }, codes()),
        h("span", { class: "num", style: { fontWeight: 650 } }, `CA ${num(mine.ca)}`))) : null);

  const roles = h("div", { class: "card" }, h("h3", {}, "Rôles"),
    p.roles.length ? p.roles.slice(0, 7).map((r, i) => h("div", { class: `role-row${i === 0 ? " best" : ""}` },
      h("span", { class: "rl", title: roleName(r.role) }, roleName(r.role)),
      meter(r.score, 100, { label: `${roleName(r.role)} ${num(r.score, 1)} sur 100` }),
      h("span", { class: "num r", style: { textAlign: "right", fontWeight: 650 } }, num(r.score, 1))))
      : h("p", { class: "muted" }, "Aucun rôle défini pour ses postes."),
    h("p", { class: "faint", style: { fontSize: "12px", margin: "10px 0 0" } }, "Note de rôle sur 100 (moyenne pondérée des attributs clés)."));

  const posmap = h("div", { class: "card" }, h("h3", {}, "Postes"), positionsMap(p.position_ratings));

  // Attributs + radar
  const attrCols = h("div", { class: "attr-cols" }, Object.entries(p.attributes).map(([group, list]) =>
    h("div", { class: "attr-col" }, h("h4", {}, group === "gardien" ? "Gardien" : group.charAt(0).toUpperCase() + group.slice(1)),
      list.map((a) => h("div", { class: `attr${keys.has(a.key) ? " key" : ""}`, title: keys.has(a.key) ? `Clé pour ${roleName(best.role)}` : "" },
        h("span", { class: "lbl" }, a.label), h("span", { class: "val" }, a.value ?? "—"),
        h("span", { class: "bar" }, h("span", { style: { width: `${((a.value || 0) / 20) * 100}%` } })))))));
  const axes = (keeper ? RADAR.keeper : RADAR.field).map(([label, ks]) => ({
    label, values: [avg(attrs, ks), ...(mine ? [avg(attrMap(mine), ks)] : [])] }));
  const series = [{ name: p.name, color: "var(--series-1)" }, ...(mine ? [{ name: `${mine.name} (ton titulaire)`, color: "var(--series-2)" }] : [])];

  const view = h("div", {},
    h("button", { class: "back", type: "button", onclick: () => history.length > 1 ? history.back() : (location.hash = "#/reco") }, "← Retour"),
    hero,
    h("div", { class: "grid-3", style: { marginTop: "16px" } }, capacity, roles, posmap),
    h("div", { class: "attr-grid" },
      h("div", { class: "card" }, h("div", { class: "card-head" }, h("h3", {}, "Attributs"),
        best ? h("span", { class: "legend" }, h("span", {}, h("i", { class: "box", style: { background: "var(--series-1-wash)", boxShadow: "inset 0 0 0 1px var(--series-1)" } }), `Clé pour ${roleName(best.role)}`)) : null), attrCols),
      h("div", { class: "card" }, h("h3", {}, "Profil"), radar(axes, series),
        h("p", { class: "faint", style: { fontSize: "12px", margin: "6px 0 0" } }, "Moyenne des attributs de chaque domaine, sur 20."))));

  view.append(seasonSection(p), careerSection(p));
  view.append(h("div", { class: "grid-2", style: { marginTop: "16px" } }, contractCard(p), personalityCard(p)));
  return view;
}

function footLabel(p) {
  const r = p.right_foot || 0, l = p.left_foot || 0;
  if (Math.min(r, l) >= 15) return "Ambidextre";
  return `${r >= l ? "Droitier" : "Gaucher"} · faible ${Math.min(r, l)}/20`;
}

function injuryNow(p) {
  const now = p.game_date;
  const cur = (p.injuries || []).find((i) => i.kind === "typed" && i.date && now && i.date >= now);
  return cur ? `Blessé${cur.type_name ? ` (${cur.type_name})` : ""} · retour ${fdate(cur.date)}` : null;
}

function positionsMap(ratings) {
  const el = h("div", { class: "posmap", role: "img", "aria-label": "Aisance à chaque poste, sur 20" });
  if (!ratings) return h("p", { class: "muted" }, "Inconnu.");
  for (const [k, [x, y]] of Object.entries(POSMAP)) {
    const v = ratings[k] ?? 1;
    const strong = v >= 15;
    const code = k === "stc" ? "ST" : k.toUpperCase();
    const cell = h("span", { class: "p", tabindex: 0, style: {
      left: `${x}%`, top: `${y}%`,
      background: v <= 1 ? "transparent" : `color-mix(in srgb, var(--series-1) ${Math.round(15 + (v / 20) * 85)}%, transparent)`,
      color: strong ? "#fff" : v <= 1 ? "var(--ink-3)" : "var(--ink)",
      border: v <= 1 ? "1px dashed var(--border-strong)" : "0" } }, posFr(code));
    tipOn(cell, () => [POS_NAME[code], [{ value: `${v}/20`, label: v >= 18 ? "naturel" : v >= 13 ? "à l'aise" : v >= 9 ? "correct" : "inadapté" }]]);
    el.append(cell);
  }
  return h("div", {}, el, h("div", { class: "legend", style: { justifyContent: "center", marginTop: "10px" } },
    h("span", {}, h("i", { class: "box", style: { background: "color-mix(in srgb, var(--series-1) 30%, transparent)" } }), "faible"),
    h("span", {}, h("i", { class: "box", style: { background: "var(--series-1)" } }), "naturel (20)")));
}

function seasonSection(p) {
  const total = p.stats.find((s) => s.kind === "overall");
  const wrap = h("section", {}, h("div", { class: "section-title" }, "Saison en cours"));
  if (!total || !(total.starts + total.substitute_appearances)) {
    wrap.append(h("div", { class: "empty" }, "Pas encore joué cette saison."));
    return wrap;
  }
  const apps = total.starts + total.substitute_appearances;
  const passPct = total.passes_attempted ? (100 * total.passes_completed) / total.passes_attempted : null;
  const keeper = (p.positions || []).includes("GK");
  wrap.append(h("div", { class: "tiles six" },
    tile("Matchs", String(apps), `${total.starts} titularisations · ${num(total.minutes)} min`),
    keeper ? tile("Clean sheets", num(total.clean_sheets), `${num(total.goals_allowed)} buts encaissés`)
      : tile("Buts", num(total.goals), `xG ${num(total.expected_goals, 1)}`),
    keeper ? tile("Buts évités", signed(total.expected_goals_prevented), "par rapport aux xG concédés")
      : tile("Passes décisives", num(total.assists), `xA ${num(total.expected_assists, 1)}`),
    tile("Note moyenne", total.average_rating ? num(total.average_rating, 2) : "—", total.player_of_the_match ? `${total.player_of_the_match} fois homme du match` : null),
    tile("Passes réussies", passPct !== null ? `${num(passPct)} %` : "—", `${num(total.key_passes)} passes clés`),
    tile("Duels", total.tackles_attempted ? `${num((100 * total.tackles_completed) / total.tackles_attempted)} %` : "—",
      `${num(total.tackles_completed)} tacles · ${num(total.interceptions)} interceptions`)));
  const rows = p.stats.filter((s) => s.kind !== "overall");
  if (rows.length) {
    const cols = [
      { key: "kind", label: "Compétition", cell: (r) => h("span", { style: { display: "inline-flex", gap: "8px", alignItems: "center" } }, clubLogo(r.club_id), KINDS_FR[r.kind] || r.kind) },
      { key: "apps", label: "Matchs", num: true, cell: (r) => `${r.starts + r.substitute_appearances}` },
      { key: "goals", label: "Buts", num: true, cell: (r) => num(r.goals) },
      { key: "assists", label: "PD", num: true, cell: (r) => num(r.assists) },
      { key: "xg", label: "xG", num: true, cell: (r) => num(r.expected_goals, 1) },
      { key: "rating", label: "Note", num: true, cell: (r) => r.average_rating ? num(r.average_rating, 2) : "—" },
      { key: "min", label: "Minutes", num: true, cell: (r) => num(r.minutes) },
      { key: "cards", label: "Cartons", num: true, cell: (r) => `${r.yellow_cards} J · ${r.red_cards} R` },
    ];
    wrap.append(h("div", { style: { marginTop: "12px" } }, sortableTable(cols, rows, { plain: true })));
  }
  return wrap;
}

function careerSection(p) {
  const wrap = h("section", {}, h("div", { class: "section-title" }, "Carrière"));
  if (!p.history.length) {
    wrap.append(h("div", { class: "empty" }, "Pas d'historique dans la save."));
    return wrap;
  }
  const bySeason = {};
  for (const r of p.history) (bySeason[r.season] ||= []).push(r);
  const seasons = Object.keys(bySeason).map(Number).sort();
  const label = (y) => `${String(y).slice(2)}/${String(y + 1).slice(2)}`;
  const points = seasons.map((y) => {
    const rows = bySeason[y];
    const apps = rows.reduce((a, r) => a + r.apps, 0);
    const rated = rows.filter((r) => r.rating);
    const rating = rated.length ? rated.reduce((a, r) => a + r.rating * r.apps, 0) / rated.reduce((a, r) => a + r.apps, 0) : null;
    return { label: label(y), value: rating, detail: [{ value: String(apps), label: "matchs" },
      { value: String(rows.reduce((a, r) => a + r.goals, 0)), label: "buts" }] };
  });
  const cols = [
    { key: "season", label: "Saison", sort: (r) => r.season, cell: (r) => label(r.season) },
    { key: "club", label: "Club", cell: (r) => h("span", { style: { display: "inline-flex", gap: "8px", alignItems: "center" } }, clubLogo(r.club_id), r.club) },
    { key: "apps", label: "Matchs", num: true, sort: (r) => r.apps, cell: (r) => num(r.apps) },
    { key: "goals", label: "Buts", num: true, sort: (r) => r.goals, cell: (r) => num(r.goals) },
    { key: "assists", label: "PD", num: true, sort: (r) => r.assists, cell: (r) => num(r.assists) },
    { key: "rating", label: "Note", num: true, sort: (r) => r.rating, cell: (r) => r.rating ? num(r.rating, 2) : "—" },
  ];
  wrap.append(h("div", { class: "grid-2" },
    h("div", { class: "card" }, h("h3", {}, "Note moyenne par saison"),
      points.some((x) => x.value) ? lineChart(points, { name: "note moyenne" }) : h("p", { class: "muted" }, "Pas de note.")),
    sortableTable(cols, [...p.history].reverse(), { plain: true })));
  return wrap;
}

function contractCard(p) {
  const items = [
    ["Statut", STATUS_FR[p.squad_status] || "—"],
    ["Au club depuis", fdate(p.joined)],
    ["Contrat", `${fdate(p.contract_start)} → ${fdate(p.contract_end)}`],
    ["Salaire", wage(p.wage)],
    ["Valeur estimée", money(p.value)],
    ...p.release_clauses.map((c) => [CLAUSE_FR[c.kind] || "Clause", money(c.value)]),
    ...(p.on_loan ? [["Prêté par", p.loan_parent || "?"], ["Fin du prêt", fdate(p.loan_end)]] : []),
    ...((p.home_grown || []).length ? [["Formé à", p.home_grown.join(", ")]] : []),
  ];
  const injuries = (p.injuries || []).filter((i) => i.kind === "history").slice(0, 6);
  return h("div", { class: "card" }, h("h3", {}, "Contrat"),
    h("dl", { class: "kv" }, items.map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])),
    h("h3", { style: { marginTop: "20px" } }, "Blessures récentes"),
    injuries.length ? h("div", { class: "chips", style: { flexDirection: "column", alignItems: "flex-start" } }, injuries.map((i) => {
      const [lbl, cls] = SEVERITY_FR[i.severity] || ["Inconnue", ""];
      return h("div", { style: { display: "flex", gap: "10px", alignItems: "center" } },
        h("span", { class: "num muted", style: { width: "92px" } }, fdate(i.date)), chip(lbl, `status ${cls}`), i.type_name || "");
    })) : h("p", { class: "muted" }, "Aucune sur les deux dernières années."));
}

function personalityCard(p) {
  return h("div", { class: "card" }, h("h3", {}, "Personnalité"),
    p.personality.length ? h("div", {}, p.personality.map((x) => h("div", { class: "attr", style: { gridTemplateColumns: "1fr 26px 90px" } },
      h("span", { class: "lbl" }, x.label), h("span", { class: "val" }, x.value),
      h("span", { class: "bar" }, h("span", { style: { width: `${(x.value / 20) * 100}%` } })))))
      : h("p", { class: "muted" }, "Inconnue."),
    h("p", { class: "faint", style: { fontSize: "12px", margin: "10px 0 0" } }, "Attributs cachés, sur 20. Plus haut = mieux, sauf la controverse."));
}

// ---------- Unités ----------
const toScore = (a) => ((a - 1) / 19) * 100;

function explain(title, lead, ...body) {
  return h("div", { class: "card units-card" }, h("h3", {}, title), lead ? h("p", { class: "muted lead" }, lead) : null, ...body);
}

function kvList(rows) {
  return h("dl", { class: "kv units-kv" }, rows.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)]));
}

async function pageUnits() {
  const u = await cached("/api/units");
  const st = u.settings, w = u.weights;
  const span = st.growth_zero_age - st.growth_full_age;
  const bonus = (age, gap) => st.growth_weight * gap * Math.min(1, Math.max(0, (st.growth_zero_age - age) / span));
  const level = u.by === "level";
  const fmtLevel = (v) => v === null || v === undefined ? "—" : num(v, level ? 1 : 0);

  const view = h("div", { class: "units" },
    h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "Unités"),
      h("p", {}, "Comment l'algorithme note les joueurs, avec les valeurs actuelles de ta save et des réglages."))));

  // 1. Score
  const steps = [8, 10, 12, 13, 14, 15, 16, 18, 20];
  view.append(explain("Score de rôle · 0 à 100",
    "La note d'un joueur pour un rôle. C'est la moyenne pondérée des attributs du rôle (1 à 20 dans le jeu), ramenée sur 100 : 1 donne 0, 20 donne 100. Chaque place est notée avec les rôles que tu lui as donnés dans ta tactique (moyenne des rôles avec et sans ballon) ; si le jeu ne permet pas de lire le rôle, on prend le meilleur rôle du joueur au poste.",
    h("div", { class: "units-narrow" }, sortableTable([
      { key: "a", label: "Moyenne des attributs", cell: (r) => `${r}/20` },
      { key: "s", label: "Score", num: true, cell: (r) => h("strong", {}, num(toScore(r), 1)) },
      { key: "m", label: "", cell: (r) => h("div", { style: { width: "220px" } }, meter(toScore(r), 100, { thin: true })) },
    ], steps, { plain: true })),
    h("p", { class: "muted small" }, "Les attributs comptés et leurs poids par rôle sont dans src/fm_scout/data/roles.yaml.")));

  // 2. Référence
  const peerRows = [{ ...u.me, me: true }, ...u.peers].sort((a, b) => (b.level ?? 0) - (a.level ?? 0));
  view.append(explain("Référence · score",
    level
      ? `Le niveau à viser à chaque poste. On prend les ${st.peer_clubs} clubs dont l'effectif a le niveau le plus proche du tien (CA moyenne de leurs ${st.peer_level_players} meilleurs joueurs), tous championnats confondus. Dans chacun, on garde le meilleur joueur au poste (les deux meilleurs si ta tactique a deux places). La référence est la médiane : la moitié de ces clubs ont mieux, l'autre moitié moins bien.`
      : `Le niveau à viser à chaque poste. On prend les ${st.peer_clubs} clubs de réputation la plus proche de la tienne. Dans chacun, on garde le meilleur joueur au poste. La référence est la médiane de ces clubs.`,
    h("div", { class: "units-two" },
      h("div", {}, h("div", { class: "units-sub" }, "Référence par poste (ton XI)"),
        sortableTable([
          { key: "p", label: "Poste", cell: (r) => chip(posFr(r.position), "pos") },
          { key: "ro", label: "Rôle", cell: (r) => h("span", { class: "muted" }, placeRoles(r.roles)) },
          { key: "ref", label: "Référence", num: true, cell: (r) => h("strong", {}, num(r.reference, 1)) },
          { key: "who", label: "Ton titulaire", cell: (r) => r.starters.length
            ? h("span", {}, r.starters.map((p, i) => [i ? ", " : "", h("a", { class: "name-link", href: playerHref(p.player_id) }, p.name)]))
            : h("span", { class: "faint" }, "personne") },
          { key: "sc", label: "Score", num: true, cell: (r) => r.starters.map((p) => num(p.score, 1)).join(" · ") || "—" },
          { key: "gap", label: "Écart", num: true, cell: (r) => {
            if (!r.starters.length || r.reference === null) return "—";
            const gap = Math.min(...r.starters.map((p) => p.score)) - r.reference;
            return h("span", { class: gap < -0.05 ? "neg" : gap > 0.05 ? "pos-val" : "" }, signed(gap, 1));
          } },
        ], u.positions, { plain: true })),
      h("div", {}, h("div", { class: "units-sub" }, level ? `Clubs de référence · CA moyenne du onze` : "Clubs de référence · réputation"),
        sortableTable([
          { key: "c", label: "Club", cell: (r) => h("span", { class: "club-cell" }, clubLogo(r.club_id, "sm"), r.me ? h("strong", {}, `${r.name} (toi)`) : r.name) },
          { key: "l", label: level ? "Niveau" : "Réputation", num: true, cell: (r) => r.me ? h("strong", {}, fmtLevel(r.level)) : fmtLevel(r.level) },
        ], peerRows, { plain: true }))),
    h("p", { class: "muted small" }, level
      ? "Réglage peer_by: reputation dans recommend.yaml pour comparer aux clubs de réputation proche (bien plus exigeant)."
      : "Réglage peer_by: level dans recommend.yaml pour comparer aux clubs de niveau d'effectif proche.")));

  // 3. CA / PA et potentiel
  view.append(h("div", { class: "units-two" },
    explain("CA / PA · 0 à 200",
      "Capacité actuelle et potentiel, notes cachées du jeu lues dans la save. Servent à juger le niveau global d'un joueur, à choisir les clubs de référence et à calculer le bonus de potentiel.",
      kvList([["CA d'une recrue", `au plus ${st.ca_tolerance} de moins que le joueur remplacé`],
        ["Exception", `espoir de moins de ${st.growth_zero_age} ans dont la PA atteint ce niveau`]])),
    explain("Potentiel · points de score",
      `Bonus des jeunes : ${st.growth_weight} × (PA − CA), entier jusqu'à ${st.growth_full_age} ans, dégressif ensuite, nul à ${st.growth_zero_age} ans. Pour tes propres joueurs, compté seulement pour les saisons à venir : la saison en cours les juge sur leur niveau actuel.`,
      sortableTable([
        { key: "e", label: "Exemple", cell: (r) => r.label },
        { key: "b", label: "Bonus", num: true, cell: (r) => h("strong", {}, `+${num(r.v, 1)}`) },
      ], [
        { label: `${st.growth_full_age} ans, CA 120, PA 160`, v: bonus(st.growth_full_age, 40) },
        { label: `${st.growth_full_age + 3} ans, CA 120, PA 160`, v: bonus(st.growth_full_age + 3, 40) },
        { label: `${st.growth_zero_age} ans, CA 120, PA 160`, v: bonus(st.growth_zero_age, 40) },
      ], { plain: true }))));

  // 4. Faible ou pas + priorités
  view.append(h("div", { class: "units-two" },
    explain("Faible ou pas",
      "Comparaison du score (+ potentiel les saisons à venir) avec la référence du poste.",
      kvList([
        ["Titulaire faible", "sous la référence"],
        ["Doublure faible", `sous la référence − ${st.backup_tolerance}`],
        ["À inverser dans le plan", `doublure meilleure d'au moins ${st.swap_margin} points`],
        ["Titulaire âgé", `${st.aging_age} ans ou plus`],
      ])),
    explain("Priorité des postes · points",
      `Chaque problème ajoute des points ; les ${st.priorities} postes qui en ont le plus reçoivent des recrues.`,
      sortableTable([
        { key: "k", label: "Problème", cell: (r) => r[0] },
        { key: "v", label: "Points", num: true, cell: (r) => h("strong", {}, r[1]) },
      ], [
        ["Personne au poste", String(w.no_starter)],
        ["Pas de doublure", String(w.no_backup)],
        ["Titulaire sous la référence", `${w.starter_gap} par point d'écart`],
        [`Doublure sous référence − ${st.backup_tolerance}`, `${w.backup_gap} par point d'écart`],
        [`Titulaire de ${st.aging_age} ans ou plus`, String(w.starter_aging)],
        ["Contrat du titulaire qui se termine", String(w.starter_expiring)],
      ], { plain: true }))));

  // 5. Recrues, prix
  view.append(h("div", { class: "units-two" },
    explain("Recrues proposées",
      `Au plus ${st.candidates} par poste prioritaire, triées par score + potentiel.`,
      kvList([
        ["Gain minimum", `+${num(st.min_upgrade, 1)} point sur le joueur remplacé`],
        ["Espoir", `jusqu'à ${st.prospect_tolerance} points en dessous si son potentiel compense`],
        ["Âge maximum", `${st.max_age} ans`],
        ["Club vendeur", `réputation au plus ${st.reputation_margin} au-dessus de la tienne (${num(u.me.reputation, 0)})`],
        ["Salaire maximum", `${num(st.wage_factor, 1)} × ton plus gros salaire, dans ta marge salariale`],
        ["Prêtés", "exclus"],
      ])),
    explain("Prix et salaires · €",
      "Montants convertis comme dans le jeu.",
      kvList([
        ["Prix ~", `prix demandé si connu, sinon valeur estimée × ${st.fee_margin} (la valeur n'est pas un prix de vente)`],
        ["€/sem", "salaire par semaine"],
        ["Plan d'achat", "au plus une recrue par poste prioritaire, la combinaison au plus grand gain total sans dépasser budget ni marge salariale ; une doublure compte moitié"],
      ]))));

  view.append(h("p", { class: "muted small", style: { marginTop: "20px" } }, "Tous ces réglages se changent dans src/fm_scout/data/recommend.yaml (relance FM Scout ensuite)."));
  return view;
}

// ---------- Contrats ----------
const OFFER_STATUSES = [
  ["", "Statut (facultatif)"], ["star_player", "Star de l'équipe"], ["important_player", "Joueur important"],
  ["regular_starter", "Titulaire régulier"], ["squad_player", "Joueur de rotation"], ["impact_sub", "Remplaçant de luxe"],
  ["fringe_player", "Joueur marginal"], ["breakthrough_prospect", "Espoir prometteur"], ["future_prospect", "Espoir"],
  ["first_choice_goalkeeper", "Gardien n°1"], ["cup_goalkeeper", "Gardien de coupe"], ["backup", "Remplaçant"],
];
const VERDICT = {
  signe: ["Bon contrat", "Tu peux signer"], correct: ["Correct", "Acceptable, sans être une affaire"],
  "négocie": ["À négocier", "Essaie de baisser le salaire ou d'ajuster la durée"], refuse: ["À refuser", "Trop cher ou trop risqué pour ton effectif"],
};
const ROLE_FR = { titulaire: "Titulaire", doublure: "Doublure", "remplaçant": "Remplaçant" };

function playerPicker(onPick, initial) {
  const input = h("input", { class: "input", id: "offer-player", placeholder: "Nom du joueur", autocomplete: "off", value: initial?.name || "" });
  const list = h("div", { class: "picker-list", hidden: true });
  let timer = null;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    onPick(null);
    timer = setTimeout(async () => {
      const q = input.value.trim();
      if (q.length < 2) { list.hidden = true; return; }
      const found = await api(`/api/find?q=${encodeURIComponent(q)}`).catch(() => []);
      list.replaceChildren(...found.map((p) => h("button", { type: "button", onclick: () => {
        input.value = p.name; list.hidden = true; onPick(p);
      } }, person(p, codes()), h("span", { class: "faint", style: { fontSize: "12px" } }, p.mine ? "ton effectif" : wage(p.wage)))));
      list.hidden = !found.length;
    }, 180);
  });
  input.addEventListener("blur", () => setTimeout(() => { list.hidden = true; }, 200));
  return h("div", { class: "field picker" }, h("label", { for: "offer-player" }, "Joueur"), input, list);
}

function offerResult(r) {
  const [title, sub] = VERDICT[r.verdict];
  const p = r.player;
  const key = r.verdict === "négocie" ? "negocie" : r.verdict;
  const role = r.role;
  const roleText = role.position ? `${ROLE_FR[role.role]} en ${posFr(role.position)}${role.roles?.length ? ` · ${placeRoles(role.roles)}` : ""}` : ROLE_FR[role.role];
  const rows = [...r.squad_wages.slice(0, 14).map((x) => ({ label: x.name, value: x.wage })),
    { label: `${p.name} (offre)`, value: r.offer.wage, highlight: true }].sort((a, b) => b.value - a.value);
  return h("div", {},
    h("div", { class: `verdict ${key}`, role: "status" },
      h("span", { class: "badge" }, title.toUpperCase()),
      h("div", {}, h("strong", {}, `${p.name} · ${wage(r.offer.wage)} sur ${r.offer.years} an${r.offer.years > 1 ? "s" : ""}`),
        h("div", { class: "muted" }, `${sub}.${r.suggested_wage ? ` Maximum conseillé : ${wage(r.suggested_wage)}, ${r.ideal_years[0]} à ${r.ideal_years[1]} ans.` : ""}`))),
    h("div", { class: "tiles six" },
      tile("Salaire type", r.fair_wage ? wage(r.fair_wage) : "—", r.ratio ? `L'offre = ${Math.round(r.ratio * 100)} % · ${r.fair_compared} joueurs de ton effectif de même niveau` : null),
      tile("Rang salarial", `${r.rank}e / ${r.squad_size}`, "dans ton effectif"),
      tile("Marge salariale après", r.room_after !== null ? wage(r.room_after) : "—", r.wage_room !== null ? `aujourd'hui ${wage(r.wage_room)}` : null),
      tile("Temps de jeu prévu", ROLE_FR[role.role], roleText),
      tile(r.renewal ? "Augmentation" : "Salaire actuel", r.renewal ? (r.raise >= 0 ? "+" : "") + wage(r.raise) : wage(p.current_wage), r.renewal ? `aujourd'hui ${wage(p.current_wage)}` : "chez son club"),
      tile("Coût total", money(r.total_cost), `salaire × 52 × ${r.offer.years}${r.offer.bonus ? " + prime" : ""}${p.value ? ` · valeur ${money(p.value)}` : ""}`)),
    h("div", { class: "offer-cols" },
      h("div", { class: "card" }, h("h3", {}, "Pour et contre"),
        r.good.length ? h("ul", { class: "pros" }, r.good.map((t) => h("li", {}, t))) : null,
        r.bad.length ? h("ul", { class: "cons", style: { marginTop: r.good.length ? "12px" : 0 } }, r.bad.map((t) => h("li", {}, t))) : null),
      h("div", { class: "card" }, h("div", { class: "card-head" }, h("h3", {}, "Salaires de ton effectif"),
        h("span", { class: "faint", style: { fontSize: "12px" } }, "les 14 plus gros, et l'offre")),
        amountBars(rows, { reference: r.fair_wage, refLabel: "salaire type", format: wage }))));
}

async function pageContracts(arg) {
  const data = await cached("/api/contracts");
  let picked = null;
  if (arg) {
    const p = data.players.find((x) => x.player_id === arg);
    picked = p ? { ...p, id: p.player_id } : await api(`/api/player/${arg}`).then((x) => ({ ...x, id: arg })).catch(() => null);
  }
  const out = h("div", { id: "offer-out" });
  const wageIn = h("input", { class: "input", id: "offer-wage", placeholder: picked?.wage ? `actuel ${wage(picked.wage)}` : "ex. 45K", inputmode: "decimal" });
  const years = h("select", { class: "select", id: "offer-years" }, [1, 2, 3, 4, 5].map((y) => h("option", { value: y, selected: y === 3 }, `${y} an${y > 1 ? "s" : ""}`)));
  const status = h("select", { class: "select", id: "offer-status" }, OFFER_STATUSES.map(([v, l]) => h("option", { value: v }, l)));
  const clause = h("input", { class: "input", id: "offer-clause", placeholder: "facultatif" });
  const bonus = h("input", { class: "input", id: "offer-bonus", placeholder: "facultatif" });
  const picker = playerPicker((p) => { picked = p; if (p) wageIn.placeholder = p.wage ? `actuel ${wage(p.wage)}` : "ex. 45K"; }, picked);
  const analyse = async (e) => {
    e?.preventDefault();
    if (!picked) { toast("Choisis un joueur dans la liste."); return; }
    if (!wageIn.value.trim()) { toast("Indique le salaire proposé par semaine."); wageIn.focus(); return; }
    const q = new URLSearchParams({ player: picked.id || picked.player_id, wage: wageIn.value.trim(), years: years.value });
    if (status.value) q.set("status", status.value);
    if (clause.value.trim()) q.set("clause", clause.value.trim());
    if (bonus.value.trim()) q.set("bonus", bonus.value.trim());
    out.replaceChildren(h("div", { class: "spinner", style: { margin: "24px auto" } }));
    try {
      out.replaceChildren(offerResult(await api(`/api/offer?${q}`)));
    } catch (err) {
      out.replaceChildren(h("div", { class: "error-box", style: { marginTop: "16px" } }, err.message));
    }
  };
  const field = (label, id, el) => h("div", { class: "field" }, h("label", { for: id }, label), el);
  const form = h("form", { class: "offer-form", onsubmit: analyse },
    picker, field("Salaire / sem", "offer-wage", wageIn), field("Durée", "offer-years", years),
    field("Statut promis", "offer-status", status), field("Clause libératoire", "offer-clause", clause),
    field("Prime signature", "offer-bonus", bonus), h("button", { class: "btn primary", type: "submit" }, "Analyser"));

  const expiring = data.players.filter((p) => p.months_left !== null && p.months_left <= 12).length;
  const flagged = data.players.filter((p) => p.flags.length).length;
  const FLAG_CLS = { prolonger: "status warning", "fin de contrat": "status serious", "trop payé": "status critical", "peu utilisé": "outline", "à prêter": "outline" };
  const table = sortableTable([
    { key: "name", label: "Joueur", sort: (r) => r.name, asc: true, cell: (r) => person({ ...r, id: r.player_id }, codes()) },
    { key: "role", label: "Dans ton XI", sort: (r) => ({ titulaire: 3, doublure: 2 }[r.role] || 1), cell: (r) => ROLE_FR[r.role] },
    { key: "wage", label: "Salaire", num: true, sort: (r) => r.wage, cell: (r) => wage(r.wage) },
    { key: "ratio", label: "vs type", num: true, sort: (r) => r.ratio, cell: (r) => r.ratio ? h("span", { style: r.ratio > 1.4 ? { color: "var(--critical-text)", fontWeight: 650 } : r.ratio < 0.8 ? { color: "var(--good-text)", fontWeight: 650 } : {} }, `${Math.round(r.ratio * 100)} %`) : "—" },
    { key: "end", label: "Fin de contrat", num: true, sort: (r) => r.months_left, asc: true, cell: (r) => r.contract_end ? h("span", {}, fdate(r.contract_end), h("span", { class: "faint" }, ` · ${num(r.months_left)} mois`)) : "—" },
    { key: "min", label: "Minutes", num: true, sort: (r) => r.minutes, cell: (r) => num(r.minutes) },
    { key: "value", label: "Valeur", num: true, sort: (r) => r.value, cell: (r) => money(r.value) },
    { key: "flags", label: "Signaux", sort: (r) => r.flags.length, cell: (r) => h("span", { class: "chips" }, r.flags.map((f) => chip(f, FLAG_CLS[f] || ""))) },
  ], data.players, { sort: { key: "flags", dir: -1 }, onRow: (r) => {
    location.hash = `#/contrats/${r.player_id}`;
  } });

  const view = h("div", {},
    h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "Contrats"),
      h("p", {}, "Recopie une offre vue dans le jeu (prolongation ou recrue) : l'app la juge d'après ton effectif, ta masse salariale et le temps de jeu prévu."))),
    h("div", { class: "tiles" },
      tile("Marge salariale", wage(data.wage_room), "budget salaires − masse salariale"),
      tile("Masse salariale", wage(data.payroll), data.wage_budget ? `sur ${wage(data.wage_budget)} de budget` : null),
      tile("Fins de contrat", String(expiring), "dans les 12 mois"),
      tile("Signaux", String(flagged), "joueurs à regarder (tableau)")),
    h("div", { class: "card", style: { marginTop: "16px" } }, h("h3", {}, picked ? `Offre pour ${picked.name}` : "Analyser une offre"), form, out),
    h("div", { class: "section-title" }, "Tes contrats"),
    h("p", { class: "muted", style: { margin: "-6px 0 12px", fontSize: "13px" } },
      "vs type = salaire comparé à celui des joueurs de ton effectif de même niveau. Clic sur une ligne : analyser sa prolongation."),
    table);
  if (picked) setTimeout(() => wageIn.focus(), 0);
  return view;
}

poll();
