"use strict";

const API = "/api/v1/assessments";
const byId = (id) => document.getElementById(id);
const form = byId("assessment-form");
const runButton = byId("run-button");
const feedback = byId("form-feedback");
const tones = {low:"#76d9b4",guarded:"#efc46f",high:"#f1a875",critical:"#f17d80"};
const fmt = (value, digits = 0) => Number(value).toLocaleString(undefined, {
  minimumFractionDigits: digits, maximumFractionDigits: digits
});

function message(text, error = true) {
  feedback.textContent = text;
  feedback.style.color = error ? "#f17d80" : "#72e2d2";
}

function getPayload() {
  const data = new FormData(form);
  const payload = {};
  for (const [key, value] of data.entries()) {
    const field = form.elements.namedItem(key);
    if (field instanceof HTMLInputElement && field.type === "number") payload[key] = Number(value);
    else if (field instanceof HTMLInputElement && field.type === "range") payload[key] = Number(value) / 100;
    else payload[key] = value;
  }
  form.querySelectorAll('input[type="checkbox"]').forEach((field) => {
    payload[field.name] = field.checked;
  });
  return payload;
}

function hydrateForm(inputs) {
  for (const [key, value] of Object.entries(inputs || {})) {
    const control = form.elements.namedItem(key);
    if (!control) continue;
    if (control instanceof HTMLInputElement && control.type === "checkbox") control.checked = Boolean(value);
    else if (control instanceof HTMLInputElement && control.type === "range") control.value = String(Math.round(Number(value) * 100));
    else control.value = String(value);
  }
  byId("peak-output").textContent = byId("peak-range").value + "%";
}

function renderResult(result) {
  if (result.inputs) hydrateForm(result.inputs);
  byId("risk-score").textContent = String(result.risk_score);
  byId("risk-level").textContent = result.risk_level.toUpperCase();
  byId("risk-level").style.color = tones[result.risk_level] || tones.low;
  byId("risk-display").style.setProperty("--risk-tone", tones[result.risk_level] || tones.low);
  byId("risk-context").textContent = result.event_name;
  byId("risk-meter-value").textContent = result.risk_score + " / 100";
  byId("risk-meter-fill").style.width = result.risk_score + "%";
  byId("result-density").textContent = fmt(result.density_persons_per_m2, 2);
  byId("result-entry").textContent = fmt(result.entry_utilization_pct) + "%";
  byId("result-egress").textContent = fmt(result.estimated_egress_minutes, 1);
  byId("result-attendance").textContent = fmt(result.expected_attendees);
  byId("result-placeholder").classList.add("hidden");
  byId("result-content").classList.remove("hidden");
  byId("factor-count").textContent = result.factors.length + " signals";

  const factorList = byId("factor-list");
  factorList.replaceChildren();
  const factors = result.factors.length ? result.factors : [{
    label:"No elevated screening factors", points:0,
    detail:"No scoring trigger was raised by the entered parameters."
  }];
  for (const factor of factors) {
    const row = document.createElement("div");
    row.className = "factor-item" + (factor.points === 0 ? " zero" : "");
    const name = document.createElement("strong");
    name.textContent = factor.label;
    const points = document.createElement("span");
    points.className = "points";
    points.textContent = (factor.points ? "+" : "") + factor.points + " pts";
    const detail = document.createElement("small");
    detail.textContent = factor.detail;
    row.append(name, points, detail);
    factorList.append(row);
  }

  const recommendations = byId("recommendation-list");
  recommendations.replaceChildren();
  recommendations.className = "recommendations";
  result.recommendations.forEach((text) => {
    const item = document.createElement("li");
    item.textContent = text;
    recommendations.append(item);
  });
  byId("screening-note").textContent = result.screening_notes[0];
  byId("metric-latest").textContent = result.risk_level.toUpperCase();
  byId("metric-latest").style.color = tones[result.risk_level] || tones.low;
  byId("metric-latest-note").textContent = result.event_name + " · score " + result.risk_score;
  refreshHistory();
}

function cell(text, className = "") {
  const item = document.createElement("td");
  item.textContent = text;
  if (className) item.className = className;
  return item;
}

async function refreshHealth() {
  const label = byId("service-status");
  try {
    const response = await fetch("/api/health");
    if (!response.ok) throw new Error("unavailable");
    label.classList.remove("offline");
    label.lastChild.textContent = " SYSTEM OPERATIONAL";
  } catch {
    label.classList.add("offline");
    label.lastChild.textContent = " API UNAVAILABLE";
  }
}

async function refreshHistory() {
  const body = byId("history-body");
  try {
    const response = await fetch(API + "?limit=20");
    if (!response.ok) throw new Error("History service unavailable");
    const data = await response.json();
    body.replaceChildren();
    byId("metric-total").textContent = fmt(data.total);
    byId("metric-alerts").textContent = fmt(data.items.filter((item) => ["high","critical"].includes(item.risk_level)).length);
    if (!data.items.length) {
      const row = document.createElement("tr");
      const empty = cell("No assessments saved yet. Start with an event profile above.", "empty");
      empty.colSpan = 7;
      row.append(empty);
      body.append(row);
      byId("metric-latest").textContent = "Awaiting data";
      byId("metric-latest").style.color = "";
      byId("metric-latest-note").textContent = "Run your first assessment";
      return;
    }
    for (const item of data.items) {
      const row = document.createElement("tr");
      row.append(cell(item.event_name), cell(fmt(item.expected_attendees)));
      row.append(cell(fmt(item.density_persons_per_m2, 2) + " p/m²"));
      row.append(cell(item.risk_score + " / 100"));
      const level = document.createElement("td");
      const pill = document.createElement("span");
      pill.className = "pill " + item.risk_level;
      pill.textContent = item.risk_level;
      level.append(pill);
      row.append(level, cell(new Date(item.created_at).toLocaleString()));
      const actions = document.createElement("td");
      const view = document.createElement("button");
      view.type = "button";
      view.className = "table-action";
      view.textContent = "View →";
      view.addEventListener("click", () => loadAssessment(item.id));
      actions.append(view);
      row.append(actions);
      body.append(row);
    }
    const latest = data.items[0];
    byId("metric-latest").textContent = latest.risk_level.toUpperCase();
    byId("metric-latest").style.color = tones[latest.risk_level] || tones.low;
    byId("metric-latest-note").textContent = latest.event_name + " · score " + latest.risk_score;
  } catch (error) {
    body.replaceChildren();
    const row = document.createElement("tr");
    const empty = cell(error.message || "Unable to retrieve saved assessments.", "empty");
    empty.colSpan = 7;
    row.append(empty);
    body.append(row);
  }
}

async function loadAssessment(id) {
  try {
    const response = await fetch(API + "/" + encodeURIComponent(id));
    if (!response.ok) throw new Error("Unable to load this assessment.");
    renderResult(await response.json());
    message("Saved assessment loaded.", false);
    byId("assessment").scrollIntoView({behavior:"smooth",block:"start"});
  } catch (error) {
    message(error.message || "Unable to load assessment.");
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!form.reportValidity()) return;
  const payload = getPayload();
  if (payload.trained_safety_staff > payload.on_site_staff) {
    message("Trained safety staff cannot exceed the total on-site staff.");
    return;
  }
  runButton.disabled = true;
  runButton.textContent = "Assessing…";
  message("Evaluating the event profile…", false);
  try {
    const response = await fetch(API, {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(result.detail) ? result.detail.map((item) => item.msg).join("; ") : result.detail;
      throw new Error(detail || "Assessment could not be completed.");
    }
    renderResult(result);
    message("Assessment completed and saved to local history.", false);
  } catch (error) {
    message(error.message || "Unable to complete assessment.");
  } finally {
    runButton.disabled = false;
    runButton.innerHTML = "◈ Run risk assessment <span>→</span>";
  }
});

form.addEventListener("reset", () => {
  window.setTimeout(() => {
    byId("peak-output").textContent = byId("peak-range").value + "%";
    message("Form reset. Existing saved assessments are unchanged.", false);
  }, 0);
});
byId("peak-range").addEventListener("input", (event) => {
  byId("peak-output").textContent = event.target.value + "%";
});
byId("refresh-history").addEventListener("click", refreshHistory);
byId("today-label").textContent = new Date().toLocaleDateString(undefined, {
  weekday:"short",month:"short",day:"numeric",year:"numeric"
}).toUpperCase();
refreshHealth();
refreshHistory();
