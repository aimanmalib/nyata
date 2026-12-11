// Nyata page script. Every verdict comes from /api/check; this file only sends values and draws the answer.
// UI strings come from config/i18n through the #strings block; none are written here.

const S = JSON.parse(document.getElementById("strings").textContent);
const CFG = JSON.parse(document.getElementById("config").textContent);
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const resultEl = $("#result");
const shareEl = $("#share");
const form = $("#manual-form");
let lastValues = null;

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
    const r = await fetch(`/api/check/kit?lang=${CFG.locale}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await r.json();
    if (!r.ok) return showError(data.message || S.home.network_error);
    lastValues = data.input;
    fillForm(data.input);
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
  resultEl.replaceChildren(
    counts,
    el("p", { class: "hint" }, fmt(S.home.checked_count, { n: data.findings.length, v: values })),
    list,
  );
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
  row(S.home.substitution, el("code", {}, f.substitution));
  if (f.inputs_used.length) {
    const used = el("ul", { class: "used" });
    for (const u of f.inputs_used) {
      const [comp, field] = (u.claim_id || "").split(".");
      used.append(el("li", {}, field ? label(comp, field) : u.name, " ", el("b", {}, `${num(u.value)} ${u.unit}`.trim())));
    }
    row(S.home.inputs, used);
  }
  if (f.bound) {
    row(S.home.limit, el("code", {}, `${f.bound.name} = ${num(f.bound.value)} ${f.bound.unit}`));
    const link = el("a", { href: f.bound.source_url, rel: "noopener", target: "_blank" }, f.bound.source_url);
    row(S.home.source, link);
  }
  if (f.margin != null) row(S.home.ratio, el("code", {}, `${num(f.margin)}×`));
  return el(
    "li",
    { class: `finding is-${f.status}` },
    el("div", { class: "finding-head" },
      el("span", { class: `stamp stamp-${f.status}` }, f.status_label),
      el("span", { class: "rule" }, `${S.home.rule} ${f.rule_id}`)),
    el("p", { class: "finding-msg" }, f.message),
    el("details", {}, el("summary", {}, S.home.math), math),
  );
}

// ---------- manual form ----------
function readForm() {
  const body = {};
  for (const input of $$("[name]", form)) {
    const raw = input.value.trim();
    if (!raw) continue;
    const [comp, field] = input.name.split(".");
    const value = input.dataset.kind === "text" ? raw : Number(raw.replace(",", "."));
    (body[comp] ||= {})[field] = Number.isNaN(value) ? raw : value;
  }
  return body;
}

function fillForm(values) {
  for (const input of $$("[name]", form)) input.value = "";
  for (const [comp, fields] of Object.entries(values)) {
    for (const [field, v] of Object.entries(fields)) {
      const input = form.elements.namedItem(`${comp}.${field}`);
      if (input) input.value = String(v);
    }
  }
}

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

async function readListing(text, imgs) {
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
  setTimeout(() => (btn.textContent = S.share.copy), 2000);
});

// ---------- opened from a share link ----------
const notice = $("#share-notice");
if (notice && notice.dataset.found === "yes") {
  fetch(`/api/share/${encodeURIComponent(notice.dataset.shareId)}?lang=${CFG.locale}`)
    .then((r) => (r.ok ? r.json() : Promise.reject()))
    .then((data) => {
      lastValues = data.input;
      fillForm(data.input);
      draw(data);
    })
    .catch(() => showError(S.home.network_error));
}
