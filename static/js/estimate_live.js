/**
 * Live cost preview: mirrors estimator.services.cost_engine logic in the browser.
 * Optional AJAX sync calls the same logic on the server (authoritative on save).
 */
(function () {
  const form = document.getElementById("estimate-form");
  const cfgEl = document.getElementById("estimate-config");
  if (!form || !cfgEl) return;

  const cfg = JSON.parse(cfgEl.textContent);
  const previewUrl = form.dataset.previewUrl;
  const csrfToken = form.dataset.csrf;

  const el = (id) => document.getElementById(id);

  function num(id, fallback) {
    const v = parseFloat(el(id) && el(id).value);
    if (Number.isFinite(v)) return v;
    return fallback;
  }

  function intVal(id, fallback) {
    const v = parseInt(el(id) && el(id).value, 10);
    if (Number.isFinite(v)) return v;
    return fallback;
  }

  function strVal(id) {
    const n = el(id);
    return n ? n.value : "";
  }

  function roomFactor(bedrooms, kitchens, bathrooms) {
    let base = 1.0 + bedrooms * 0.02 + kitchens * 0.03 + bathrooms * 0.025;
    return Math.min(base, 1.35);
  }

  function floorsFactor(numFloors) {
    if (numFloors <= 1) return 1.0;
    return 1.0 + 0.08 * (numFloors - 1);
  }

  function materialComposite(c, s, f) {
    return (c + s + f) / 3;
  }

  function parseMult(map, pk) {
    const m = map[String(pk)];
    return m ? parseFloat(m) : 1.0;
  }

  function computeLocal() {
    const plot = num("id_plot_sqft", 0);
    const floors = intVal("id_num_floors", 1);
    const bedrooms = intVal("id_bedrooms", 1);
    const kitchens = intVal("id_kitchens", 1);
    const bathrooms = intVal("id_bathrooms", 1);
    const quality = strVal("id_quality") || "standard";
    const locPk = strVal("id_location");
    const cementPk = strVal("id_cement");
    const steelPk = strVal("id_steel");
    const flooringPk = strVal("id_flooring");
    const budgetRaw = el("id_budget_amount") && el("id_budget_amount").value;
    const budget = budgetRaw ? parseFloat(budgetRaw) : null;

    const baseRate = parseFloat(cfg.qualityRates[quality] || cfg.qualityRates.standard);
    const locMult = parseMult(cfg.locationMultipliers, locPk);
    const rf = roomFactor(bedrooms, kitchens, bathrooms);
    const ff = floorsFactor(floors);
    const matComp = materialComposite(
      parseMult(cfg.materialMultipliers, cementPk),
      parseMult(cfg.materialMultipliers, steelPk),
      parseMult(cfg.materialMultipliers, flooringPk)
    );

    const builtUp = plot * floors;
    const effectiveRate = baseRate * locMult * rf * ff * matComp;
    const subtotalCore = builtUp * effectiveRate;

    const shares = cfg.subtotalShares;
    const materialAmt = subtotalCore * parseFloat(shares.material);
    const laborAmt = subtotalCore * parseFloat(shares.labor);
    const electricalAmt = subtotalCore * parseFloat(shares.electrical);
    const plumbingAmt = subtotalCore * parseFloat(shares.plumbing);
    const preMisc = materialAmt + laborAmt + electricalAmt + plumbingAmt;
    const miscShare = parseFloat(cfg.miscShare);
    const miscAmt = (preMisc * miscShare) / (1 - miscShare);
    const total = preMisc + miscAmt;

    let days = 45 + Math.floor(builtUp / 120) + Math.max(0, floors - 1) * 30 + bathrooms * 5;
    days = Math.max(days, 30);

    let budgetRec = null;
    if (budget && budget > 0 && effectiveRate > 0 && floors > 0) {
      budgetRec = budget / (effectiveRate * floors);
    }

    return {
      costPerSqft: effectiveRate,
      total,
      days,
      budgetRec,
    };
  }

  function formatMoney(n) {
    if (!Number.isFinite(n)) return "—";
    return "₹" + n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function renderPreview(data) {
    const pcp = el("preview-cost-per-sqft");
    const pt = el("preview-total");
    const pd = el("preview-days");
    const pb = el("preview-budget");
    if (pcp) pcp.textContent = formatMoney(data.costPerSqft);
    if (pt) pt.textContent = formatMoney(data.total);
    if (pd) pd.textContent = Number.isFinite(data.days) ? String(data.days) : "—";
    if (pb) pb.textContent = data.budgetRec != null ? data.budgetRec.toFixed(2) : "—";
  }

  let t = null;
  function schedule() {
    clearTimeout(t);
    t = setTimeout(run, 120);
  }

  function run() {
    const local = computeLocal();
    renderPreview(local);

    if (!previewUrl || !csrfToken) return;
    const fd = new FormData(form);
    fetch(previewUrl, {
      method: "POST",
      headers: { "X-CSRFToken": csrfToken },
      body: fd,
      credentials: "same-origin",
    })
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((payload) => {
        if (!payload.ok || !payload.data) return;
        const d = payload.data;
        const costPerSqft = parseFloat(d.cost_per_sqft);
        const total = parseFloat(d.total_cost);
        const days = parseInt(d.construction_days, 10);
        const budgetRec = d.budget_recommendation_sqft
          ? parseFloat(d.budget_recommendation_sqft)
          : null;
        renderPreview({ costPerSqft, total, days, budgetRec });
      })
      .catch(() => {
        /* server preview optional */
      });
  }

  form.addEventListener("input", schedule);
  form.addEventListener("change", schedule);
  run();
})();
