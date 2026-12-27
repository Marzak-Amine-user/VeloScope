"use strict";
const $ = (id) => document.getElementById(id),
  canvas = document.querySelector("canvas"),
  ctx = canvas.getContext("2d");
const esc = (x) =>
  String(x)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const fmt = (x) => x.toLocaleString("fr-FR", { maximumFractionDigits: 2 }),
  pct = (x) => (x == null ? "—" : fmt(Math.round(x * 100)) + " %");
const norm = (x) =>
  x
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
const clock = (x) =>
  new Date(x).toLocaleTimeString("fr-FR", {
    timeZone: "Europe/Paris",
    hour: "2-digit",
    minute: "2-digit",
  });
const km = (m) => fmt(m / 1000) + " km";
let threshold = 50;
let data,
  index,
  active,
  tab = 0,
  radius = 1500,
  selected = null,
  visible = [],
  positions = [],
  move = null,
  count = 40;
let zoom = 1,
  cx = 2.35,
  cy = 48.858,
  scale,
  drag = null;
const card = (label, x, sub) =>
  '<div class="card">' +
  label +
  "<b>" +
  x +
  '</b><span class="sub">' +
  sub +
  "</span></div>";
const color = (s) => layer === "risk" ? riskColor(s) :
  s.risk === null
    ? "#909d9c"
    : s.b <= 1
      ? "#dc492b"
      : s.d === 0
        ? "#6050ad"
        : s.b <= 4
          ? "#d18b17"
          : "#188679";
function reset() {
  zoom = 1;
  cx = 2.35;
  cy = 48.858;
  draw();
}
function draw() {
  if (!data || tab >= 2 || !canvas.clientWidth) return;
  const w = canvas.clientWidth,
    h = canvas.clientHeight,
    ratio = window.devicePixelRatio || 1;
  canvas.width = w * ratio;
  canvas.height = h * ratio;
  ctx.scale(ratio, ratio);
  scale = Math.min(w / 0.27, h / 0.224) * zoom;
  const xy = (lon, lat) => [
    w / 2 + (lon - cx) * scale * 0.658,
    h / 2 - (lat - cy) * scale,
  ];
  const point = (s) => xy(s.lon, s.lat);
  function path(line) {
    ctx.beginPath();
    line.forEach(([x, y], i) =>
      i ? ctx.lineTo(...xy(x, y)) : ctx.moveTo(...xy(x, y)),
    );
  }
  borders.forEach((line, i) => {
    path(line);
    ctx.closePath();
    ctx.fillStyle = i >= borders.length - 20 ? "#fffef9" : "#f4f6ef";
    ctx.fill();
    ctx.strokeStyle = "#cbd8d2";
    ctx.lineWidth = 1;
    ctx.stroke();
  });
  // Schematic Seine, simplified for orientation
  path([
    [2.41, 48.73],
    [2.41, 48.78],
    [2.39, 48.814],
    [2.368, 48.84],
    [2.354, 48.851],
    [2.333, 48.858],
    [2.3, 48.864],
    [2.28, 48.856],
    [2.255, 48.833],
    [2.23, 48.823],
    [2.22, 48.84],
    [2.235, 48.87],
    [2.263, 48.9],
    [2.3, 48.917],
    [2.33, 48.933],
    [2.31, 48.953],
    [2.25, 48.94],
    [2.19, 48.915],
    [2.16, 48.88],
  ]);
  ctx.strokeStyle = "#aacfe3";
  ctx.lineWidth = 4 * Math.sqrt(zoom);
  ctx.lineJoin = "round";
  ctx.stroke();
  ctx.font = "bold 11px Arial";
  ctx.textAlign = "center";
  ctx.fillStyle = "#748783";
  for (const [text, x, y] of [
    ["SAINT-DENIS", 2.352, 48.94],
    ["NANTERRE", 2.2, 48.9],
    ["MONTREUIL", 2.45, 48.868],
    ["CRÉTEIL", 2.455, 48.788],
    ["VILLEJUIF", 2.362, 48.786],
    ["CLAMART", 2.25, 48.799],
  ])
    ctx.fillText(text, ...xy(x, y));
  positions = [];
  function dot(s, r, fill) {
    const [x, y] = point(s);
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fillStyle = fill;
    ctx.fill();
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = 0.9;
    ctx.stroke();
    positions.push({ s, x, y });
  }
  if (tab === 0) {
    const sorted = [...visible].sort((a, b) => (a.risk ?? -1) - (b.risk ?? -1));
    for (const s of sorted)
      dot(
        s,
        (s.b <= 1 || s.d === 0 ? 4.6 : 2.9) * Math.min(1.7, Math.sqrt(zoom)),
        color(s),
      );
    if (selected) {
      dot(selected, 11, "#143739");
      dot(selected, 7, color(selected));
    }
  } else {
    const lines = currentPlan().moves;
    for (const m of [...lines, ...(move ? [move] : [])]) {
      const a = index[m.src],
        b = index[m.dst];
      ctx.beginPath();
      ctx.moveTo(...point(a));
      ctx.lineTo(...point(b));
      ctx.lineWidth = m === move ? 5 : 2;
      ctx.strokeStyle = m === move ? "#102f33" : "#668681";
      ctx.stroke();
      dot(a, m === move ? 8 : 4, "#007769");
      dot(b, m === move ? 8 : 5, "#dc492b");
    }
  }
}
function zoomBy(n) {
  zoom = Math.min(16, Math.max(1, zoom * n));
  if (zoom === 1) reset();
  else draw();
}
$("plus").onclick = () => zoomBy(1.5);
$("minus").onclick = () => zoomBy(1 / 1.5);
$("reset").onclick = reset;
canvas.onwheel = (e) => {
  e.preventDefault();
  zoomBy(e.deltaY < 0 ? 1.2 : 1 / 1.2);
};
function nearest(e) {
  let dist = 12,
    s;
  for (const p of positions) {
    const r = Math.hypot(p.x - e.offsetX, p.y - e.offsetY);
    if (r < dist) {
      dist = r;
      s = p.s;
    }
  }
  return s;
}
canvas.onpointerdown = (e) => {
  canvas.setPointerCapture(e.pointerId);
  drag = { x: e.clientX, y: e.clientY, cx, cy };
  $("tip").hidden = true;
};
canvas.onpointermove = (e) => {
  if (drag) {
    cx = drag.cx - (e.clientX - drag.x) / scale / 0.658;
    cy = drag.cy + (e.clientY - drag.y) / scale;
    draw();
    return;
  }
  const s = nearest(e),
    tip = $("tip");
  tip.hidden = !s;
  if (s) {
    tip.textContent =
      s.name + " · " + (s.risk == null ? s.status : s.b + " vélos");
    tip.style.left =
      Math.max(0, Math.min(canvas.clientWidth - 220, e.offsetX + 12)) + "px";
    tip.style.top = Math.max(0, e.offsetY - 55) + "px";
  }
};
canvas.onpointerleave = () => {
  $("tip").hidden = true;
};
canvas.onpointercancel = () => {
  drag = null;
};
canvas.onpointerup = (e) => {
  const click = drag && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 6;
  drag = null;
  const s = nearest(e);
  if (!s || !click) return;
  if (!tab) detail(s.id);
  else
    choose(
      currentPlan().moves.findIndex((m) => [m.src, m.dst].includes(s.id)),
    );
};
function panel(title, sub) {
  return (
    '<div class="pad"><h2>' +
    title +
    '</h2><p class="sub">' +
    sub +
    "</p></div>"
  );
}
function row(s, sub) {
  return (
    '<button class="row" data-id="' +
    s.id +
    '"><span><b>' +
    esc(s.name) +
    '</b><br><span class="sub">' +
    esc(sub) +
    '</span></span><span class="pill ' +
    (s.risk >= threshold / 100 ? "hot" : "") +
    '">' +
    (s.risk == null ? s.status : pct(s.risk)) +
    "</span></button>"
  );
}
function filter() {
  selected = null;
  const q = norm($("search").value),
    city = $("city").value,
    k = $("status").value;
  visible = data.stations
    .filter(
      (s) =>
        (!city || s.city === city) &&
        norm(s.name + " " + s.id + " " + s.city).includes(q) &&
        {
          all: true,
          low: s.risk != null && s.b <= 1,
          high: s.risk >= threshold / 100,
          full: s.d === 0 && s.risk != null,
          skip: s.risk == null,
        }[k],
    )
    .sort((a, b) => (b.risk ?? -1) - (a.risk ?? -1) || a.b - b.b);
  updateStats(visible);
  $("export").disabled = !visible.length;
  $("top").innerHTML =
    '<h2>' + (layer === "risk" ? "Risque de pénurie à +1 h" : "Disponibilité par station") + '</h2><span class="sub">' +
    fmt(visible.length) +
    (visible.length === 1 ? " station affichée</span>" : " stations affichées</span>");
  $("side").innerHTML =
    panel("Risque à une heure", "Probabilité estimée de tomber à 0 ou 1 vélo") +
    visible
      .slice(0, count)
      .map((s) => row(s, s.city + " · " + s.b + " vélos · " + s.d + " places"))
      .join("") +
    (visible.length > count
      ? '<button class="row" id="more">Afficher la suite ↓</button>'
      : "") +
    (!visible.length
      ? '<div class="pad">Aucune station pour ces filtres.</div>'
      : "");
  if ($("more"))
    $("more").onclick = () => {
      const scroll = $("side").scrollTop;
      count += 40;
      filter();
      $("side").scrollTop = scroll;
    };
  draw();
}
function detail(id) {
  const s = index[id];
  selected = s;
  cx = s.lon;
  cy = s.lat;
  zoom = 4;
  const near = active
    .filter((t) => t !== s && t.b >= 3)
    .map((t) => [
      t,
      111195 * Math.hypot((s.lon - t.lon) * 0.658, s.lat - t.lat),
    ])
    .sort((a, b) => a[1] - b[1])
    .slice(0, 3);
  $("side").innerHTML =
    '<div class="pad detail"><button class="back" id="back">← Toutes les stations</button><h2>' +
    esc(s.name) +
    '</h2><div class="sub">' +
    esc(s.city) +
    " · Nº " +
    s.id +
    " · " +
    s.status +
    " · " +
    new Date(s.time).toLocaleString("fr-FR", { timeZone: "Europe/Paris" }) +
    "</div><p><b>" +
    s.b +
    " vélos</b> dont " +
    s.e +
    " électriques<br>" +
    s.d +
    " places libres sur " +
    s.c +
    " bornes</p>" +
    (s.risk == null
      ? "<p>Station exclue du calcul.</p>"
      : '<div class="flex"><b>Risque à +1 h</b><b>' +
        pct(s.risk) +
        '</b></div><div class="track"><div style="width:' +
        s.risk * 100 +
        '%"></div></div>') +
    alternatives(s) + (s.risk == null ? "" : '<div id="experiment"></div>') +
    '<p><a href="#reseau/' + s.id + '">Lien vers la station</a></p>' +
    '<h3>Alternatives avec au moins 3 vélos</h3><span class="sub">Distance directe approximative · risque à droite</span></div>' +
    near
      .map(([t, d]) => row(t, Math.round(d) + " m · " + t.b + " vélos"))
      .join("");
  stationLab(s);
  $("back").onclick = () => {
    if (location.hash.startsWith("#reseau/")) location.hash = "reseau";
    reset();
    filter();
  };
  $("side").scrollTop = 0;
  draw();
}
$("side").onclick = (e) => {
  const b = e.target.closest("[data-id],[data-move]");
  if (b) b.dataset.id ? detail(b.dataset.id) : choose(+b.dataset.move);
};
function choose(i) {
  move = currentPlan().moves[i];
  if (!move) return;
  const a = index[move.src],
    b = index[move.dst];
  cx = (a.lon + b.lon) / 2;
  cy = (a.lat + b.lat) / 2;
  zoom = 4;
  document
    .querySelectorAll("[data-move]")
    .forEach((x) => x.classList.toggle("focus", +x.dataset.move === i));
  const el = document.querySelector('[data-move="' + i + '"]');
  $("side").scrollTop = el.offsetTop - $("side").firstChild.offsetTop;
  draw();
}
function csv(rows, name) {
  if (!rows.length) return;
  const clean = (x) => {
    let v = String(x ?? "");
    if (/^\s*[=+@-]/.test(v)) v = "'" + v;
    return '"' + v.replaceAll('"', '""') + '"';
  };
  const blob = new Blob(
    [
      "\ufeff" +
        [Object.keys(rows[0]), ...rows.map((r) => Object.values(r))]
          .map((r) => r.map(clean).join(";"))
          .join("\r\n"),
    ],
    { type: "text/csv;charset=utf-8" },
  );
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function legend(list) {
  $("legend").innerHTML = list
    .map(
      ([c, t]) => '<span><i style="background:' + c + '"></i>' + t + "</span>",
    )
    .join("");
}
function network() {
  $("tools").innerHTML =
    '<input aria-label="Recherche" id="search" placeholder="Nom, commune ou code…"><select aria-label="Commune" id="city"><option value="">Toutes les communes</option>' +
    [...new Set(data.stations.map((s) => s.city))]
      .sort()
      .map((c) => "<option>" + esc(c) + "</option>")
      .join("") +
    '</select><select id="status" aria-label="État"><option value="all">Tous les états</option><option value="low">0 ou 1 vélo</option><option value="high">Alertes à +1 h</option><option value="full">Aucune place</option><option value="skip">Hors calcul</option></select><select aria-label="Couleur des stations" id="layer"><option value="stock">Stock actuel</option><option value="risk">Risque à +1 h</option></select><button id="export">Exporter en CSV ↓</button>';
  for (const id of ["search", "city", "status"])
    $(id).oninput = () => {
      count = 40;
      reset();
      filter();
      if ($("city").value || $("search").value.trim()) fitVisible();
      $("side").scrollTop = 0;
    };
  $("export").onclick = () => csv(visible, "stations");
  $("layer").value = layer;
  $("layer").onchange = () => {
    layer = $("layer").value;
    setLegend();
    filter();
  };
  function setLegend() {
    legend(layer === "risk" ? [
      ["#097c71", "Moins de " + threshold / 2 + " %"],
      ["#cc8013", "De " + threshold / 2 + " à moins de " + threshold + " %"],
      ["#b53928", "Au moins " + threshold + " %"],
      ["#909d9c", "Hors calcul"],
    ] : [
    ["#188679", "5 vélos et plus"],
    ["#d18b17", "2 à 4"],
    ["#dc492b", "0 ou 1"],
    ["#6050ad", "Sans place"],
    ["#909d9c", "Hors calcul"],
  ]);
  }
  setLegend();
  $("note").textContent =
    "Indicateurs sur la sélection. Stations exclues dans le réseau complet · " +
    ["Fermée", "Ancienne", "Anomalie"]
      .map(
        (k) =>
          k + " (" + data.stations.filter((s) => s.status === k).length + ")",
      )
      .join(" · ") +
    ". Rejets de lecture : " +
    data.errors.length +
    ". Cliquez sur un point pour voir les alternatives. Seine schématique.";
  filter();
  citySummary();
}
function transfers() {
  const p = currentPlan(),
    n = p.moves.length;
  $("stats").innerHTML =
    card("Stations desservies", n, "sur " + p.targets + " prioritaires") +
    card("Vélos à transférer", n * 3, "3 vélos par trajet") +
    card("Sans transfert", p.targets - n, "sous les contraintes choisies") +
    card(
      "Distance cumulée",
      km(p.moves.reduce((s, m) => s + m.m, 0)),
      "à vol d’oiseau",
    );
  $("tools").innerHTML =
    '<b>Rayon maximal</b><select id="radius" aria-label="Rayon maximal">' +
    Object.keys(data.plans)
      .map((k) => '<option value="' + k + '">' + km(+k) + "</option>")
      .join("") +
    '</select><label>Trajets <select id="budget"><option value="all">Sans plafond</option><option>10</option><option>25</option><option>50</option></select></label><label>Objectif <select id="strategy"><option value="distance">Distance minimale</option><option value="empty">Stations vides en priorité</option></select></label><span>Plus proche disponible · ' +
    p.greedy +
    " stations · " +
    km(p.greedy_m) +
    '</span><button id="export">Exporter le plan ↓</button>';
  $("strategy").value = strategy;
  $("strategy").onchange = (event) => {
    strategy = event.target.value;
    move = null;
    reset();
    transfers();
  };
  $("budget").value = budget;
  $("budget").onchange = () => {
    budget = $("budget").value;
    move = null;
    reset();
    transfers();
  };
  $("export").disabled = !n;
  $("radius").value = radius;
  $("radius").onchange = (e) => {
    radius = +e.target.value;
    move = null;
    reset();
    transfers();
  };
  $("export").onclick = () =>
    csv(
      p.moves.map((m) => ({
        ...m,
        rayon_m: radius,
        budget,
        strategie: strategy,
        stock_destination: index[m.dst].b,
        depart: index[m.src].name,
        arrivee: index[m.dst].name,
      })),
      "transferts",
    );
  $("top").innerHTML =
    '<h2>Plan de rééquilibrage</h2><span class="sub">Simulation · ' +
    p.donors +
    " donneuses possibles</span>";
  legend([
    ["#007769", "Station donneuse"],
    ["#dc492b", "Station bénéficiaire"],
  ]);
  $("side").innerHTML =
    panel(
      "Transferts proposés",
      "Stock avant → après · cliquez pour localiser",
    ) +
    p.moves
      .map((m, i) => {
        const a = index[m.src],
          b = index[m.dst];
        return (
          '<button class="row" data-move="' +
          i +
          '"><span>' +
          esc(a.name) +
          ' <span class="sub">' +
          a.b +
          " → " +
          (a.b - 3) +
          "</span><br><b>↳ " +
          esc(b.name) +
          '</b> <span class="sub">' +
          b.b +
          " → " +
          (b.b + 3) +
          '</span></span><span class="pill">' +
          m.m +
          " m</span></button>"
        );
      })
      .join("");
  $("note").textContent =
    "Une seule opération par station. Risque calculé avec l’arbre de référence. Départ avec au moins 10 vélos, remplissage ≥ 60 % et risque < 10 %. Arrivée avec 0 ou 1 vélo et au moins 3 places. Le calcul maximise les stations desservies puis minimise la distance directe. Aucun trajet routier ni véhicule logistique simulé.";
  $("side").scrollTop = 0;
  renderScenarios();
  draw();
}
function model() {
  const r = data.metrics;
  $("stats").innerHTML =
    card("Apprentissage", fmt(r.sizes[0]), "14–20 décembre") +
    card("Validation", fmt(r.sizes[1]), "21 et 22 décembre") +
    card("Test chronologique", fmt(r.sizes[2]), "23 et 24 décembre") +
    card("Pénuries observées", fmt(r.events), "sur la période de test");
  $("tools").innerHTML = "<b>Évaluation chronologique · décembre 2026</b>";
  $("model").innerHTML =
    '<article class="pad"><h2>Quatre méthodes comparées</h2><table><tr><th>Méthode</th><th>Brier ↓</th><th>AP ↑</th><th>Précision</th><th>Rappel</th></tr>' +
    Object.entries(r.scores)
      .map(
        ([k, v]) =>
          (k === algorithm ? '<tr class="score-selected"><td>' : "<tr><td>") +
          { boost: "Boosting", stock: "Stock seul", tree: "Arbre", persistence: "Persistance" }[
            k
          ] +
          "</td><td>" +
          fmt4(v.brier) +
          "</td><td>" +
          fmt4(v.ap) +
          "</td><td>" +
          pct(v.precision) +
          "</td><td>" +
          pct(v.recall) +
          "</td></tr>",
      )
      .join("") +
    '</table><br><p>Le score de Brier mesure l’erreur quadratique des probabilités. AP mesure la précision moyenne sur la courbe précision-rappel. Les deux dernières colonnes utilisent un seuil de 50 %.</p></article><article class="pad"><h2>Comment lire le risque ?</h2><p>La probabilité d’observer au plus un vélo environ une heure après le relevé. Les deux modèles utilisent les stocks de vélos, les places libres, les vélos électriques, l’heure et le week-end.</p><br><p>Le boosting combine ' + r.stages + ' petits arbres. L’arbre unique sert de référence pour les transferts. Le sélecteur modifie les alertes et la carte. Onze jours en décembre ne suffisent pas à généraliser à toutes les saisons.</p></article>';
  $("model").insertAdjacentHTML(
    "beforeend",
    '<article class="pad" style="grid-column:1/-1"><h2>Choisir le seuil d’alerte</h2><label>Seuil &nbsp; <input style="accent-color:#007769;vertical-align:middle;width:55%" type="range" min="10" max="90" value="' +
      threshold +
      '" step="10" id="cutoff"> <b id="value"></b></label><p id="tradeoff"></p><p class="sub">Le seuil modifie aussi les alertes dans Réseau. Le plan de transfert garde ses propres contraintes.</p></article>',
  );
  function tradeoff() {
    threshold = +$("cutoff").value;
    const { tp, fp, fn } = r.diagnostics[algorithm].test[threshold];
    $("value").textContent = threshold + " %";
    $("tradeoff").textContent =
      "Sur le test, " +
      fmt(tp) +
      " pénuries détectées, " +
      fmt(fp) +
      " fausses alertes et " +
      fmt(fn) +
      " pénuries manquées. Sur la carte, " +
      fmt(active.filter((s) => s.risk >= threshold / 100).length) +
      " stations déclenchent une alerte.";
  }
  $("cutoff").oninput = tradeoff;
  tradeoff();
  diagnostics();
  $("model").insertAdjacentHTML("beforeend", uncertainty(r));
  $("note").textContent =
    "Échantillon de relevés distincts espacés de 55 à 65 minutes · Alexperiments / Vélib’ Métropole. Les résultats mesurent la prévision du stock publié, sans information sur les trajets individuels.";
}
function fmt4(x) {
  return x.toFixed(4).replace(".", ",");
}
function render() {
  if (!data) return;
  $("workspace").hidden = false;
  $("title").textContent = [
    "État du réseau",
    "Rééquilibrage",
    "Performance du modèle",
    "Rythmes du réseau",
  ][tab];
  document
    .querySelectorAll("nav button")
    .forEach((b) => b.classList.toggle("on", +b.dataset.tab === tab));
  $("grid").hidden = tab >= 2;
  $("model").innerHTML = "";
  selected = move = null;
  reset();
  [network, transfers, model, historyView][tab]();
  if (tab === 0 || tab === 2) {
    $("tools").insertAdjacentHTML("afterbegin", '<select id="algorithm" aria-label="Modèle de risque"><option value="tree">Arbre</option><option value="boost">Boosting</option></select>');
    $("algorithm").value = algorithm;
    $("algorithm").onchange = () => {
      algorithm = $("algorithm").value;
      data.stations.forEach(s => { s.risk = s[algorithm]; });
      if (tab === 0) { filter(); citySummary(); }
      else render();
    };
  }
  document.querySelectorAll("nav button").forEach(b =>
    b.setAttribute("aria-current", +b.dataset.tab === tab ? "page" : "false"));
  $("tip").hidden = true;
}
document.querySelectorAll("nav button").forEach(
  (b) =>
    (b.onclick = () => {
      const destination = "#" + routes[+b.dataset.tab];
      if (location.hash === destination) navigate();
      else location.hash = destination;
    }),
);
async function load() {
  const live = $("source").value === "live";
  $("error").textContent = "";
  $("workspace").hidden = true;
  data = null;
  $("source").disabled = true;
  try {
    if (window.offline) data = window.offline;
    else {
      const response = await fetch("/api/network?live=" + live);
      const res = await response.json();
      if (!response.ok) throw Error(res.detail || "Erreur API");
      data = res;
    }
    data.stations.forEach(s => {
      if (!("tree" in s)) s.tree = s.risk;
      s.risk = s[algorithm];
    });
    index = Object.fromEntries(data.stations.map((s) => [s.id, s]));
    active = data.stations.filter((s) => s.risk != null);
    $("stamp").textContent =
      (live ? "Dernier lot · " : "Archive · ") +
      new Date(data.fetched || data.time).toLocaleString("fr-FR", {
        timeZone: "Europe/Paris",
      }) +
      " · Paris";
    navigate();
  } catch (e) {
    $("error").textContent = e.message;
    $("stamp").textContent = "Indisponible";
  } finally {
    $("source").disabled = !!window.offline;
  }
}
$("source").onchange = load;
window.onresize = draw;
window.onhashchange = () => { if (data) navigate(); };
load();
