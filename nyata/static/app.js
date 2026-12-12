// Nyata page script. Every verdict comes from /api/check; this file only sends values and draws the answer.
// UI strings come from config/i18n through the #strings block; none are written here.

const { slider } = await import(`./slider.js${new URL(import.meta.url).search}`);
const S = JSON.parse(document.getElementById("strings").textContent);
const CFG = JSON.parse(document.getElementById("config").textContent);
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const resultEl = $("#result");
const shareEl = $("#share");
const form = $("#manual-form");
let lastValues = null;
let lastFilled = [];

function el(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else node.setAttribute(k, v);
  }
  for (const kid of kids) if (kid != null) node.append(kid);
  return node;
}

const fmt = (s, vals) => s.replace(/\{(\w+)\}/g, (_, k) => (k in vals ? vals[k] : `{${k}}`));
const num = (x) => (Number.isInteger(x) ? String(x) : String(Math.round(x * 10000) / 10000));
const label = (comp, field) => (S.field[comp] && S.field[comp][field]) || `${comp}.${field}`;

// ---------- example tabs (WAI-ARIA tabs, arrow keys move focus) ----------
const tabs = $$('.examples [role="tab"]');
function selectTab(tab, focus) {
  for (const t of tabs) {
    const on = t === tab;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
    document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
  }
  if (focus) tab.focus();
}
tabs.forEach((tab, i) => {
  tab.addEventListener("click", () => selectTab(tab, false));
  tab.addEventListener("keydown", (e) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (step) selectTab(tabs[(i + step + tabs.length) % tabs.length], true);
  });
});

// ---------- talking to the API ----------
async function check(body, fromReading = false) {
  if (!fromReading) hideTrace();
  resultEl.setAttribute("aria-busy", "true");
  resultEl.replaceChildren(el("p", { class: "empty working" }, S.home.checking));
  shareEl.hidden = true;
  try {
    const where = site();
    const r = await fetch(`/api/check/kit?lang=${CFG.locale}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(where ? { ...body, site: where } : body),
    });
    const data = await r.json();
    if (!r.ok) return showError(data.message || S.home.network_error);
    lastValues = data.input;
    lastFilled = data.sun ? data.sun.filled : [];
    fillForm(data.input, lastFilled);
    draw(data);
    return data;
  } catch {
    showError(S.home.network_error);
  } finally {
    resultEl.setAttribute("aria-busy", "false");
  }
  return null;
}

function showError(message) {
  resultEl.replaceChildren(el("p", { class: "error", role: "alert" }, message));
}

// ---------- drawing the verdict ----------
const ORDER = ["impossible", "inconsistent", "unsupported", "unverifiable", "possible"];

function draw(data) {
  const values = Object.values(data.input).reduce((n, f) => n + Object.keys(f).length, 0);
  const counts = el("ul", { class: "tally" });
  for (const s of ORDER) {
    if (!data.summary[s]) continue;
    counts.append(el("li", { class: `stamp stamp-${s}` }, `${data.summary[s]} ${S.status[s]}`));
  }
  const list = el("ol", { class: "findings" });
  const sorted = [...data.findings].sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status));
  for (const f of sorted) list.append(finding(f));
  const parts = [
    counts,
    el("p", { class: "hint" }, fmt(S.home.checked_count, { n: data.findings.length, v: values })),
    data.sun ? sunPanel(data.sun) : null,
    list,
    data.questions ? askPanel(data.questions) : null,
  ];
  resultEl.replaceChildren(...parts.filter(Boolean));
  const first = $(".slide", list);
  if (first) first.load();
  const ask = $(".ask-text", resultEl);
  if (ask) fitText(ask);
  shareEl.hidden = false;
  $("#share-out").hidden = true;
  reveal();
}

function reveal() {
  const top = $(".readout").getBoundingClientRect().top;
  if (top > window.innerHeight * 0.6 || top < 0) $(".readout").scrollIntoView({ block: "start" });
}

function finding(f) {
  const math = el("dl", { class: "math" });
  const row = (term, ...desc) => math.append(el("dt", {}, term), el("dd", {}, ...desc));
  row(S.home.formula, el("code", {}, f.formula));
  row(S.home.substitution, el("code", { class: "math-sub" }, f.substitution));
  if (f.inputs_used.length) {
    const used = el("ul", { class: "used" });
    for (const u of f.inputs_used) {
      const [comp, field] = (u.claim_id || "").split(".");
      used.append(el("li", {}, field ? label(comp, field) : u.name, " ", el("b", { "data-input": u.claim_id || "" }, `${num(u.value)} ${u.unit}`.trim())));
    }
    row(S.home.inputs, used);
  }
  if (f.bound) {
    row(S.home.limit, el("code", { class: "math-limit" }, `${f.bound.name} = ${num(f.bound.value)} ${f.bound.unit}`));
    const link = el("a", { class: "math-source", href: f.bound.source_url, rel: "noopener", target: "_blank" }, f.bound.source_url);
    row(S.home.source, link);
  }
  if (f.margin != null) row(S.home.ratio, el("code", { class: "math-ratio" }, `${num(f.margin)}×`));
  // The slider (slider.js) appends itself here and rewrites the marked math cells as it moves.
  const card = el(
    "li",
    { class: `finding is-${f.status}` },
    el("div", { class: "finding-head" },
      el("span", { class: `stamp stamp-${f.status}` }, f.status_label),
      el("span", { class: "rule" }, `${S.home.rule} ${f.rule_id}`)),
    el("p", { class: "finding-msg" }, f.message),
  );
  const slide = slider(f, card, { S, el, fmt, num, label, locale: CFG.locale, values: () => lastValues });
  card.append(...[slide, el("details", {}, el("summary", {}, S.home.math), math)].filter(Boolean));
  return card;
}

// ---------- manual form ----------
function readForm() {
  const body = {};
  for (const input of $$("[name]", form)) {
    const raw = input.value.trim();
    if (!raw || input.dataset.filled === raw) continue; // a value the location filled is looked up again
    const [comp, field] = input.name.split(".");
    const value = input.dataset.kind === "text" ? raw : Number(raw.replace(",", "."));
    (body[comp] ||= {})[field] = Number.isNaN(value) ? raw : value;
  }
  return body;
}

function fillForm(values, filled = []) {
  for (const input of $$("[name]", form)) {
    input.value = "";
    input.removeAttribute("data-filled");
  }
  for (const [comp, fields] of Object.entries(values)) {
    for (const [field, v] of Object.entries(fields)) {
      const input = form.elements.namedItem(`${comp}.${field}`);
      if (!input) continue;
      input.value = String(v);
      if (filled.includes(`${comp}.${field}`)) input.dataset.filled = input.value;
    }
  }
}
form.addEventListener("input", (e) => e.target.removeAttribute("data-filled"));

form.addEventListener("submit", (e) => {
  e.preventDefault();
  check(readForm());
});
// Clear empties the check. fillForm never calls form.reset(): browsers fire this event for script resets too.
form.addEventListener("reset", () => {
  lastValues = null;
});

for (const btn of $$(".run-example")) {
  btn.addEventListener("click", () => readListing(btn.dataset.text, []));
}


// ---------- reading a listing: Reason · Connect · Act · Prove (PRD K19) ----------
// The model only reads. The person confirms the values; /api/check/kit decides; /api/explain words it.
const trace = $("#trace");
const bannerEl = $("#read-banner");
const reader = $("#reader");
const filesInput = $("#listing-images");
const thumbs = $("#thumbs");
let files = [];
let readFiles = [];

function stage(name, state, note, vars = {}) {
  const li = $(`.step[data-stage="${name}"]`, trace);
  li.dataset.state = state;
  $(".step-note", li).textContent = fmt(S.read.stage[name][note || state], vars);
}

function resetTrace() {
  trace.hidden = false;
  for (const name of Object.keys(S.read.stage)) stage(name, "waiting");
  bannerEl.hidden = true;
}

function hideTrace() {
  trace.hidden = true;
  bannerEl.hidden = true;
}

function drawThumbs() {
  for (const img of $$("img", thumbs)) URL.revokeObjectURL(img.src);
  thumbs.replaceChildren(
    ...files.map((f, i) => {
      const drop = el("button", { type: "button", class: "icon-btn", "aria-label": fmt(S.read.remove_image, { name: f.name }) }, cross());
      drop.addEventListener("click", () => {
        files.splice(i, 1);
        drawThumbs();
      });
      return el("li", {}, el("img", { src: URL.createObjectURL(f), alt: "" }), el("span", {}, f.name), drop);
    }),
  );
  thumbs.hidden = files.length === 0;
}

function cross() {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", "M4 4l8 8M12 4l-8 8");
  svg.append(path);
  return svg;
}

filesInput.addEventListener("change", () => {
  files = [...files, ...filesInput.files].slice(0, CFG.maxImages);
  filesInput.value = "";
  drawThumbs();
});

reader.addEventListener("submit", (e) => {
  e.preventDefault();
  readListing($("#listing-text").value, files);
});

// One reading at a time: a second click while the first still streams would race it for the result area.
let reading = false;

async function readListing(text, imgs) {
  if (reading) return;
  reading = true;
  resetTrace();
  shareEl.hidden = true;
  lastValues = null;
  readFiles = [...imgs];
  resultEl.setAttribute("aria-busy", "true");
  resultEl.replaceChildren(el("p", { class: "empty working" }, S.read.stage.reason.running));
  stage("reason", "running");
  reveal();
  const body = new FormData();
  body.append("text", text || "");
  for (const f of imgs) body.append("images", f, f.name);
  try {
    const r = await fetch(`/api/read?lang=${CFG.locale}`, { method: "POST", body });
    if (!r.ok) {
      const data = await r.json().catch(() => ({}));
      stage("reason", "waiting");
      return showError(data.message || S.home.network_error);
    }
    let count = 0;
    await events(r.body, (name, data) => {
      if (name === "reading") {
        count = data.claims.length;
        showBanner(data.banner);
        confirmStep(data);
      } else if (name === "stage") {
        stage(data.stage, data.state, null, { n: count });
      }
    });
  } catch {
    stage("reason", "waiting");
    showError(S.home.network_error);
  } finally {
    reading = false;
    resultEl.setAttribute("aria-busy", "false");
  }
}

// Server-sent events over a POST body (EventSource only speaks GET).
async function events(stream, on) {
  const source = stream.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await source.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    let cut;
    while ((cut = buf.indexOf("\n\n")) >= 0) {
      const block = buf.slice(0, cut);
      buf = buf.slice(cut + 2);
      let name = "message";
      let data = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event: ")) name = line.slice(7);
        else if (line.startsWith("data: ")) data += line.slice(6);
      }
      on(name, data ? JSON.parse(data) : {});
    }
  }
}

function showBanner(banner) {
  bannerEl.hidden = !banner;
  if (!banner) return;
  bannerEl.dataset.kind = banner.kind;
  bannerEl.textContent = banner.message;
}

function evidence(c) {
  const p = c.provenance;
  if (p.kind === "quote") return el("p", { class: "evidence" }, el("span", {}, S.read.evidence_quote), " ", el("q", {}, p.quote));
  if (p.kind === "image_region") {
    const fig = el("p", { class: "evidence" }, el("span", {}, fmt(S.read.evidence_image, { n: p.image_index + 1 })));
    const file = readFiles[p.image_index];
    if (file) fig.append(crop(file, p.bbox));
    if (p.quote) fig.append(" ", el("q", {}, p.quote));
    return fig;
  }
  return el("p", { class: "evidence" }, el("span", {}, S.read.evidence_assumption));
}

// The picture area the value was read from, cut out of the person's own upload (never sent back by the server).
function crop(file, [x0, y0, x1, y1]) {
  const canvas = el("canvas", { class: "crop", role: "img", "aria-label": file.name });
  const img = new Image();
  img.onload = () => {
    const pad = 0.02;
    const sx = Math.max(0, x0 - pad) * img.naturalWidth;
    const sy = Math.max(0, y0 - pad) * img.naturalHeight;
    const sw = (Math.min(1, x1 + pad) * img.naturalWidth) - sx;
    const sh = (Math.min(1, y1 + pad) * img.naturalHeight) - sy;
    const scale = Math.min(1, 480 / sw, 160 / sh);
    canvas.width = Math.max(1, Math.round(sw * scale));
    canvas.height = Math.max(1, Math.round(sh * scale));
    canvas.getContext("2d").drawImage(img, sx, sy, sw, sh, 0, 0, canvas.width, canvas.height);
    URL.revokeObjectURL(img.src);
  };
  img.src = URL.createObjectURL(file);
  return canvas;
}

function confirmStep(data) {
  if (!data.claims.length) {
    const kids = [el("p", { class: "empty" }, S.read.none_found)];
    resultEl.replaceChildren(...kids);
    $("#manual").open = true;
    return;
  }
  const list = el("ul", { class: "claims" });
  data.claims.forEach((c, i) => {
    const id = `claim-${i}`;
    const name = el("label", { class: "claim-name", for: id }, c.label, " ", el("span", {}, c.component_label));
    const input = el("input", {
      id, type: "text", inputmode: "decimal", autocomplete: "off", spellcheck: "false",
      "data-claim": c.id, "data-kind": c.kind,
    });
    input.value = String(c.value);
    if (c.kind === "text") input.readOnly = true;
    const box = el("span", { class: "input-unit" }, input, c.unit ? el("span", { class: "unit" }, c.unit) : null);
    const drop = el("button", { type: "button", class: "icon-btn", "aria-label": fmt(S.read.remove_claim, { label: c.label }) }, cross());
    const row = el("li", { class: "claim" }, name, el("div", { class: "claim-value" }, box, drop), evidence(c));
    drop.addEventListener("click", () => row.remove());
    list.append(row);
  });
  const run = el("button", { type: "button", class: "btn btn-main", id: "confirm-run" }, S.read.confirm_run);
  run.addEventListener("click", () => confirmAndCheck(list));
  const parts = [el("h3", {}, S.read.confirm_heading), el("p", { class: "hint" }, S.read.confirm_hint), list];
  if (data.dropped) parts.push(el("p", { class: "hint" }, fmt(S.read.dropped, { n: data.dropped })));
  parts.push(run);
  resultEl.replaceChildren(el("div", { class: "confirm" }, ...parts));
  reveal();
}

async function confirmAndCheck(list) {
  const body = {};
  for (const input of $$("input[data-claim]", list)) {
    const raw = input.value.trim();
    if (!raw) continue;
    const [comp, field] = input.dataset.claim.split(".");
    const value = input.dataset.kind === "text" ? raw : Number(raw.replace(",", "."));
    (body[comp] ||= {})[field] = Number.isNaN(value) ? raw : value;
  }
  stage("connect", "running");
  const data = await check(body, true);
  if (!data) return stage("connect", "waiting");
  const limits = new Set(data.findings.filter((f) => f.bound).map((f) => f.bound.name)).size;
  stage("connect", "done", null, { n: limits });
  stage("act", "done", null, { n: data.findings.length });
  stage("prove", "running");
  try {
    const r = await fetch(`/api/explain?lang=${CFG.locale}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data.input),
    });
    const words = await r.json();
    if (!r.ok || !words.sentences.length) return stage("prove", "waiting");
    const plain = el(
      "section", { class: "plain" },
      el("h3", {}, S.read.plain_heading),
      ...words.sentences.map((s) => el("p", {}, el("span", { class: "rule" }, s.rule_id), " ", s.text)),
      el("p", { class: "hint" }, words.source === "model" ? S.read.plain_model : S.read.plain_template),
    );
    $(".findings", resultEl).before(plain);
    stage("prove", "done", words.source === "model" ? "model" : "template");
  } catch {
    stage("prove", "waiting");
  }
}

// ---------- where the panels sit: sun hours from PVGIS, cross-checked with NASA (server side) ----------
const placeSel = $("#site-place");
const coordsBox = $("#site-coords");
const coord = (id) => $(id).value.trim().replace(",", ".");

function site() {
  if (placeSel.value !== "coords") return { place: Number(placeSel.value) };
  const lat = Number(coord("#site-lat"));
  const lon = Number(coord("#site-lon"));
  if (!coord("#site-lat") || !coord("#site-lon") || Number.isNaN(lat) || Number.isNaN(lon)) return null;
  return { lat, lon };
}

// A new place looks the sun up again: values the last place filled are dropped, typed ones stay.
function recheck() {
  if (!lastValues) return;
  const body = structuredClone(lastValues);
  for (const id of lastFilled) {
    const [comp, field] = id.split(".");
    if (body[comp]) delete body[comp][field];
  }
  check(body, !trace.hidden);
}

placeSel.addEventListener("change", () => {
  coordsBox.hidden = placeSel.value !== "coords";
  if (coordsBox.hidden || site()) recheck();
});
for (const id of ["#site-lat", "#site-lon"]) $(id).addEventListener("change", () => site() && recheck());

function monthName(m, style = "long") {
  return new Intl.DateTimeFormat(CFG.locale, { month: style, timeZone: "UTC" }).format(Date.UTC(2026, m - 1, 1));
}

function svgEl(tag, attrs) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
}

// Twelve months of full-sun hours; the worst month in the accent, the yearly average as a dashed rule.
function sunChart(sun) {
  const W = 360;
  const H = 120;
  const base = 96;
  const top = 12;
  const gap = 6;
  const bw = (W - gap * 11) / 12;
  const most = Math.max(...sun.monthly) * 1.1;
  const y = (h) => base - (h / most) * (base - top);
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "sun-chart", role: "img", "aria-label": S.site.chart });
  sun.monthly.forEach((h, i) => {
    const cls = i + 1 === sun.worst_month.month ? " worst" : "";
    const x = i * (bw + gap);
    const bar = svgEl("rect", { x, y: y(h), width: bw, height: base - y(h), rx: 2, class: `bar${cls}` });
    const tip = svgEl("title", {});
    tip.textContent = `${monthName(i + 1)}: ${num(h)} h`;
    bar.append(tip);
    const tick = svgEl("text", { x: x + bw / 2, y: H - 6, class: `tick${cls}` });
    tick.textContent = monthName(i + 1, "narrow");
    svg.append(bar, tick);
  });
  const avg = y(sun.peak_sun_hours);
  svg.append(svgEl("line", { x1: 0, x2: W, y1: avg, y2: avg, class: "avg" }));
  svg.append(svgEl("line", { x1: 0, x2: W, y1: base, y2: base, class: "base" }));
  return svg;
}

function sunPanel(sun) {
  const where = sun.place ? sun.place.name : fmt(S.site.coords, { lat: sun.lat, lon: sun.lon });
  const box = el("section", { class: "sun" }, el("h3", {}, fmt(S.site.heading, { place: where })));
  if (sun.peak_sun_hours == null) {
    box.append(el("p", { class: "sun-down" }, S.site.down));
    return box;
  }
  const flat = sun.plane === "horizontal";
  box.append(
    el("p", { class: "sun-lead" }, fmt(flat ? S.site.average_flat : S.site.average, { h: num(sun.peak_sun_hours) })),
    sunChart(sun),
  );
  const facts = el("ul", { class: "sun-facts" });
  const worst = { month: monthName(sun.worst_month.month), h: num(sun.worst_month.peak_sun_hours) };
  facts.append(el("li", {}, fmt(S.site.worst, worst)));
  if (sun.min_ambient_c != null) facts.append(el("li", {}, fmt(S.site.cold, { c: num(sun.min_ambient_c) })));
  const src = sun.source;
  const said = fmt(flat ? S.site.source_flat : S.site.source, { name: src.name, db: src.database || "", owner: src.owner });
  facts.append(el("li", {}, el("a", { href: src.url, rel: "noopener", target: "_blank" }, said)));
  const cc = sun.cross_check;
  if (cc) {
    const d = (cc.difference_pct > 0 ? "+" : "") + num(cc.difference_pct);
    const line = fmt(S.site.cross, { name: cc.name, main: src.name, a: num(cc.pvgis_horizontal), b: num(cc.nasa_horizontal), d });
    facts.append(el("li", {}, el("a", { href: cc.url, rel: "noopener", target: "_blank" }, line)));
  }
  box.append(facts, el("p", { class: "hint" }, S.site.assumed));
  return box;
}

// ---------- draft questions to the seller: the person sends them, never Nyata ----------
// The draft box grows to its text so nothing hides behind a scrollbar.
function fitText(area) {
  area.style.height = "auto";
  area.style.height = `${area.scrollHeight + 2}px`;
}

function askPanel(q) {
  const langs = Object.keys(q.text);
  let lang = langs.includes(CFG.locale) ? CFG.locale : langs[0];
  const text = el("textarea", { class: "ask-text", readonly: "", rows: "3", "aria-label": S.ask.heading });
  const pick = el("div", { class: "seg", role: "radiogroup", "aria-label": S.ask.language });
  const show = () => {
    text.value = q.text[lang];
    if (text.isConnected) fitText(text);
  };
  for (const code of langs) {
    const id = `ask-${code}`;
    const radio = el("input", { type: "radio", name: "ask-lang", id, value: code });
    radio.checked = code === lang;
    radio.addEventListener("change", () => {
      lang = code;
      show();
    });
    pick.append(radio, el("label", { for: id, lang: code }, q.languages[code]));
  }
  show();
  const copy = el("button", { type: "button", class: "btn btn-line" }, S.ask.copy_text);
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(text.value);
    } catch {
      text.select();
      document.execCommand("copy");
    }
    copy.textContent = S.ask.copied;
    setTimeout(() => (copy.textContent = S.ask.copy_text), 2000);
  });
  const head = [el("h3", {}, S.ask.heading), el("p", { class: "hint" }, S.ask.hint)];
  return el("section", { class: "ask" }, ...head, pick, text, el("div", { class: "ask-actions" }, copy));
}

// ---------- share links ----------
$("#share-make").addEventListener("click", async () => {
  if (!lastValues) return;
  try {
    const r = await fetch(`/api/share?lang=${CFG.locale}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(lastValues),
    });
    const data = await r.json();
    if (!r.ok) return showError(data.message || S.home.network_error);
    const url = new URL(data.path, location.origin);
    url.searchParams.set("lang", CFG.locale);
    $("#share-url").value = url.href;
    $("#share-out").hidden = false;
    $("#share-url").select();
  } catch {
    showError(S.home.network_error);
  }
});
$("#share-copy").addEventListener("click", async () => {
  const btn = $("#share-copy");
  try {
    await navigator.clipboard.writeText($("#share-url").value);
  } catch {
    $("#share-url").select();
    document.execCommand("copy");
  }
  btn.textContent = S.share.copied;
  setTimeout(() => (btn.textContent = S.share.copy_link), 2000);
});

// ---------- opened from a share link ----------
const notice = $("#share-notice");
if (notice && notice.dataset.found === "yes") {
  fetch(`/api/share/${encodeURIComponent(notice.dataset.shareId)}?lang=${CFG.locale}`)
    .then((r) => (r.ok ? r.json() : Promise.reject()))
    .then((data) => {
      lastValues = data.input;
      lastFilled = [];
      fillForm(data.input);
      draw(data);
    })
    .catch(() => showError(S.home.network_error));
}
