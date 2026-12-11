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
async function check(body) {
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
  } catch {
    showError(S.home.network_error);
  } finally {
    resultEl.setAttribute("aria-busy", "false");
  }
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
  btn.addEventListener("click", () => check(JSON.parse(btn.dataset.claims)));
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
