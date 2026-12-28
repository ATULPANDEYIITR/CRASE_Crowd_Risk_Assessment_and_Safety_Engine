"use strict";

(() => {
  const main = document.querySelector(".main");
  const history = document.getElementById("history");
  if (!main || !history) return;

  const stylesheet = document.createElement("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = "/static/operations.css";
  document.head.append(stylesheet);

  const section = document.createElement("section");
  section.className = "panel operations-panel";
  section.id = "operational-actions";
  section.innerHTML = [
    '<div class="panel-heading ops-heading">',
      '<div><label>05 / OPERATIONAL FOLLOW-UP</label><h2>Corrective action register</h2>',
      '<p>Track accountable follow-up without treating closure as a safety approval.</p></div>',
      '<button class="button secondary" id="ops-refresh" type="button">↻ Refresh actions</button>',
    '</div>',
    '<div class="ops-summary" aria-live="polite">',
      '<div><small>TOTAL ACTIONS</small><strong id="ops-total">—</strong></div>',
      '<div><small>OPEN</small><strong id="ops-open">—</strong></div>',
      '<div><small>OVERDUE</small><strong id="ops-overdue">—</strong></div>',
      '<div><small>HIGH / CRITICAL</small><strong id="ops-urgent">—</strong></div>',
    '</div>',
    '<form class="ops-create" id="ops-create-form">',
      '<div class="ops-form-title"><b>Create operational action</b><small>Use a role as the accountable function, not as a user account.</small></div>',
      '<div class="ops-fields">',
        '<label class="field">Event / venue<input name="event_name" minlength="3" maxlength="120" required placeholder="Event or venue name"></label>',
        '<label class="field">Action title<input name="title" minlength="3" maxlength="160" required placeholder="Specific, verifiable action"></label>',
        '<label class="field">Owner role<select name="owner_role" required>',
          '<option value="safety_lead">Safety lead</option><option value="event_director">Event director</option>',
          '<option value="operations_manager">Operations manager</option><option value="steward_lead">Steward lead</option>',
          '<option value="security_lead">Security lead</option><option value="medical_lead">Medical lead</option>',
          '<option value="venue_manager">Venue manager</option></select></label>',
        '<label class="field">Priority<select name="priority"><option value="medium">Medium</option>',
          '<option value="low">Low</option><option value="high">High</option><option value="critical">Critical</option></select></label>',
        '<label class="field">Due date<input name="due_date" type="date"></label>',
        '<label class="field">Assessment ID (optional)<input name="assessment_id" maxlength="80" placeholder="Link to a saved assessment"></label>',
        '<label class="field wide">Description<textarea name="description" rows="2" maxlength="2000" placeholder="Operational details and expected evidence"></textarea></label>',
      '</div>',
      '<div class="ops-form-footer"><button class="button primary" id="ops-create-button" type="submit">＋ Add action</button>',
      '<small>Linked assessments must have the same event name.</small></div>',
      '<p class="ops-message" id="ops-create-message" role="status" aria-live="polite"></p>',
    '</form>',
    '<div class="ops-list-heading"><b>Prioritized work queue</b><span id="ops-result-count">Loading…</span></div>',
    '<div id="ops-action-list" class="ops-action-list" aria-live="polite">',
      '<p class="ops-empty">Loading operational actions…</p>',
    '</div>',
    '<p class="ops-disclaimer">Workflow tracking only. An action marked closed is not proof that a control is effective or that an event is safe.</p>'
  ].join("");

  main.insertBefore(section, history.nextSibling);

  const byId = (id) => document.getElementById(id);
  const listNode = byId("ops-action-list");
  const form = byId("ops-create-form");
  const createButton = byId("ops-create-button");
  const createMessage = byId("ops-create-message");
  const refreshButton = byId("ops-refresh");

  const transitions = {
    open: ["in_progress", "blocked", "cancelled"],
    in_progress: ["blocked", "closed", "cancelled"],
    blocked: ["in_progress", "cancelled"],
    closed: [],
    cancelled: []
  };

  function element(tag, className, value) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (value !== undefined) node.textContent = value;
    return node;
  }

  function errorText(payload, fallback) {
    if (Array.isArray(payload.detail)) {
      return payload.detail.map((item) => item.msg || "Invalid input").join("; ");
    }
    return payload.detail || fallback;
  }

  async function request(url, options) {
    const response = await fetch(url, options || {});
    const raw = await response.text();
    let payload = {};
    try {
      payload = raw ? JSON.parse(raw) : {};
    } catch {
      payload = {detail: raw};
    }
    if (!response.ok) {
      throw new Error(errorText(payload, "Request failed with HTTP " + response.status));
    }
    return payload;
  }

  function dateLabel(value) {
    if (!value) return "No due date";
    const date = new Date(value + "T00:00:00Z");
    return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString();
  }

  function renderAction(action) {
    const card = element("article", "ops-action");
    const heading = element("div", "ops-action-heading");
    const title = element("strong", "ops-action-title", action.title);
    const state = element("span", "ops-state state-" + action.status, action.status.replaceAll("_", " "));
    heading.append(title, state);

    const event = element("p", "ops-event", action.event_name);
    const description = element("p", "ops-description", action.description || "No description supplied.");
    const meta = element("div", "ops-meta");
    meta.append(
      element("span", "", "Owner: " + action.owner_role.replaceAll("_", " ")),
      element("span", "priority-" + action.priority, action.priority.toUpperCase()),
      element("span", "", "Due: " + dateLabel(action.due_date)),
      element("span", "", "Version " + action.version)
    );
    card.append(heading, event, description, meta);

    const nextStates = transitions[action.status] || [];
    if (nextStates.length) {
      const controls = element("div", "ops-transition");
      const select = document.createElement("select");
      select.className = "ops-status-select";
      select.setAttribute("aria-label", "Next status for " + action.title);
      const current = document.createElement("option");
      current.value = action.status;
      current.textContent = "Keep " + action.status.replaceAll("_", " ");
      select.append(current);
      nextStates.forEach((next) => {
        const option = document.createElement("option");
        option.value = next;
        option.textContent = "Move to " + next.replaceAll("_", " ");
        select.append(option);
      });

      const resolution = document.createElement("input");
      resolution.type = "text";
      resolution.maxLength = 2000;
      resolution.placeholder = "Resolution note required to close";
      resolution.setAttribute("aria-label", "Resolution note for " + action.title);
      resolution.hidden = true;
      select.addEventListener("change", () => {
        resolution.hidden = select.value !== "closed";
      });

      const save = element("button", "button secondary ops-save", "Save update");
      save.type = "button";
      save.addEventListener("click", async () => {
        if (select.value === action.status) return;
        const update = {
          expected_version: action.version,
          status: select.value
        };
        if (select.value === "closed") {
          if (resolution.value.trim().length < 10) {
            resolution.setCustomValidity("Enter at least 10 characters describing the closure.");
            resolution.reportValidity();
            return;
          }
          resolution.setCustomValidity("");
          update.resolution_note = resolution.value.trim();
        }
        save.disabled = true;
        try {
          await request("/api/v1/actions/" + encodeURIComponent(action.id), {
            method: "PATCH",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(update)
          });
          await loadActions();
        } catch (error) {
          save.disabled = false;
          setMessage(createMessage, error.message, true);
        }
      });
      controls.append(select, resolution, save);
      card.append(controls);
    } else {
      card.append(element("p", "ops-terminal", "This action is in a terminal state."));
    }
    return card;
  }

  function setMessage(node, message, isError) {
    node.textContent = message || "";
    node.classList.toggle("is-error", Boolean(isError));
  }

  async function loadActions() {
    refreshButton.disabled = true;
    listNode.replaceChildren(element("p", "ops-empty", "Loading operational actions…"));
    try {
      const [collection, summary] = await Promise.all([
        request("/api/v1/actions?limit=50"),
        request("/api/v1/operations/summary")
      ]);
      byId("ops-total").textContent = summary.total;
      byId("ops-open").textContent = summary.by_status.open + summary.by_status.in_progress + summary.by_status.blocked;
      byId("ops-overdue").textContent = summary.overdue_open;
      byId("ops-urgent").textContent = summary.urgent_open;
      byId("ops-result-count").textContent =
        collection.items.length + " shown · " + collection.total + " total";

      listNode.replaceChildren();
      if (!collection.items.length) {
        listNode.append(element("p", "ops-empty", "No actions yet. Create the first follow-up item above."));
      } else {
        collection.items.forEach((action) => listNode.append(renderAction(action)));
      }
    } catch (error) {
      listNode.replaceChildren(element("p", "ops-empty is-error", error.message || "Unable to load actions."));
    } finally {
      refreshButton.disabled = false;
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    const payload = Object.fromEntries(new FormData(form).entries());
    if (!payload.assessment_id) delete payload.assessment_id;
    if (!payload.due_date) delete payload.due_date;
    createButton.disabled = true;
    setMessage(createMessage, "Creating action…", false);
    try {
      await request("/api/v1/actions", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload)
      });
      form.reset();
      setMessage(createMessage, "Action created.", false);
      await loadActions();
    } catch (error) {
      setMessage(createMessage, error.message || "Unable to create action.", true);
    } finally {
      createButton.disabled = false;
    }
  });

  refreshButton.addEventListener("click", loadActions);
  loadActions();
})();
