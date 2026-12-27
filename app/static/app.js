/* ProspectAI SPA — vanilla JS, hash routing, zero dependencies. */
"use strict";

/* ---------------- utilities ---------------- */

const $view = document.getElementById("view");
const $title = document.getElementById("page-title");
const $toast = document.getElementById("toast");

function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

async function api(path, options = {}) {
  const config = { headers: {}, ...options };
  if (config.body && !(config.body instanceof FormData)) {
    config.headers["Content-Type"] = "application/json";
    config.body = JSON.stringify(config.body);
  }
  const response = await fetch(path, config);
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data.detail ? String(data.detail) : `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return data;
}

let toastTimer = null;
function toast(message, isError = false) {
  $toast.textContent = message;
  $toast.classList.toggle("error", isError);
  $toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $toast.hidden = true; }, 4200);
}

function fmtDate(value) {
  if (!value) return "—";
  return new Date(value).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}
function fmtDateTime(value) {
  if (!value) return "—";
  return new Date(value).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}
function badge(value) {
  return value ? `<span class="badge ${esc(value)}">${esc(value.replace(/_/g, " "))}</span>` : "";
}
function modelBadge(model) {
  if (!model) return "";
  if (model === "mock" || model === "demo-seed") return `<span class="badge mock">sample data</span>`;
  return `<span class="badge demo">${esc(model)}</span>`;
}
const ACTIVITY_LABELS = {
  created: "Added", status_changed: "Status", research_completed: "Research",
  qualified: "Qualified", disqualified: "Disqualified", draft_generated: "Draft",
  draft_edited: "Edited", draft_approved: "Approved", draft_rejected: "Rejected",
  draft_sent: "Sent", followup_created: "Follow-up", followup_completed: "Done",
  note: "Note",
};

/* ---------------- router ---------------- */

const ROUTES = [
  { path: /^#\/dashboard$/, view: viewDashboard, title: "Dashboard" },
  { path: /^#\/leads$/, view: viewLeads, title: "Leads" },
  { path: /^#\/leads\/(\d+)$/, view: (m) => viewLeadDetail(Number(m[1])), title: "Lead detail" },
  { path: /^#\/research$/, view: viewResearch, title: "Research & Import" },
  { path: /^#\/prompts$/, view: viewPrompts, title: "Prompt Library" },
];

async function route() {
  const hash = location.hash || "#/dashboard";
  document.querySelectorAll(".nav-link").forEach((link) => {
    link.classList.toggle("active", link.getAttribute("href") === hash.split("/").slice(0, 2).join("/"));
  });
  document.getElementById("sidebar").classList.remove("open");
  const match = ROUTES.map((r) => ({ route: r, m: hash.match(r.path) })).find((x) => x.m);
  if (!match) { location.hash = "#/dashboard"; return; }
  $title.textContent = match.route.title;
  $view.innerHTML = '<div class="loading">Loading…</div>';
  try {
    await match.route.view(match.m);
  } catch (error) {
    $view.innerHTML = `<div class="card"><div class="empty">⚠️ ${esc(error.message)}</div></div>`;
  }
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", route);

document.getElementById("menu-toggle").addEventListener("click", () => {
  document.getElementById("sidebar").classList.toggle("open");
});

/* ---------------- dashboard ---------------- */

async function viewDashboard() {
  const [overview, followups] = await Promise.all([
    api("/api/analytics/overview"),
    api("/api/followups?within_days=14"),
  ]);
  const f = overview.funnel, c = overview.conversion;
  const maxStatus = Math.max(1, ...Object.values(overview.totals));
  const maxIndustry = Math.max(1, ...overview.avg_fit_by_industry.map((r) => r.avg_fit_score));
  const maxWeekly = Math.max(1, ...overview.weekly_activity.map((w) => w.created + w.sent));
  const funnelSteps = [
    ["Total leads", f.total, null],
    ["Researched", f.researched, c.researched],
    ["Qualified", f.qualified, c.qualified],
    ["Contacted", f.contacted, c.contacted],
    ["Engaged", f.engaged, c.engaged],
    ["Meetings", f.meeting_booked, null],
    ["Won", f.won, c.won],
  ];
  const maxFunnel = Math.max(1, f.total);

  $view.innerHTML = `
    <div class="grid kpis">
      ${kpi(f.total, "Leads in pipeline", "researched " + f.researched)}
      ${kpi(f.qualified, "AI-qualified", c.qualified + "% of researched")}
      ${kpi(f.contacted, "Contacted", f.engaged + " engaged")}
      ${kpi(f.meeting_booked, "Meetings booked", f.won + " won")}
      ${kpi(overview.follow_ups.overdue, "Overdue follow-ups", overview.follow_ups.pending + " pending")}
      ${kpi(draftSentShare(overview), "Sent after review", "human-approved only")}
    </div>

    <div class="grid two" style="margin-top:16px">
      <div class="card">
        <h3>Conversion funnel</h3>
        <div class="funnel">
          ${funnelSteps.map(([label, value, pct]) => `
            <div class="funnel-step">
              <div class="bar-label">${label}</div>
              <div class="funnel-track"><div class="funnel-fill" style="width:${(value / maxFunnel) * 100}%"></div></div>
              <div class="funnel-meta">${value}${pct !== null ? ` · ${pct}%` : ""}</div>
            </div>`).join("")}
        </div>
      </div>
      <div class="card">
        <h3>Pipeline by status</h3>
        <div class="bars">
          ${Object.entries(overview.totals).filter(([, v]) => v > 0).map(([status, count]) => `
            <div class="bar-row">
              <div class="bar-label">${status.replace(/_/g, " ")}</div>
              <div class="bar-track"><div class="bar-fill" style="width:${(count / maxStatus) * 100}%"></div></div>
              <div class="bar-value">${count}</div>
            </div>`).join("")}
        </div>
      </div>
    </div>

    <div class="grid two" style="margin-top:16px">
      <div class="card">
        <h3>Avg AI fit score by industry</h3>
        ${overview.avg_fit_by_industry.length ? `<div class="bars">
          ${overview.avg_fit_by_industry.slice(0, 8).map((row) => `
            <div class="bar-row">
              <div class="bar-label">${esc(row.industry)}</div>
              <div class="bar-track"><div class="bar-fill ${row.avg_fit_score >= 75 ? "green" : row.avg_fit_score >= 50 ? "amber" : ""}" style="width:${(row.avg_fit_score / maxIndustry) * 100}%"></div></div>
              <div class="bar-value">${row.avg_fit_score}</div>
            </div>`).join("")}
        </div>` : '<div class="empty">No qualifications yet.</div>'}
      </div>
      <div class="card">
        <h3>Weekly activity — new leads &amp; messages sent</h3>
        <div class="bars">
          ${overview.weekly_activity.map((w) => `
            <div class="bar-row">
              <div class="bar-label">${fmtDate(w.week)}</div>
              <div class="bar-track" style="display:flex">
                <div class="bar-fill" style="width:${w.created ? (w.created / maxWeekly) * 100 : 0}%;border-radius:6px 0 0 6px"></div>
                <div class="bar-fill violet" style="width:${w.sent ? (w.sent / maxWeekly) * 100 : 0}%;border-radius:0 6px 6px 0"></div>
              </div>
              <div class="bar-value">${w.created}·${w.sent}</div>
            </div>`).join("")}
        </div>
        <p class="small muted" style="margin-bottom:0">left bar: leads created · right bar: messages sent</p>
      </div>
    </div>

    <div class="card" style="margin-top:16px">
      <h3>Follow-ups due in the next 14 days</h3>
      ${followups.length ? `<div class="table-wrap"><table>
        <thead><tr><th>Due</th><th>Status</th><th>Company</th><th>Reminder</th><th></th></tr></thead>
        <tbody>${followups.map((fu) => followupRow(fu)).join("")}</tbody>
      </table></div>` : '<div class="empty">Nothing due — well done. 🎉</div>'}
    </div>`;
}

function kpi(value, label, hint) {
  return `<div class="card kpi">
    <div class="kpi-value">${value}</div>
    <div class="kpi-label">${esc(label)}</div>
    <div class="kpi-hint">${esc(hint ?? "")}</div>
  </div>`;
}
function draftSentShare(overview) {
  const drafts = Object.values(overview.drafts_by_status).reduce((a, b) => a + b, 0);
  return drafts ? overview.drafts_by_status.sent : 0;
}
function followupRow(fu) {
  return `<tr>
    <td class="fu-date">${fu.due_date}</td>
    <td>${fu.overdue ? '<span class="fu-overdue">OVERDUE</span>' : "due"}</td>
    <td><a href="#/leads/${fu.company_id}">${esc(fu.company_name || "—")}</a></td>
    <td>${esc(fu.title)}${fu.note ? `<div class="sub">${esc(fu.note)}</div>` : ""}</td>
    <td><button class="btn secondary sm" onclick="completeFollowup(${fu.id})">Mark done</button></td>
  </tr>`;
}

/* ---------------- leads ---------------- */

let leadFilters = { q: "", status: "", industry: "", category: "", page: 1 };

async function viewLeads() {
  const params = new URLSearchParams();
  if (leadFilters.q) params.set("q", leadFilters.q);
  if (leadFilters.status) params.set("status", leadFilters.status);
  if (leadFilters.industry) params.set("industry", leadFilters.industry);
  if (leadFilters.category) params.set("category", leadFilters.category);
  params.set("page", leadFilters.page);
  params.set("page_size", 25);
  const data = await api(`/api/companies?${params}`);

  $view.innerHTML = `
    <div class="filterbar">
      <input id="f-q" placeholder="Search name, industry, location…" value="${esc(leadFilters.q)}" style="min-width:240px" />
      <select id="f-status">
        <option value="">All statuses</option>
        ${["new","researching","qualified","disqualified","contacted","engaged","meeting_booked","won","lost"]
          .map((s) => `<option value="${s}" ${leadFilters.status === s ? "selected" : ""}>${s.replace(/_/g, " ")}</option>`).join("")}
      </select>
      <select id="f-industry">
        <option value="">All industries</option>
        ${["SaaS","Fintech","Logistics & Supply Chain","Manufacturing","E-commerce & Retail","Healthtech","HR Tech","Insurance","Education","Energy","Legal","Real Estate","Agriculture","Food & Beverage","Professional Services"]
          .map((s) => `<option value="${esc(s)}" ${leadFilters.industry === s ? "selected" : ""}>${esc(s)}</option>`).join("")}
      </select>
      <select id="f-category">
        <option value="">Any fit</option>
        ${["hot","warm","cold"].map((s) => `<option value="${s}" ${leadFilters.category === s ? "selected" : ""}>${s} fit</option>`).join("")}
      </select>
      <button class="btn secondary" onclick="gotoLead()">＋ Add lead</button>
    </div>
    <div class="card">
      <div class="table-wrap">
        <table>
          <thead><tr><th>Company</th><th>Industry</th><th>Location</th><th>Status</th><th>AI fit</th><th>Follow-ups</th><th>Updated</th></tr></thead>
          <tbody>
            ${data.items.map((c) => `
              <tr onclick="location.hash='#/leads/${c.id}'">
                <td><strong>${esc(c.name)}</strong>${c.website ? `<div class="sub">${esc(c.website.replace(/^https?:\/\//, ""))}</div>` : ""}</td>
                <td>${esc(c.industry || "—")}</td>
                <td>${esc(c.location || "—")}</td>
                <td>${badge(c.status)}</td>
                <td>${c.latest_fit_score != null ? `<strong>${c.latest_fit_score}</strong> ${badge(c.latest_fit_category)}` : '<span class="muted">—</span>'}</td>
                <td>${c.open_follow_ups ? `<strong>${c.open_follow_ups}</strong>` : "0"}</td>
                <td class="muted small">${fmtDate(c.updated_at)}</td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>
      ${data.total > data.page_size ? `<div class="pagination">
        <button class="btn secondary sm" ${leadFilters.page <= 1 ? "disabled" : ""} onclick="setLeadPage(${leadFilters.page - 1})">← Prev</button>
        <span>Page ${data.page} · ${data.total} leads</span>
        <button class="btn secondary sm" ${leadFilters.page * data.page_size >= data.total ? "disabled" : ""} onclick="setLeadPage(${leadFilters.page + 1})">Next →</button>
      </div>` : `<div class="pagination"><span>${data.total} lead${data.total === 1 ? "" : "s"}</span></div>`}
    </div>`;

  const debounced = debounce(() => { leadFilters.q = document.getElementById("f-q").value; leadFilters.page = 1; viewLeads(); }, 350);
  document.getElementById("f-q").addEventListener("input", debounced);
  document.getElementById("f-status").addEventListener("change", (e) => { leadFilters.status = e.target.value; leadFilters.page = 1; viewLeads(); });
  document.getElementById("f-industry").addEventListener("change", (e) => { leadFilters.industry = e.target.value; leadFilters.page = 1; viewLeads(); });
  document.getElementById("f-category").addEventListener("change", (e) => { leadFilters.category = e.target.value; leadFilters.page = 1; viewLeads(); });
}
function debounce(fn, ms) {
  let timer;
  return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), ms); };
}
function setLeadPage(page) { leadFilters.page = page; viewLeads(); }
function gotoLead() { location.hash = "#/research"; }

/* ---------------- lead detail ---------------- */

async function viewLeadDetail(id) {
  const lead = await api(`/api/companies/${id}`);
  const research = lead.research_reports[0];
  const qualification = lead.qualifications[0];

  const canResearch = true;
  const canQualify = Boolean(research);
  const canOutreach = Boolean(qualification);

  $view.innerHTML = `
    <p class="small"><a href="#/leads">← All leads</a></p>
    <div class="card" style="margin-bottom:16px">
      <div style="display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap;align-items:flex-start">
        <div>
          <h2 style="margin:0 0 6px">${esc(lead.name)} ${badge(lead.status)}</h2>
          <div class="muted small">
            ${[lead.industry, lead.size, lead.location].filter(Boolean).map(esc).join(" · ") || "no firmographics yet"}
            ${lead.website ? ` · <a href="${esc(lead.website)}" target="_blank" rel="noopener">${esc(lead.website.replace(/^https?:\/\//, ""))} ↗</a>` : ""}
          </div>
        </div>
        <div class="draft-actions">
          <button class="btn secondary" onclick="runStep(${id}, 'research')" ${canResearch ? "" : "disabled"}>① Research</button>
          <button class="btn secondary" onclick="runStep(${id}, 'qualify')" ${canQualify ? "" : "disabled"}>② Qualify</button>
          <button class="btn" onclick="runStep(${id}, 'outreach')" ${canOutreach ? "" : "disabled"}>③ Draft outreach</button>
        </div>
      </div>
    </div>

    <div class="grid detail">
      <div>
        <div class="card" style="margin-bottom:16px">
          <h3>Research brief ${research ? modelBadge(research.model) : ""}</h3>
          ${research ? `
            <p style="line-height:1.6">${esc(research.summary)}</p>
            ${research.offerings?.length ? `<div class="pill-row">${research.offerings.map((o) => `<span class="badge new">${esc(o)}</span>`).join("")}</div>` : ""}
            ${research.recent_signals?.length ? `<ul class="pain-list">${research.recent_signals.map((s) =>
              `<li><span class="pain-title">${esc(s.type)}</span> — ${esc(s.detail)}</li>`).join("")}</ul>` : ""}
            ${research.sources?.length ? `<p class="small muted">sources: ${research.sources.map(esc).join(" · ")}</p>` : ""}
          ` : '<div class="empty">No research yet — run step ①.</div>'}
        </div>

        <div class="card">
          <h3>AI qualification ${qualification ? modelBadge(qualification.model) : ""}</h3>
          ${qualification ? qualificationCard(qualification) : '<div class="empty">Not qualified yet — run step ② after research.</div>'}
        </div>

        <div class="card" style="margin-top:16px">
          <h3>Outreach drafts (human review required)</h3>
          ${lead.drafts.length ? lead.drafts.map(draftCard).join("") : '<div class="empty">No drafts yet — run step ③.</div>'}
        </div>
      </div>

      <div>
        <div class="card" style="margin-bottom:16px">
          <h3>Follow-ups</h3>
          ${lead.follow_ups.length ? lead.follow_ups.map((fu) => `
            <div class="followup">
              <span class="fu-date">${fu.due_date}</span>
              <span class="fu-title">${esc(fu.title)}${fu.status === "pending" && fu.due_date < new Date().toISOString().slice(0, 10) ? ' <span class="fu-overdue">OVERDUE</span>' : ""}</span>
              ${fu.status === "pending" ? `<button class="btn secondary sm" onclick="completeFollowup(${fu.id})">Done</button>` : badge(fu.status)}
            </div>`).join("") : '<div class="empty">No reminders.</div>'}
          <hr class="divider" />
          <form onsubmit="addFollowup(event, ${id})">
            <label class="field">New reminder</label>
            <div class="form-row" style="grid-template-columns:1fr 130px">
              <input id="fu-title" placeholder="e.g. Nudge if no reply" required />
              <input id="fu-date" type="date" required />
            </div>
            <button class="btn secondary sm" type="submit">Schedule</button>
          </form>
        </div>

        <div class="card">
          <h3>Activity</h3>
          <div class="timeline">
            ${lead.activities.map((a) => `
              <div class="timeline-item">
                <span class="timeline-time">${fmtDateTime(a.created_at)}</span>
                <span><strong>${ACTIVITY_LABELS[a.type] || a.type}</strong> · ${esc(a.message)}</span>
              </div>`).join("") || '<div class="empty">No activity yet.</div>'}
          </div>
        </div>
      </div>
    </div>`;
}

function qualificationCard(q) {
  return `
    <div class="score-ring" style="margin-bottom:10px">
      <span class="score-big">${q.fit_score}</span>
      <div>
        ${badge(q.fit_category)}
        <div class="small muted">ICP v${esc(q.icp_version)} · ${fmtDate(q.created_at)}</div>
      </div>
    </div>
    ${q.disqualify_reason ? `<p class="fu-overdue">Disqualified: ${esc(q.disqualify_reason)}</p>` : ""}
    <ul class="pain-list">
      ${(q.pain_points || []).map((p) => `<li><span class="pain-title">${esc(p.title)}</span><div class="small muted">${esc(p.detail)}</div></li>`).join("")}
    </ul>
    ${q.buying_signals?.length ? `<p class="small" style="margin-bottom:6px"><strong>Buying signals</strong></p>
      <ul class="pain-list">${q.buying_signals.map((s) => `<li class="small">• ${esc(s)}</li>`).join("")}</ul>` : ""}
    ${q.recommended_angle ? `<p class="small"><strong>Angle:</strong> ${esc(q.recommended_angle)}</p>` : ""}
    ${q.rationale ? `<p class="small muted"><strong>Why:</strong> ${esc(q.rationale)}</p>` : ""}`;
}

function draftCard(d) {
  const isEmail = d.channel === "email";
  const editable = d.status === "draft" || d.status === "approved";
  return `
  <div class="draft" id="draft-${d.id}">
    <div class="draft-head">
      ${badge(d.channel)} ${badge(d.status)} ${modelBadge(d.model)}
      ${d.edited_by_human ? '<span class="badge new">human-edited</span>' : ""}
      <span class="small muted" style="margin-left:auto">${fmtDate(d.created_at)}</span>
    </div>
    <p class="draft-subject" id="draft-${d.id}-subject">${isEmail ? esc(d.subject) : (isEmail ? "" : "LinkedIn sequence")}</p>
    <div class="draft-body" id="draft-${d.id}-body">${esc(d.body)}</div>
    <div class="draft-actions">
      ${editable ? `<button class="btn secondary sm" onclick="editDraft(${d.id}, ${isEmail})">✏️ Edit</button>` : ""}
      ${d.status === "draft" ? `<button class="btn success sm" onclick="draftAction(${d.id}, 'approve')">✓ Approve</button>
                                <button class="btn danger sm" onclick="draftAction(${d.id}, 'reject')">✕ Reject</button>` : ""}
      ${d.status === "approved" ? `<button class="btn sm" onclick="draftAction(${d.id}, 'send')">📤 Mark sent</button>` : ""}
      <button class="btn ghost sm" onclick="copyDraft(${d.id})">Copy</button>
      ${d.status === "sent" ? `<span class="small muted">sent ${fmtDate(d.sent_at)} · follow-up auto-scheduled</span>` : ""}
    </div>
  </div>`;
}

async function runStep(id, step) {
  try {
    toast(`Running ${step}…`);
    if (step === "research") await api(`/api/companies/${id}/research`, { method: "POST" });
    else if (step === "qualify") await api(`/api/companies/${id}/qualify`, { method: "POST" });
    else await api(`/api/companies/${id}/outreach`, { method: "POST", body: { channels: ["email", "linkedin"] } });
    toast(`${step[0].toUpperCase() + step.slice(1)} completed.`);
    viewLeadDetail(id);
  } catch (error) { toast(error.message, true); }
}

async function draftAction(id, action) {
  if (action === "send" && !confirm("Confirm a human actually sent this approved message from your own account.\n\n(ProspectAI never transmits messages itself — this records the send and schedules a follow-up.)")) return;
  try {
    await api(`/api/outreach/${id}/${action}`, { method: "POST" });
    toast(action === "send" ? "Marked as sent — follow-up scheduled." : `Draft ${action}d.`);
    route();
  } catch (error) { toast(error.message, true); }
}

function editDraft(id, isEmail) {
  const bodyEl = document.getElementById(`draft-${id}-body`);
  const subjectEl = document.getElementById(`draft-${id}-subject`);
  if (bodyEl.querySelector("textarea")) return;
  const body = bodyEl.textContent;
  const subject = subjectEl.textContent;
  bodyEl.innerHTML = `
    ${isEmail ? `<input id="draft-${id}-subject-input" value="${esc(subject)}" style="margin-bottom:8px" />` : ""}
    <textarea id="draft-${id}-input">${esc(body)}</textarea>
    <div class="draft-actions" style="margin-top:8px">
      <button class="btn success sm" onclick="saveDraft(${id})">Save</button>
      <button class="btn secondary sm" onclick="route()">Cancel</button>
    </div>`;
}

async function saveDraft(id) {
  const body = document.getElementById(`draft-${id}-input`).value;
  const subjectInput = document.getElementById(`draft-${id}-subject-input`);
  const payload = { body };
  if (subjectInput) payload.subject = subjectInput.value;
  try {
    await api(`/api/outreach/${id}`, { method: "PATCH", body: payload });
    toast("Draft saved (marked human-edited).");
    route();
  } catch (error) { toast(error.message, true); }
}

function copyDraft(id) {
  const subject = document.getElementById(`draft-${id}-subject`);
  const body = document.getElementById(`draft-${id}-body`);
  const text = `${subject ? subject.textContent + "\n\n" : ""}${body.textContent}`;
  navigator.clipboard.writeText(text)
    .then(() => toast("Copied to clipboard."))
    .catch(() => toast("Copy failed — select the text manually.", true));
}

async function completeFollowup(id) {
  try {
    await api(`/api/followups/${id}/complete`, { method: "POST" });
    toast("Follow-up completed.");
    route();
  } catch (error) { toast(error.message, true); }
}

async function addFollowup(event, companyId) {
  event.preventDefault();
  const title = document.getElementById("fu-title").value;
  const dueDate = document.getElementById("fu-date").value;
  try {
    await api("/api/followups", { method: "POST", body: { company_id: companyId, title, due_date: dueDate } });
    toast("Reminder scheduled.");
    viewLeadDetail(companyId);
  } catch (error) { toast(error.message, true); }
}

/* ---------------- research & import ---------------- */

async function viewResearch() {
  $view.innerHTML = `
    <div class="grid two">
      <div class="card">
        <h3>Add a company &amp; run the AI pipeline</h3>
        <form onsubmit="submitCompany(event)">
          <div class="form-row">
            <div><label class="field">Company name *</label><input id="c-name" required placeholder="e.g. Brightline Analytics" /></div>
            <div><label class="field">Website</label><input id="c-website" placeholder="https://…" /></div>
          </div>
          <div class="form-row">
            <div><label class="field">Industry</label><input id="c-industry" placeholder="e.g. SaaS" /></div>
            <div><label class="field">Size band</label>
              <select id="c-size">
                <option value="">unknown</option>
                ${["1-10","11-50","51-200","201-500","501-1000","1001-5000","5000+"].map((s) => `<option>${s}</option>`).join("")}
              </select>
            </div>
          </div>
          <div class="form-row">
            <div><label class="field">Location</label><input id="c-location" placeholder="City, Country" /></div>
            <div><label class="field">Business model</label><input id="c-bm" placeholder="e.g. B2B SaaS" /></div>
          </div>
          <label class="field">Notes</label>
          <input id="c-desc" placeholder="Optional context" style="margin-bottom:14px" />
          <label style="display:flex;gap:8px;align-items:center;font-size:13.5px;margin-bottom:16px">
            <input type="checkbox" id="c-pipeline" checked style="width:auto" />
            Run the full AI pipeline after adding (research → qualify → draft outreach)
          </label>
          <button class="btn" type="submit" id="c-submit">Add company</button>
        </form>
      </div>

      <div>
        <div class="card" style="margin-bottom:16px">
          <h3>Import from CSV / Google Sheets</h3>
          <p class="small" style="line-height:1.6;margin-top:0">
            Download the template, fill rows in your spreadsheet, export as CSV and upload here.
            Existing companies are updated (matched by name); new ones are created.
          </p>
          <div class="draft-actions" style="margin-bottom:12px">
            <a class="btn secondary sm" href="/api/import/template">⬇ Template CSV</a>
            <a class="btn secondary sm" href="/api/export/companies">⬇ Export leads</a>
            <a class="btn secondary sm" href="/api/export/hubspot">⬇ HubSpot CSV</a>
          </div>
          <form onsubmit="importCsv(event)">
            <input type="file" id="i-file" accept=".csv,text/csv" required style="margin-bottom:10px" />
            <button class="btn secondary" type="submit">Upload CSV</button>
          </form>
          <div id="i-result" style="margin-top:10px"></div>
        </div>
        <div class="card">
          <h3>Compliance guardrails</h3>
          <ul class="small" style="line-height:1.8;margin:0;padding-left:18px">
            <li>Research uses <strong>public information only</strong> — no scraped personal contact data.</li>
            <li>Every message needs an <strong>explicit human approval</strong> before sending.</li>
            <li>No bulk sending — one reviewed draft at a time, from your own account.</li>
            <li>Drafts never invent metrics, customers or mutual connections.</li>
          </ul>
        </div>
      </div>
    </div>`;
}

async function submitCompany(event) {
  event.preventDefault();
  const button = document.getElementById("c-submit");
  button.disabled = true;
  button.textContent = "Working…";
  const payload = {
    name: document.getElementById("c-name").value,
    website: document.getElementById("c-website").value || null,
    industry: document.getElementById("c-industry").value || null,
    size: document.getElementById("c-size").value || null,
    location: document.getElementById("c-location").value || null,
    business_model: document.getElementById("c-bm").value || null,
    description: document.getElementById("c-desc").value || null,
  };
  try {
    const created = await api("/api/companies", { method: "POST", body: payload });
    if (document.getElementById("c-pipeline").checked) {
      toast("Running the AI pipeline (research → qualify → drafts)…");
      await api(`/api/companies/${created.id}/run-pipeline`, { method: "POST" });
      toast("Pipeline complete — review the drafts.");
    } else {
      toast("Company added.");
    }
    location.hash = `#/leads/${created.id}`;
  } catch (error) {
    toast(error.message, true);
    button.disabled = false;
    button.textContent = "Add company";
  }
}

async function importCsv(event) {
  event.preventDefault();
  const file = document.getElementById("i-file").files[0];
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  document.getElementById("i-result").innerHTML = '<div class="loading">Importing…</div>';
  try {
    const result = await api("/api/import/companies", { method: "POST", body: form });
    document.getElementById("i-result").innerHTML = `
      <p class="small"><strong>${result.created}</strong> created · <strong>${result.updated}</strong> updated
      ${result.skipped.length ? `· <strong style="color:#b91c1c">${result.skipped.length}</strong> skipped` : ""}</p>
      ${result.skipped.length ? `<ul class="small" style="color:#b91c1c;padding-left:18px">${result.skipped.map(esc).map((s) => `<li>${s}</li>`).join("")}</ul>` : ""}`;
    toast("Import finished.");
  } catch (error) {
    document.getElementById("i-result").innerHTML = `<p class="small fu-overdue">${esc(error.message)}</p>`;
    toast(error.message, true);
  }
}

/* ---------------- prompt library ---------------- */

async function viewPrompts() {
  const prompts = await api("/api/prompts");
  const details = await Promise.all(prompts.map((p) => api(`/api/prompts/${p.key}`)));
  $view.innerHTML = `
    <div class="card" style="margin-bottom:16px">
      <p style="margin:0;line-height:1.6">
        Every AI capability in this system is a <strong>versioned prompt template</strong> with validated
        variables and a structured JSON output schema. Prompts are shown exactly as they are sent —
        no hidden behaviour. Bump a version whenever wording changes, so stored results stay traceable
        to the prompt that produced them.
      </p>
    </div>
    ${details.map((p) => `
      <div class="card prompt-card" style="margin-bottom:16px">
        <div class="draft-head">
          <h3 style="margin:0">prompt/<strong>${esc(p.key)}</strong></h3>
          <span class="badge approved">v${esc(p.version)}</span>
          <span class="badge new">${esc(p.output_model)}</span>
        </div>
        <p class="small" style="margin:6px 0 4px">${esc(p.description)}</p>
        <p class="small muted">variables: ${p.variables.map((v) => `<code>{${esc(v)}}</code>`).join(" ")}</p>
        <details><summary class="small" style="cursor:pointer">System prompt</summary><pre>${esc(p.system)}</pre></details>
        <details><summary class="small" style="cursor:pointer">User template</summary><pre>${esc(p.user)}</pre></details>
      </div>`).join("")}`;
}

/* ---------------- boot ---------------- */

(async function boot() {
  try {
    const health = await api("/api/health");
    document.getElementById("provider-label").textContent =
      health.llm_provider === "mock"
        ? "LLM: offline mock (sample data)"
        : `LLM: ${health.llm_provider} · ${health.database}`;
  } catch {
    document.getElementById("provider-label").textContent = "API unreachable";
  }
  route();
})();
