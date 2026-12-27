"use strict";

let budget = "all";
let algorithm = "tree";
let layer = "stock";

let strategy = "distance";
const shortest = () => budget === "all" ? data.plans : data.budgets[budget];
const scenarios = () => strategy === "empty" ? data.priority_plans[budget] : shortest();
const currentPlan = () => scenarios()[radius];
const sum = (rows, key) => rows.reduce((total, row) => total + row[key], 0);
const rate = (n, d) => d ? fmt(100 * n / d) + " %" : "—";

function updateStats(rows) {
  const valid = rows.filter(s => s.risk != null);
  $("stats").innerHTML =
    card("Stations exploitables", fmt(valid.length), "sur " + fmt(rows.length) + " sélectionnées") +
    card("Vélos disponibles", fmt(sum(valid, "b")), fmt(sum(valid, "e")) + " électriques") +
    card("Stations vides", valid.filter(s => !s.b).length,
         valid.filter(s => !s.d).length + " sans place libre") +
    card("Alertes à une heure", valid.filter(s => s.risk >= threshold / 100).length,
         "seuil ≥ " + threshold + " % · " + (algorithm === "tree" ? "arbre" : "boosting"));
}

function riskColor(s) {
  return s.risk == null ? "#909d9c" : s.risk >= threshold / 100 ? "#b53928" :
    s.risk >= threshold / 200 ? "#cc8013" : "#097c71";
}

function alternatives(s) {
  if (s.risk == null) return "";
  return `<div class="compare"><span>Arbre <b>${pct(s.tree)}</b></span>
    <span>Boosting <b>${pct(s.boost)}</b></span></div>`;
}

function renderScenarios() {
  const p = currentPlan();
  const base = shortest()[radius], urgent = data.priority_plans[budget][radius];
  const extra = sum(urgent.moves,"m") - sum(base.moves,"m");
  $("model").innerHTML = `<article class="pad full">
    <h2>Stations vides desservies · ${p.empty_served} sur ${p.empty_total}</h2>
    <p id="trade" aria-live="polite">À couverture égale (${p.moves.length} trajets), la priorité aux stations vides
    en dessert ${urgent.empty_served} contre ${base.empty_served} au plus court.
    Surplus de distance à vol d’oiseau · ${fmt(extra)} m.</p>
    <h2>Quel rayon choisir ?</h2>
    <div class="scenarios">${Object.entries(scenarios()).map(([r, item]) =>
      `<button data-radius="${r}" aria-pressed="${Number(r) === radius}">
        <span>${km(+r)}</span><b>${item.moves.length} / ${item.targets}</b>
        <span class="meter"><i style="width:${100 * item.moves.length / (item.targets || 1)}%"></i></span>
        ${km(sum(item.moves, "m"))} cumulés</button>`).join("")}</div>
    <p>${p.isolated.length} station(s) sans donneuse à portée. Les
      ${p.unserved.length - p.isolated.length} autres stations non desservies ont une donneuse à portée,
      mais les contraintes de disponibilité ou de budget limitent le plan.</p>
    ${p.unserved.length ? `<details><summary>Voir les stations sans transfert (${p.unserved.length})</summary>
      <div class="unserved">${p.unserved.map(id =>
        `<button data-station="${id}">${esc(index[id].name)} · ${p.isolated.includes(id) ? "hors rayon" : "non retenue"}</button>`).join("")}</div></details>` : ""}
  </article>`;
  document.querySelectorAll("[data-radius]").forEach(b => b.onclick = () => {
    $("radius").value = b.dataset.radius;
    $("radius").onchange({target: $("radius")});
  });
  document.querySelectorAll("[data-station]").forEach(b => b.onclick = () => {
    location.hash = "reseau/" + b.dataset.station;
    $("grid").scrollIntoView();
  });
}

function diagnostics() {
  const r = data.metrics;
  const d = r.diagnostics[algorithm];
  const ece = d.calibration.reduce((s, x) => s + x.n * Math.abs(x.predicted - x.observed), 0) / r.sizes[2];
  $("model").insertAdjacentHTML("beforeend", `<article class="pad">
    <h2>Fiabilité des probabilités</h2>
    <p class="sub">Par tranche de risque · <b class="pred">prévu</b> et <b class="obs">observé</b> · effectif à droite</p>
    <div class="reliability">${d.calibration.map(x => `<div>
      <span>${x.bin * 10}–${(x.bin + 1) * 10} %</span>
      <div><i style="width:${x.predicted * 100}%"></i><i style="width:${x.observed * 100}%"></i></div>
      <span>${pct(x.predicted)} / ${pct(x.observed)}</span><span>${fmt(x.n)}</span>
    </div>`).join("")}</div>
    <p>Écart absolu moyen pondéré par les effectifs (ECE) · <b>${fmt(ece * 100)} points</b>.</p>
    <p class="sub">Tranches de 10 points sans les classes vides. Les petits groupes sont plus incertains.</p>
    </article><article class="pad">
    <h2>Coût d’une pénurie manquée</h2>
    <label>Une pénurie manquée vaut <select id="cost">${[1,2,3,5,10].map(v => `<option>${v}</option>`).join("")}</select> fausse(s) alerte(s).</label>
    <div class="advice" id="advice" aria-live="polite"></div>
    <button id="apply">Appliquer le seuil conseillé</button>
    <p class="sub">Le seuil minimise le coût sur les 21 et 22 décembre uniquement. En cas d’égalité, on conserve le seuil le plus élevé. Les résultats ci-dessus portent sur les 23 et 24.</p>
    </article>`);
  $("cost").onchange = () => {
    const cost = v => v.fp + Number($("cost").value) * v.fn;
    const best = Object.keys(d.validation).sort((a,b) => cost(d.validation[a]) - cost(d.validation[b]) || b - a)[0];
    const x = d.test[best];
    $("advice").innerHTML = `Seuil conseillé <b>${best} %</b><br>Sur le test · ${fmt(x.fp)} fausses alertes et ${fmt(x.fn)} pénuries manquées. Coût total de ${fmt(cost(x))} unités contre ${fmt(cost(d.test["50"]))} au seuil de 50 %.`;
    $("apply").onclick = () => {
      $("cutoff").value = best;
      $("cutoff").oninput();
      $("cutoff").focus();
    };
  };
  $("cost").onchange();
}

function historyView() {
  const rows = data.metrics.history;
  const days = [...new Set(rows.map(r => r.day))];
  const total = sum(rows,"n");
  $("stats").innerHTML = card("Paires de relevés",fmt(total),"55 à 65 min d’écart") +
    card("Pénuries à +1 h",fmt(sum(rows,"events")),rate(sum(rows,"events"),total) + " des paires") +
    card("Déjà à 0 ou 1 vélo",fmt(sum(rows,"low")),"au premier relevé") +
    card("Créneaux observés",fmt(rows.length),"sur " + days.length * 24 + " heures");
  $("tools").innerHTML = `<label>Indicateur <select id="measure"><option value="events">Pénuries à +1 h</option><option value="low">Pénuries au départ</option></select></label>
    <button id="export">Exporter les créneaux ↓</button>`;
  $("export").onclick = () => csv(rows, "historique-decembre");
  $("measure").onchange = () => {
    const key = $("measure").value;
    const hours = Array.from({length:24}, (_,i) => i);
    const palette = ["#d9f1e7","#99d7bc","#48b79d","#12857a","#09575a","#103337"];
    const heat = value => palette[Math.min(5,Math.floor(value * 40))];
    const cells = new Map(rows.map(r => [r.day * 24 + r.hour, r]));
    $("model").innerHTML = `<article class="pad full">
      <h2>Fréquence des pénuries · 14–24 décembre 2026</h2>
      <div class="heatScroll"><div class="heat"><span>Paris</span>
      ${hours.map(h => `<span>${h} h</span>`).join("")}
      ${days.map(day => `<b>${day} déc.</b>` + hours.map(h => {
        const r = cells.get(day * 24 + h);
        if (!r) return '<i title="Sans observation"></i>';
        const title = `${day} décembre, ${h} h · ${rate(r[key],r.n)} sur ${fmt(r.n)} paires`;
        return `<button data-slot="${day * 24 + h}" aria-label="${title}" title="${title}" style="background:${heat(r[key]/r.n)}"></button>`;
      }).join("")).join("")}</div></div>
      <div class="key">${palette.map((c,i) => `<span><i style="background:${c}"></i>${i === 5 ? "≥ " : ""}${fmt(i * 2.5)} %</span>`).join("")}<span><i></i>Sans observation</span></div>
      <div class="advice" id="slot" aria-live="polite"></div></article>`;
    const select = b => {
      const row = cells.get(+b.dataset.slot);
      document.querySelector(".heat .chosen")?.classList.remove("chosen");
      b.classList.add("chosen");
      $("slot").innerHTML = `<b>${row.day} décembre · ${row.hour} h</b> &nbsp; ${fmt(row[key])} cas sur ${fmt(row.n)} paires (${rate(row[key], row.n)}). Au départ, ${rate(row.low,row.n)} des relevés indiquent au plus un vélo. Une heure plus tard, cette part atteint ${rate(row.events,row.n)}.`;
    };
    document.querySelectorAll("[data-slot]").forEach(b => {
      b.onfocus = b.onclick = b.onmouseenter = () => select(b);
    });
    select(document.querySelector("[data-slot]"));
  };
  $("measure").onchange();
  $("note").textContent = "Heure de départ à Paris. Chaque case décrit les paires disponibles, pas forcément les mêmes stations. Les cases blanches sont des lacunes, pas des zéros. Les données agrégées ne permettent pas de suivre les déplacements individuels.";
}

// Keep the archive shareable without persisting user data.
const routes = ["reseau", "transferts", "modele", "historique"];
function navigate() {
  const [name, code] = location.hash.slice(1).split("/");
  tab = Math.max(0, routes.indexOf(name));
  render();
  if (tab === 0 && code && Object.hasOwn(index, code)) detail(code);
}

function citySummary() {
  const groups = new Map();
  for (const s of active) {
    if (!groups.has(s.city)) groups.set(s.city, []);
    groups.get(s.city).push(s);
  }
  const metrics = Array.from(groups, ([city, rows]) => ({
    city, stations: rows.length, bikes: sum(rows,"b"), docks: sum(rows,"d"),
    shortages: rows.filter(s => s.b <= 1).length,
    alerts: rows.filter(s => s.risk >= threshold / 100).length,
    meanRisk: Number((sum(rows,"risk") / rows.length).toFixed(5)),
  }));
  $("model").innerHTML = `<article class="pad full">
    <div class="cityTitle"><div><h2>Comparer les communes</h2>
      <p class="sub">Ensemble du réseau · stations exploitables · risque moyen par station à +1 h</p></div>
      <label>Trier par <select id="sortCities"><option value="alerts">Nombre d’alertes</option>
       <option value="meanRisk">Risque moyen</option><option value="shortages">0 ou 1 vélo</option>
       <option value="stations">Stations</option></select></label>
       <button id="exportCities">Exporter en CSV ↓</button></div>
    <div class="cityList"><table><thead><tr><th>Commune</th><th>Stations</th><th>Vélos</th><th>Places libres</th>
      <th>0 ou 1 vélo</th><th>Alertes</th><th>Risque moyen</th></tr></thead><tbody id="cities"></tbody></table></div>
      <p class="sub">Cliquez sur une commune pour la localiser. Les moyennes des petites communes sont plus sensibles aux variations d’une seule station.</p></article>`;
  $("sortCities").onchange = () => {
    const key = $("sortCities").value;
    metrics.sort((a,b) => b[key] - a[key] || a.city.localeCompare(b.city,"fr"));
    $("cities").innerHTML = metrics.map((v,i) => `<tr>
      <td><button data-city="${i}">${esc(v.city)}</button></td>
      <td>${v.stations}</td><td>${fmt(v.bikes)}</td><td>${fmt(v.docks)}</td>
      <td>${v.shortages}</td><td>${v.alerts}</td><td><span class="meter"><i style="width:${v.meanRisk * 100}%"></i></span>${rate(v.meanRisk,1)}</td></tr>`).join("");
  };
  $("cities").onclick = e => {
    const b = e.target.closest("[data-city]");
    if (!b) return;
    $("city").value = metrics[+b.dataset.city].city;
    $("search").value = "";
    $("status").value = "all";
    $("city").oninput();
    $("stats").scrollIntoView();
  };
  $("exportCities").onclick = () => csv(metrics,"communes");
  $("sortCities").onchange();
}

function fitVisible() {
  if (!visible.length || !canvas.clientWidth) return;
  const x = visible.map(s => s.lon), y = visible.map(s => s.lat);
  const xMin = Math.min(...x), xMax = Math.max(...x);
  const yMin = Math.min(...y), yMax = Math.max(...y);
  cx = (xMin + xMax) / 2;
  cy = (yMin + yMax) / 2;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  const base = Math.min(w / 0.27, h / 0.224);
  zoom = Math.min(12, 0.82 * w / ((xMax-xMin) * 0.658 * base), 0.82 * h / ((yMax-yMin)*base));
  draw();
}

function uncertainty(r) {
  const z = r.paired;
  const signed = n => n.toFixed(6).replace(".", ",");
  return `<article class="pad full">
    <h2>Le gain est-il stable ?</h2>
    <p>Écart de Brier entre boosting et arbre · <b>${signed(z.delta)}</b>.
    Intervalle à 95 % par rééchantillonnage des stations · [${z.interval.map(signed).join(" à ")}].</p>
    <p>${z.interval[0] <= 0 && z.interval[1] >= 0 ? "L’intervalle contient zéro. Ces mesures ne suffisent pas à établir un avantage durable." : "La comparaison reste limitée à deux jours."}</p>
    <p class="sub">${fmt(z.draws)} tirages avec remise de ${fmt(z.stations)} stations.
    Chaque station conserve ses relevés des deux jours. Cette méthode ne mesure pas l’incertitude liée aux saisons.</p>
    <table><thead><tr><th>Test</th><th>Paires</th><th>Brier arbre</th><th>Brier boosting</th></tr></thead><tbody>
    ${r.by_day.map(day => `<tr><td>${day.day} déc.</td><td>${fmt(day.n)}</td>
      <td>${fmt4(day.tree.brier)}</td><td>${fmt4(day.boost.brier)}</td></tr>`).join("")}</tbody></table>
  </article>`;
}

function scoreReading(models, x) {
  function traverse(nodes, trace) {
    let i = 0;
    while (nodes[i][0] >= 0) {
      const [feature, cutoff, left, right] = nodes[i];
      const lower = x[feature] <= cutoff;
      if (trace) trace.push({feature, cutoff, lower});
      i = lower ? left : right;
    }
    return nodes[i][4];
  }
  const path = [];
  const logit = models.boost.trees.reduce((v,t) => v + traverse(t), models.boost.base);
  return {tree: traverse(models.tree, path), boost: 1 / (1 + Math.exp(-logit)), path};
}

function stationFeatures(s) {
  const local = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Paris", hour: "2-digit", hourCycle: "h23", weekday: "short"
  }).formatToParts(new Date(s.time));
  const parts = Object.fromEntries(local.map(v => [v.type,v.value]));
  return [s.b, s.d, s.e, +parts.hour, Number(["Sat","Sun"].includes(parts.weekday))];
}

function stationLab(s) {
  if (s.risk == null) return;
  const inputs = stationFeatures(s);
  const total = s.b + s.d;
  const labels = ["Vélos", "Places", "Électriques", "Heure", "Week-end"];
  $("experiment").innerHTML = `<details><summary>Tester un autre stock</summary>
    <p class="sub">Sur les ${total} emplacements utilisables à l’heure du relevé.</p>
    <label>Vélos <input id="stock" type="range" min="0" max="${total}" value="${s.b}"> <output id="stockValue"></output></label>
    <label>Électriques <input id="electric" type="range" min="0" max="${s.b}" value="${s.e}"> <output id="electValue"></output></label>
    <div id="simulated" aria-live="polite"></div>
    <button class="back" id="restore">Stock initial</button>
    <p class="sub">Les scores décrivent des relevés comparables. Ils ne mesurent pas l’effet causal d’un transfert.</p>
    </details>`;
  function refresh() {
    const b = +$("stock").value;
    $("electric").max = b;
    const e = +$("electric").value;
    $("stockValue").textContent = b;
    $("electValue").textContent = e;
    const result = scoreReading(data.models, [b, total-b, e, inputs[3], inputs[4]]);
    const steps = result.path.map(({feature,lower,cutoff}) =>
      feature === 4 ? (lower ? "En semaine" : "Week-end") :
      labels[feature] + (lower ? " ≤ " + Math.floor(cutoff) : " ≥ " + (Math.floor(cutoff)+1)));
    $("simulated").innerHTML = `<p>${total-b} places libres · ${b-e} mécaniques</p>
      <b>Arbre ${pct(result.tree)} · Boosting ${pct(result.boost)}</b>
      <p class="sub">Chemin de l’arbre<br>${steps.join(" → ")}</p>`;
  }
  $("stock").oninput = $("electric").oninput = refresh;
  $("restore").onclick = () => {
    $("stock").value = s.b;
    $("electric").max = s.b;
    $("electric").value = s.e;
    refresh();
  };
  refresh();
}
