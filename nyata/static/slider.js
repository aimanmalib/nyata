// The card slider: drag one of the listing's numbers and watch the verdict change at the sourced limit.
// /api/sweep runs the same rules at every slider step and narrows each flip by bisection, so the stamp
// below switches from the server's own answers, never from a second copy of the rules written here.

const BAND = {
  possible: "var(--band-possible)",
  unverifiable: "var(--band-unverifiable)",
  unsupported: "var(--band-unsupported)",
  inconsistent: "var(--band-unsupported)",
  impossible: "var(--impossible)",
  none: "var(--paper)",
};

let serial = 0;

// The first input the card used that the person can change: a positive number they gave or the reader found.
function target(f, values) {
  for (const u of f.inputs_used) {
    const [comp, field] = (u.claim_id || "").split(".");
    const v = values && values[comp] && values[comp][field];
    if (field && typeof v === "number" && v > 0) return { comp, field, value: v, unit: u.unit || "" };
  }
  return null;
}

const pct = (x, lo, hi) => `${(((x - lo) / (hi - lo)) * 100).toFixed(3)}%`;

function bands(segs, lo, hi) {
  const stops = [];
  for (const s of segs) {
    const c = BAND[s.status || "none"];
    stops.push(`${c} ${pct(s.from, lo, hi)}`, `${c} ${pct(s.to, lo, hi)}`);
  }
  return `linear-gradient(90deg, ${stops.join(", ")})`;
}

export function slider(f, card, ctx) {
  const { S, el, fmt, num, label } = ctx;
  const values = ctx.values();
  const t = target(f, values);
  if (!t) return null;
  const id = `slide-${++serial}`;
  const unit = (u) => `${num(u)} ${t.unit}`.trim();
  const input = el("input", {
    type: "range", id, min: "0", max: String(t.value * 2), step: "any", value: String(t.value),
    "data-rule": f.rule_id, "data-input": `${t.comp}.${t.field}`,
  });
  const out = el("output", { class: "slide-val", for: id }, unit(t.value));
  const track = el("div", { class: "slide-track" }, input);
  const flips = el("p", { class: "slide-flips" });
  const reset = el("button", { type: "button", class: "slide-reset", hidden: "" }, S.home.slide_reset);
  const box = el("div", { class: "slide", "data-state": "idle" },
    el("div", { class: "slide-head" },
      el("label", { for: id }, fmt(S.home.slide_label, { field: label(t.comp, t.field) })), out),
    track, flips,
    el("p", { class: "slide-note" }, S.home.slide_note, " ", reset));

  const stamp = card.querySelector(".finding-head .stamp");
  const msg = card.querySelector(".finding-msg");
  const original = { status: f.status, label: f.status_label, message: f.message };
  // "Show the math" follows the slider: the server's own substitution, limit and ratio at this step.
  const cell = (sel) => card.querySelector(sel);
  const math = {
    sub: () => cell(".math-sub"), ratio: () => cell(".math-ratio"), limit: () => cell(".math-limit"),
    source: () => cell(".math-source"), input: () => cell(`.math [data-input="${t.comp}.${t.field}"]`),
  };
  const asBound = (b) => b && `${b.name} = ${num(b.value)} ${b.unit}`;
  const first = { sub: f.substitution, margin: f.margin, bound: f.bound };

  function mathAt(v, seg) {
    const i = Math.round((v - sweep.min) / sweep.step);
    const p = reset.hidden ? null : sweep.points && sweep.points[i];
    const now = p && p.substitution ? { sub: p.substitution, margin: p.margin, bound: (seg && seg.bound) || first.bound } : first;
    const set = (node, value) => { if (node && value != null) node.textContent = value; };
    set(math.sub(), now.sub);
    set(math.input(), unit(reset.hidden ? t.value : v));
    set(math.ratio(), now.margin != null ? `${num(now.margin)}×` : null);
    set(math.limit(), asBound(now.bound));
    const link = math.source();
    if (link && now.bound) { link.href = now.bound.source_url; link.textContent = now.bound.source_url; }
  }
  let sweep = null;
  let pending = null;

  function show(v) {
    out.textContent = unit(v);
    reset.hidden = Math.abs(v - t.value) < 1e-9;
    if (!sweep) return;
    const seg = sweep.segments.find((s) => v >= s.from - 1e-9 && v <= s.to + 1e-9);
    const now = reset.hidden ? original : seg && seg.status
      ? { status: seg.status, label: seg.status_label, message: seg.message }
      : { status: null, label: "", message: S.home.slide_none };
    card.className = `finding${now.status ? ` is-${now.status}` : ""}`;
    stamp.className = `stamp stamp-${now.status || "none"}`;
    stamp.hidden = !now.status;
    stamp.textContent = now.label;
    msg.textContent = now.message;
    mathAt(v, seg);
    input.setAttribute("aria-valuetext", `${unit(v)}${now.label ? `, ${now.label}` : ""}`);
  }

  async function load() {
    if (pending) return pending;
    box.dataset.state = "loading";
    flips.textContent = S.home.slide_loading;
    pending = fetch(`/api/sweep?lang=${ctx.locale}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...values, sweep: { rule_id: f.rule_id, input: `${t.comp}.${t.field}` } }),
    }).then(async (r) => {
      const data = await r.json();
      if (!r.ok) throw new Error(data.message || S.home.network_error);
      sweep = data;
      const keep = Number(input.value);
      input.min = String(data.min);
      input.max = String(data.max);
      input.step = String(data.step);
      input.value = String(Math.min(data.max, Math.max(data.min, keep)));
      track.style.setProperty("--bands", bands(data.segments, data.min, data.max));
      track.append(el("span", { class: "slide-tick slide-listing", style: `left: ${pct(t.value, data.min, data.max)}`, title: fmt(S.home.slide_listing, { v: unit(t.value) }) }));
      for (const x of data.flips) {
        track.append(el("span", { class: `slide-tick slide-flip flip-${x.to}`, style: `left: ${pct(x.at, data.min, data.max)}` }));
      }
      flips.textContent = data.flips.length
        ? fmt(S.home.slide_flip, { v: data.flips.map((x) => unit(x.at)).join(", ") })
        : fmt(S.home.slide_listing, { v: unit(t.value) });
      box.dataset.state = "ready";
      show(Number(input.value));
    }).catch((e) => {
      box.dataset.state = "error";
      flips.textContent = e.message || S.home.network_error;
      pending = null;
    });
    return pending;
  }

  input.addEventListener("input", () => { load(); show(Number(input.value)); });
  for (const ev of ["pointerdown", "focus", "keydown"]) input.addEventListener(ev, () => load(), { once: ev !== "keydown" });
  reset.addEventListener("click", () => { input.value = String(t.value); show(t.value); input.focus(); });
  box.load = load;
  return box;
}
