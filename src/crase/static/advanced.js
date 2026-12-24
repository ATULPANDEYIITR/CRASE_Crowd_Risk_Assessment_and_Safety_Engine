"use strict";

(() => {
  const form = document.getElementById("assessment-form");
  const rightColumn = document.querySelector(".right-column");
  const historyHeading = document.querySelector("#history .panel-heading");
  if (!form || !rightColumn || !historyHeading) return;

  const stylesheet = document.createElement("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = "/static/advanced.css";
  document.head.append(stylesheet);

  const panel = document.createElement("section");
  panel.className = "advanced-panel";
  panel.innerHTML = `
    <div class="advanced-head">
      <div>
        <label>04 / ADVANCED ANALYSIS</label>
        <h3>Operational stress test</h3>
        <p>Compare the current form with bounded what-if conditions.</p>
      </div>
      <button class="advanced-button" id="run-stress-test" type="button">Run 3 scenarios ↗</button>
    </div>
    <div class="stress-list" id="stress-results" aria-live="polite">
      <div class="stress-result">
        <div class="stress-top"><strong>Scenario comparison</strong><span class="stress-score low">READY</span></div>
        <div class="stress-delta">Run the stress test to compare crowd surge, throughput disruption, and weather escalation.</div>
      </div>
    </div>
    <div class="advanced-foot">
      <button class="audit-check" id="verify-audit" type="button">✓ Verify audit chain</button>
      <span class="audit-state" id="audit-state" aria-live="polite">Audit status not checked</span>
    </div>
    <p class="advanced-note">What-if scenarios are deterministic sensitivity checks, not predictions or probability estimates. Audit hashes are tamper-evident, not immutable against an administrator who can rewrite the database.</p>
  `;
  rightColumn.append(panel);

  const actionGroup = document.createElement("div");
  actionGroup.className = "history-actions";
  const refresh = document.getElementById("refresh-history");
  if (refresh) {
    refresh.parentNode.replaceChild(actionGroup, refresh);
    actionGroup.append(refresh);
  }
  const exportLink = document.createElement("a");
  exportLink.className = "button secondary";
  exportLink.href = "/api/v1/exports/assessments.csv?limit=1000";
  exportLink.textContent = "↓ Export CSV";
  exportLink.setAttribute("aria-label", "Export up to 1,000 recent assessment records as CSV");
  actionGroup.append(exportLink);
  historyHeading.append(actionGroup);

  const byId = (id) => document.getElementById(id);
  const runButton = byId("run-stress-test");
  const resultsNode = byId("stress-results");
  const auditButton = byId("verify-audit");
  const auditState = byId("audit-state");
  const tones = {low:"low",guarded:"guarded",high:"high",critical:"critical"};

  function currentPayload() {
    const payload = {};
    for (const [key, value] of new FormData(form).entries()) {
      const field = form.elements.namedItem(key);
      if (field instanceof HTMLInputElement && (field.type === "number" || field.type === "range")) {
        payload[key] = field.type === "range" ? Number(value) / 100 : Number(value);
      } else {
        payload[key] = value;
      }
    }
    form.querySelectorAll('input[type="checkbox"]').forEach((field) => {
      payload[field.name] = field.checked;
    });
    return payload;
  }

  function buildScenarios(baseline) {
    return [
      {
        name: "Crowd surge",
        attendance_multiplier: baseline.expected_attendees >= 500000 ? 1 : 1.2,
        area_multiplier: baseline.venue_area_m2 <= 0.1 ? 1 : 0.9,
        entry_capacity_multiplier: 0.8,
        exit_capacity_multiplier: 0.85,
        staff_multiplier: 1
      },
      {
        name: "Throughput disruption",
        entry_capacity_multiplier: 0.5,
        exit_capacity_multiplier: 0.65,
        counterflow_expected: true
      },
      {
        name: "Weather escalation",
        staff_multiplier: 0.9,
        weather_risk: "severe",
        counterflow_expected: true
      }
    ];
  }

  function scoreClass(value) {
    return tones[value] || "low";
  }

  function scoreWidth(value) {
    return "score-" + Math.min(100, Math.max(0, Math.round(value / 5) * 5));
  }

  function renderScenario(result) {
    const card = document.createElement("article");
    card.className = "stress-result";

    const top = document.createElement("div");
    top.className = "stress-top";
    const name = document.createElement("strong");
    name.textContent = result.name;
    const score = document.createElement("span");
    score.className = "stress-score " + scoreClass(result.risk_level);
    score.textContent = result.risk_score + " / 100 · " + result.risk_level.toUpperCase();
    top.append(name, score);

    const delta = document.createElement("div");
    delta.className = "stress-delta";
    const deltaValue = result.delta_from_baseline;
    delta.textContent = deltaValue > 0
      ? "+" + deltaValue + " points versus baseline"
      : deltaValue < 0
        ? deltaValue + " points versus baseline"
        : "No score change versus baseline";

    const track = document.createElement("div");
    track.className = "stress-track";
    const fill = document.createElement("i");
    fill.className = "stress-fill " + scoreClass(result.risk_level) + " " + scoreWidth(result.risk_score);
    track.append(fill);

    const metrics = document.createElement("div");
    metrics.className = "stress-metrics";
    for (const label of [
      result.density_persons_per_m2.toFixed(2) + " persons/m²",
      result.entry_utilization_pct.toFixed(1) + "% entry use",
      result.estimated_egress_minutes.toFixed(1) + " min nominal exit"
    ]) {
      const pill = document.createElement("span");
      pill.textContent = label;
      metrics.append(pill);
    }

    card.append(top, delta, track, metrics);
    return card;
  }

  runButton.addEventListener("click", async () => {
    if (!form.reportValidity()) return;
    const baseline = currentPayload();
    if (baseline.trained_safety_staff > baseline.on_site_staff) {
      resultsNode.textContent = "Trained safety staff cannot exceed total on-site staff.";
      return;
    }
    runButton.disabled = true;
    runButton.textContent = "Calculating…";
    resultsNode.replaceChildren();
    const loading = document.createElement("div");
    loading.className = "stress-result";
    loading.textContent = "Calculating the baseline and three stress cases…";
    resultsNode.append(loading);
    try {
      const response = await fetch("/api/v1/scenarios/compare", {
        method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({baseline,scenarios:buildScenarios(baseline)})
      });
      const data = await response.json();
      if (!response.ok) {
        const detail = Array.isArray(data.detail)
          ? data.detail.map((item) => item.msg).join("; ")
          : data.detail;
        throw new Error(detail || "Scenario comparison failed.");
      }
      resultsNode.replaceChildren(
        renderScenario(data.baseline),
        ...data.scenarios.map(renderScenario)
      );
    } catch (error) {
      const failed = document.createElement("div");
      failed.className = "stress-result";
      failed.textContent = error.message || "Unable to calculate scenarios.";
      resultsNode.replaceChildren(failed);
    } finally {
      runButton.disabled = false;
      runButton.textContent = "Run 3 scenarios ↗";
    }
  });

  auditButton.addEventListener("click", async () => {
    auditButton.disabled = true;
    auditState.className = "audit-state";
    auditState.textContent = "Verifying complete audit history…";
    try {
      const response = await fetch("/api/v1/audit?limit=1");
      if (!response.ok) throw new Error("Audit endpoint is unavailable.");
      const data = await response.json();
      if (data.verified) {
        auditState.className = "audit-state ok";
        auditState.textContent = "Verified · " + data.total_events + " events · SHA-256 chain";
      } else {
        auditState.className = "audit-state bad";
        auditState.textContent = "INTEGRITY WARNING · review audit records";
      }
    } catch (error) {
      auditState.className = "audit-state bad";
      auditState.textContent = error.message || "Audit verification failed.";
    } finally {
      auditButton.disabled = false;
    }
  });
})();
