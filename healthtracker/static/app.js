/* Health Tracker front-end: photo scanning, food search, confirm form, history charts. */
const HT = (() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const fmt = (n) => Math.round(n).toLocaleString();
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));

  // ---- confirm & log form -------------------------------------------------
  let current = null; // nutrition per serving for the selected food

  function updateTotal() {
    const form = $("#confirm-form");
    const servings = parseFloat(form.servings.value) || 0;
    let per = current;
    if (!form.food_key.value) {
      per = {
        kcal: parseFloat(form.kcal.value) || 0,
        protein_g: parseFloat(form.protein_g.value) || 0,
        carbs_g: parseFloat(form.carbs_g.value) || 0,
        fat_g: parseFloat(form.fat_g.value) || 0,
      };
    }
    $("[data-field=total-kcal]", form).textContent = fmt(per.kcal * servings);
    $("[data-field=total-macros]", form).textContent =
      `P ${fmt(per.protein_g * servings)}g · C ${fmt(per.carbs_g * servings)}g · F ${fmt(per.fat_g * servings)}g`;
    form.querySelectorAll(".chip").forEach((c) =>
      c.classList.toggle("selected", parseFloat(c.dataset.servings) === servings));
  }

  function initConfirm() {
    const form = $("#confirm-form");
    form.querySelectorAll(".chip").forEach((chip) => chip.addEventListener("click", () => {
      form.servings.value = chip.dataset.servings;
      updateTotal();
    }));
    form.addEventListener("input", updateTotal);
  }

  /** Show the confirm form for a food. `food` is a nutrition entry or null (unknown label). */
  function selectFood(food, { source, confidence = "", key = "", name = "" }) {
    const form = $("#confirm-form");
    form.hidden = false;
    form.source.value = source;
    form.confidence.value = confidence;
    const custom = $(".custom-fields", form);
    if (food) {
      current = food;
      form.food_key.value = food.key;
      custom.hidden = true;
      form.kcal.required = false;
      $("[data-field=name]", form).textContent = food.name;
      $("[data-field=serving-desc]", form).textContent =
        `1 serving = ${food.serving} (~${food.grams} g) · ${food.kcal} kcal`;
    } else {
      current = null;
      form.food_key.value = "";
      form.name.value = name || key;
      custom.hidden = false;
      form.kcal.required = true;
      $("[data-field=name]", form).textContent = name || key;
      $("[data-field=serving-desc]", form).textContent = "";
    }
    form.servings.value = 1;
    updateTotal();
    form.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ---- food search --------------------------------------------------------
  function initSearch(onPick) {
    const input = $("#food-search");
    const results = $("#search-results");
    let timer;
    input.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(async () => {
        const q = input.value.trim();
        if (!q) { results.innerHTML = ""; return; }
        const res = await fetch(`/api/foods?q=${encodeURIComponent(q)}`);
        const { foods } = await res.json();
        results.innerHTML = foods.length
          ? foods.map((f, i) => `
              <button type="button" class="food-option" data-i="${i}">
                <span>${esc(f.name)}<br><small class="muted">${esc(f.serving)} (~${f.grams} g)</small></span>
                <span class="num">${f.kcal} kcal</span>
              </button>`).join("")
          : `<p class="muted small">No match. Use the custom food form instead.</p>`;
        results.querySelectorAll(".food-option").forEach((btn) =>
          btn.addEventListener("click", () => onPick(foods[btn.dataset.i])));
      }, 200);
    });
  }

  // ---- scan page ----------------------------------------------------------
  async function analyze(file) {
    const area = $("#scan-area");
    const status = $("#scan-status");
    const list = $("#predictions");
    area.hidden = false;
    $("#preview").src = URL.createObjectURL(file);
    $("#low-confidence").hidden = true;
    $("#not-listed").hidden = true;
    $("#confirm-form").hidden = true;
    list.innerHTML = "";
    status.textContent = "Analyzing your photo…";

    const body = new FormData();
    body.append("image", file);
    let data;
    try {
      const res = await fetch("/api/predict", { method: "POST", body });
      data = await res.json();
      if (!res.ok) throw new Error(data.error || "Prediction failed.");
    } catch (err) {
      status.textContent = err.message;
      $("#not-listed").hidden = false;
      return;
    }

    status.textContent = "Is it one of these? Tap to select.";
    $("#low-confidence").hidden = !data.low_confidence;
    $("#not-listed").hidden = false;
    list.innerHTML = data.predictions.map((p, i) => `
      <button type="button" class="prediction" data-i="${i}">
        <span class="prediction-name">${esc(p.name)}</span>
        <span class="confidence">
          <span class="confidence-track"><span style="width:${(p.confidence * 100).toFixed(1)}%"></span></span>
          <span class="num small">${(p.confidence * 100).toFixed(0)}%</span>
        </span>
        <span class="muted small">${p.nutrition
          ? `${esc(p.nutrition.serving)} · <strong class="num">${p.nutrition.kcal} kcal</strong>`
          : "No nutrition data — enter manually"}</span>
      </button>`).join("");

    const pick = (i) => {
      const p = data.predictions[i];
      list.querySelectorAll(".prediction").forEach((b, j) => b.classList.toggle("selected", j === i));
      selectFood(p.nutrition, { source: "photo", confidence: p.confidence, key: p.key, name: p.name });
    };
    list.querySelectorAll(".prediction").forEach((btn) =>
      btn.addEventListener("click", () => pick(Number(btn.dataset.i))));
    if (!data.low_confidence) pick(0); // pre-select a confident top guess
  }

  function initScan() {
    if (!$("#confirm-form")) return;
    initConfirm();
    ["#photo-camera", "#photo-file"].forEach((sel) => {
      const input = $(sel);
      if (input) input.addEventListener("change", () => input.files[0] && analyze(input.files[0]));
    });
    if ($("#food-search")) {
      initSearch((food) => {
        $("#predictions").querySelectorAll(".prediction").forEach((b) => b.classList.remove("selected"));
        selectFood(food, { source: "search" });
      });
    }
  }

  function initAdd() {
    initConfirm();
    initSearch((food) => selectFood(food, { source: "search" }));
  }

  // ---- history charts (single-series SVG with hover tooltips) ------------
  const SVG = "http://www.w3.org/2000/svg";
  const el = (tag, attrs = {}, parent) => {
    const node = document.createElementNS(SVG, tag);
    Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
    if (parent) parent.appendChild(node);
    return node;
  };
  const shortDate = (iso) => {
    const d = new Date(iso + "T00:00:00");
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  };

  // Round a raw step up to 1, 2, 2.5 or 5 × 10^n so axis ticks read cleanly.
  function niceStep(raw) {
    const mag = 10 ** Math.floor(Math.log10(raw));
    return [1, 2, 2.5, 5, 10].find((m) => m * mag >= raw) * mag;
  }

  /**
   * opts: {container, days, value(d), kind: 'bar'|'line', unit, reference?: {value, label}}
   */
  function chart({ container, days, value, kind, unit, reference }) {
    const W = 640, H = 240, m = { t: 16, r: 16, b: 28, l: 44 };
    const pts = days.map((d) => ({ day: d.day, v: value(d) }));
    const vals = pts.map((p) => p.v).filter((v) => v != null);
    if (!vals.length) {
      container.innerHTML = `<p class="muted small">No data yet for this period.</p>`;
      return;
    }
    const vMin = Math.min(...vals), vMax = Math.max(...vals, reference ? reference.value : -Infinity);
    let lo, hi, step;
    if (kind === "line") {               // zoom to the data range (weight changes are small)
      const pad = Math.max((vMax - vMin) * 0.25, 0.5);
      step = niceStep((vMax - vMin + 2 * pad) / 4);
      lo = Math.floor((vMin - pad) / step) * step;
      hi = Math.ceil((vMax + pad) / step) * step;
    } else {                              // bars always start at zero
      step = niceStep(Math.max(vMax, 1) * 1.05 / 4);
      lo = 0;
      hi = Math.ceil((vMax * 1.05) / step) * step;
    }
    const tickFmt = (v) => (step < 1 ? v.toFixed(1) : fmt(v));
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const band = iw / pts.length;
    const x = (i) => m.l + band * i + band / 2;
    const y = (v) => m.t + ih - ((v - lo) / (hi - lo)) * ih;

    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart-svg", role: "img" });
    // grid + y ticks (recessive)
    for (let v = lo; v <= hi + step / 2; v += step) {
      el("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), class: "grid" }, svg);
      el("text", { x: m.l - 8, y: y(v) + 4, class: "tick", "text-anchor": "end" }, svg).textContent = tickFmt(v);
    }
    // x labels (thin out for 30 days)
    const every = pts.length > 10 ? 5 : 1;
    pts.forEach((p, i) => {
      if ((pts.length - 1 - i) % every === 0)
        el("text", { x: x(i), y: H - 8, class: "tick", "text-anchor": "middle" }, svg).textContent = shortDate(p.day);
    });

    if (kind === "bar") {
      const bw = Math.min(36, band - 2 * Math.max(2, band * 0.2));
      pts.forEach((p, i) => {
        if (!p.v) return;
        const top = y(p.v), bottom = y(0), r = Math.min(4, bw / 2, bottom - top);
        // bar with rounded data-end (top), square at the baseline
        el("path", {
          class: "bar",
          d: `M${x(i) - bw / 2},${bottom} V${top + r} Q${x(i) - bw / 2},${top} ${x(i) - bw / 2 + r},${top}
              H${x(i) + bw / 2 - r} Q${x(i) + bw / 2},${top} ${x(i) + bw / 2},${top + r} V${bottom} Z`,
        }, svg);
      });
    } else {
      const defined = pts.map((p, i) => ({ ...p, i })).filter((p) => p.v != null);
      el("path", {
        class: "line",
        d: defined.map((p, k) => `${k ? "L" : "M"}${x(p.i)},${y(p.v)}`).join(" "),
      }, svg);
      defined.forEach((p) => el("circle", { cx: x(p.i), cy: y(p.v), r: 4, class: "dot" }, svg));
    }

    if (reference) {
      el("line", { x1: m.l, x2: W - m.r, y1: y(reference.value), y2: y(reference.value), class: "ref" }, svg);
      el("text", { x: W - m.r, y: y(reference.value) - 6, class: "ref-label", "text-anchor": "end" }, svg)
        .textContent = `${reference.label} ${fmt(reference.value)}`;
    }

    // hover layer: full-height hit targets per day
    const tip = document.createElement("div");
    tip.className = "tooltip";
    tip.hidden = true;
    const hover = el("line", { y1: m.t, y2: m.t + ih, class: "hover-line", visibility: "hidden" }, svg);
    pts.forEach((p, i) => {
      const hit = el("rect", { x: m.l + band * i, y: m.t, width: band, height: ih, fill: "transparent" }, svg);
      hit.addEventListener("pointerenter", () => {
        hover.setAttribute("x1", x(i)); hover.setAttribute("x2", x(i));
        hover.setAttribute("visibility", "visible");
        tip.hidden = false;
        tip.innerHTML = `<div class="muted small">${shortDate(p.day)}</div>
          <div class="num"><strong>${p.v == null ? "—" : kind === "line" ? p.v.toFixed(1) : fmt(p.v)}</strong> ${unit}</div>`;
        const box = container.getBoundingClientRect();
        const px = (x(i) / W) * box.width;
        tip.style.left = `${Math.min(Math.max(px, 50), box.width - 50)}px`;
      });
    });
    svg.addEventListener("pointerleave", () => { tip.hidden = true; hover.setAttribute("visibility", "hidden"); });

    container.innerHTML = "";
    container.append(svg, tip);
  }

  function initHistory(days, target) {
    chart({
      container: $("#chart-calories"), days, kind: "bar", unit: "kcal",
      value: (d) => d.kcal, reference: { value: target, label: "Target" },
    });
    chart({
      container: $("#chart-weight"), days, kind: "line", unit: "kg", value: (d) => d.weight_kg,
    });
  }

  return { initScan, initAdd, initHistory };
})();
