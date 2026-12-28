"use strict";

(() => {
  const main = document.querySelector(".main");
  const history = document.getElementById("history");
  if (!main || !history) return;

  const stylesheet = document.createElement("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = "/static/analytics.css";
  document.head.append(stylesheet);

  const panel = document.createElement("section");
  panel.className = "panel analytics-panel";
  panel.id = "assessment-analytics";
  panel.innerHTML = [
    '<div class="panel-heading analytics-heading">',
      '<div><label>04 / HISTORICAL REPORTING</label><h2>Assessment analytics</h2>',
      '<p>Descriptive trends from saved CRASE screening records.</p></div>',
      '<div class="analytics-controls">',
        '<label for="analytics-window">Window</label>',
        '<select id="analytics-window"><option value="7">7 days</option>',
          '<option value="30" selected>30 days</option><option value="90">90 days</option>',
          '<option value="365">365 days</option></select>',
        '<button class="button secondary" id="analytics-refresh" type="button">↻ Refresh</button>',
      '</div>',
    '</div>',
    '<div class="analytics-summary" aria-live="polite">',
      '<div><small>ASSESSMENTS</small><strong id="analytics-total">—</strong></div>',
      '<div><small>AVERAGE SCORE</small><strong id="analytics-average">—</strong></div>',
      '<div><small>HIGH / CRITICAL</small><strong id="analytics-high">—</strong></div>',
    '</div>',
    '<div class="analytics-grid">',
      '<section class="analytics-distribution"><h3>Risk distribution</h3>',
        '<div id="analytics-risk-list" class="analytics-risk-list"></div></section>',
      '<section class="analytics-trend"><h3>Daily trend</h3>',
        '<p class="analytics-hint">Daily average screening score and saved assessment count.</p>',
        '<div id="analytics-days" class="analytics-days" aria-live="polite"></div></section>',
    '</div>',
    '<p class="analytics-disclaimer">Descriptive screening analytics only. Scores are not forecasts, probability estimates or safety approvals.</p>',
    '<p id="analytics-message" class="analytics-message" role="status" aria-live="polite"></p>'
  ].join("");

  main.insertBefore(panel, history);

  const byId = (id) => document.getElementById(id);
  const windowSelect = byId("analytics-window");
  const refreshButton = byId("analytics-refresh");
  const message = byId("analytics-message");

  function node(tag, className, value) {
    const item = document.createElement(tag);
    if (className) item.className = className;
    if (value !== undefined) item.textContent = value;
    return item;
  }

  async function loadAnalytics() {
    refreshButton.disabled = true;
    message.textContent = "Loading saved assessment analytics…";
    try {
      const response = await fetch(
        "/api/v1/analytics/overview?days=" + encodeURIComponent(windowSelect.value)
      );
      const payload = await response.json();
      if (!response.ok) {
        const detail = Array.isArray(payload.detail)
          ? payload.detail.map((item) => item.msg || "Invalid request").join("; ")
          : payload.detail;
        throw new Error(detail || "Analytics request failed.");
      }

      byId("analytics-total").textContent = payload.total_assessments;
      byId("analytics-average").textContent =
        payload.average_risk_score === null ? "—" : payload.average_risk_score + " / 100";
      byId("analytics-high").textContent = payload.high_critical_count;

      const riskList = byId("analytics-risk-list");
      riskList.replaceChildren();
      ["low", "guarded", "high", "critical"].forEach((level) => {
        const item = node("div", "analytics-risk-item");
        item.append(node("span", "risk-dot risk-" + level));
        item.append(node("span", "analytics-risk-name", level));
        item.append(node("strong", "analytics-risk-count", payload.risk_distribution[level]));
        riskList.append(item);
      });

      const dayList = byId("analytics-days");
      dayList.replaceChildren();
      const dates = payload.daily_trend;
      if (!payload.total_assessments) {
        dayList.append(node("p", "analytics-empty", "No assessments were saved in this window."));
      } else {
        dates.forEach((point) => {
          const item = node("div", "analytics-day");
          const date = new Date(point.day + "T00:00:00Z");
          const label = Number.isNaN(date.getTime())
            ? point.day
            : date.toLocaleDateString(undefined, {month: "short", day: "numeric"});
          const heading = node("div", "analytics-day-heading");
          heading.append(node("span", "", label));
          heading.append(node("strong", "", point.total + " saved"));
          const meter = document.createElement("meter");
          meter.min = 0;
          meter.max = 100;
          meter.value = point.average_risk_score === null ? 0 : point.average_risk_score;
          meter.setAttribute(
            "aria-label",
            "Average screening score " +
              (point.average_risk_score === null
                ? "not available"
                : point.average_risk_score)
          );
          const footer = node(
            "small",
            "analytics-day-footer",
            point.average_risk_score === null
              ? "No average score"
              : "Average score " + point.average_risk_score + " · " +
                point.high_critical + " high / critical"
          );
          item.append(heading, meter, footer);
          dayList.append(item);
        });
      }
      message.textContent =
        "Window: " + payload.start_date + " to " + payload.end_date + " (UTC).";
      message.classList.remove("is-error");
    } catch (error) {
      message.textContent = error.message || "Unable to load analytics.";
      message.classList.add("is-error");
    } finally {
      refreshButton.disabled = false;
    }
  }

  refreshButton.addEventListener("click", loadAnalytics);
  windowSelect.addEventListener("change", loadAnalytics);
  loadAnalytics();
})();
