const API_BASE = window.API_BASE || "/api";

const SUPPORTED_TYPES = ["int", "float", "str", "bool", "date"];

const state = {
  selectedFile: null,
  columnRules: [],
  activeReport: null,
  activeFilter: "all",
  searchQuery: "",
};

const els = {
  apiStatus: document.getElementById("api-status"),
  loadDemoBtn: document.getElementById("load-demo-btn"),
  dropzone: document.getElementById("dropzone"),
  fileInput: document.getElementById("csv-file"),
  browseBtn: document.getElementById("browse-btn"),
  fileMeta: document.getElementById("file-meta"),
  addColBtn: document.getElementById("add-col-btn"),
  columnsTbody: document.getElementById("columns-tbody"),
  dupSubsetInput: document.getElementById("dup-subset-input"),
  fullRowDup: document.getElementById("full-row-dup"),
  rulesJson: document.getElementById("rules-json"),
  errorBanner: document.getElementById("error-banner"),
  errorBannerText: document.getElementById("error-banner-text"),
  dismissErrorBtn: document.getElementById("dismiss-error-btn"),
  validateBtn: document.getElementById("validate-btn"),
  submitSpinner: document.getElementById("submit-spinner"),
  validateBtnLabel: document.getElementById("validate-btn-label"),
  reportsList: document.getElementById("reports-list"),
  refreshReportsBtn: document.getElementById("refresh-reports-btn"),
  resultsPanel: document.getElementById("results-panel"),
  reportTitle: document.getElementById("report-title"),
  reportSubtitle: document.getElementById("report-subtitle"),
  deleteReportBtn: document.getElementById("delete-report-btn"),
  kpiPassRate: document.getElementById("kpi-pass-rate"),
  kpiRows: document.getElementById("kpi-rows"),
  kpiNulls: document.getElementById("kpi-nulls"),
  kpiTypes: document.getElementById("kpi-types"),
  kpiDups: document.getElementById("kpi-dups"),
  kpiDuration: document.getElementById("kpi-duration"),
  columnHealthTbody: document.getElementById("column-health-tbody"),
  truncatedNote: document.getElementById("truncated-note"),
  filterTabs: document.getElementById("filter-tabs"),
  issueSearch: document.getElementById("issue-search"),
  issuesTbody: document.getElementById("issues-tbody"),
};

function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function showError(message) {
  els.errorBannerText.textContent = message;
  els.errorBanner.classList.remove("hidden");
}

function clearError() {
  els.errorBannerText.textContent = "";
  els.errorBanner.classList.add("hidden");
}

function formatApiError(body, fallback) {
  if (!body || !body.detail) return fallback;
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail)) {
    return body.detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
  }
  return JSON.stringify(body.detail);
}

async function checkHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    if (!res.ok) throw new Error("Unhealthy");
    els.apiStatus.textContent = "API Online";
    els.apiStatus.className = "status-pill ok";
  } catch {
    els.apiStatus.textContent = "API Offline";
    els.apiStatus.className = "status-pill err";
  }
}

function parseCsvHeader(line) {
  const cols = [];
  let current = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      inQuotes = !inQuotes;
    } else if (ch === "," && !inQuotes) {
      cols.push(current.trim());
      current = "";
    } else {
      current += ch;
    }
  }
  cols.push(current.trim());
  return cols.filter(Boolean);
}

function buildRulesFromState() {
  const dupText = els.dupSubsetInput.value.trim();
  const duplicateSubset = dupText
    ? dupText.split(",").map((s) => s.trim()).filter(Boolean)
    : null;

  return {
    columns: state.columnRules
      .filter((col) => col.name.trim() !== "")
      .map((col) => ({
        name: col.name.trim(),
        dtype: col.dtype,
        allow_null: col.allow_null,
        required: col.required,
      })),
    duplicate_subset: duplicateSubset,
    check_full_row_duplicates: els.fullRowDup.checked,
    max_sample_issues: 100,
  };
}

function syncJsonFromBuilder() {
  els.rulesJson.value = JSON.stringify(buildRulesFromState(), null, 2);
}

function renderRuleBuilder() {
  els.columnsTbody.innerHTML = "";
  if (!state.columnRules.length) {
    els.columnsTbody.innerHTML =
      '<tr><td colspan="5" class="muted">No column rules yet. Upload a CSV or click + Add Column.</td></tr>';
    syncJsonFromBuilder();
    return;
  }

  state.columnRules.forEach((rule, index) => {
    const tr = document.createElement("tr");
    const options = SUPPORTED_TYPES.map(
      (t) => `<option value="${t}" ${rule.dtype === t ? "selected" : ""}>${t}</option>`
    ).join("");

    tr.innerHTML = `
      <td><input type="text" class="col-name-input" value="${escapeHtml(rule.name)}" placeholder="column_name" /></td>
      <td><select class="col-dtype-select">${options}</select></td>
      <td><input type="checkbox" class="col-null-cb" ${rule.allow_null ? "checked" : ""} /></td>
      <td><input type="checkbox" class="col-req-cb" ${rule.required ? "checked" : ""} /></td>
      <td><button type="button" class="icon-btn remove-col-btn" title="Remove column">&times;</button></td>
    `;

    tr.querySelector(".col-name-input").addEventListener("input", (e) => {
      state.columnRules[index].name = e.target.value;
      syncJsonFromBuilder();
    });
    tr.querySelector(".col-dtype-select").addEventListener("change", (e) => {
      state.columnRules[index].dtype = e.target.value;
      syncJsonFromBuilder();
    });
    tr.querySelector(".col-null-cb").addEventListener("change", (e) => {
      state.columnRules[index].allow_null = e.target.checked;
      syncJsonFromBuilder();
    });
    tr.querySelector(".col-req-cb").addEventListener("change", (e) => {
      state.columnRules[index].required = e.target.checked;
      syncJsonFromBuilder();
    });
    tr.querySelector(".remove-col-btn").addEventListener("click", () => {
      state.columnRules.splice(index, 1);
      renderRuleBuilder();
    });

    els.columnsTbody.appendChild(tr);
  });

  syncJsonFromBuilder();
}

function syncBuilderFromJson() {
  try {
    const parsed = JSON.parse(els.rulesJson.value);
    if (Array.isArray(parsed.columns)) {
      state.columnRules = parsed.columns.map((c) => ({
        name: String(c.name || ""),
        dtype: SUPPORTED_TYPES.includes(c.dtype) ? c.dtype : "str",
        allow_null: c.allow_null !== false,
        required: c.required !== false,
      }));
    }
    els.dupSubsetInput.value = Array.isArray(parsed.duplicate_subset)
      ? parsed.duplicate_subset.join(", ")
      : "";
    els.fullRowDup.checked = Boolean(parsed.check_full_row_duplicates);
    renderRuleBuilderPreserveJson();
    clearError();
  } catch {
    // Allow user to keep typing invalid JSON; backend/submit will surface 422 if submitted as-is.
  }
}

function renderRuleBuilderPreserveJson() {
  const saved = els.rulesJson.value;
  renderRuleBuilder();
  els.rulesJson.value = saved;
}

async function handleFileSelection(file) {
  if (!file) return;
  clearError();
  state.selectedFile = file;
  els.fileMeta.textContent = `${file.name} (${formatFileSize(file.size)})`;
  els.validateBtn.disabled = false;

  const sliceText = await file.slice(0, 16384).text();
  const firstLine = sliceText.split(/\r?\n/)[0] || "";
  const headers = parseCsvHeader(firstLine);
  if (headers.length) {
    state.columnRules = headers.map((name) => ({
      name,
      dtype: "str",
      allow_null: true,
      required: true,
    }));
    renderRuleBuilder();
  }
}

function loadSampleDemo() {
  clearError();
  const demoCsv = [
    "id,name,age,balance,signup_date,is_active",
    "1,Alice,29,1250.50,2025-01-15,true",
    "2,,34,890.00,2025-02-10,false",
    "3,Charlie,not_an_int,420.75,2025-03-05,true",
    "4,Diana,41,bad_float,2025-04-01,yes",
    "5,Evan,27,310.00,not-a-date,false",
    "1,Alice Duplicate,29,1250.50,2025-01-15,true",
  ].join("\n") + "\n";

  const file = new File([demoCsv], "demo_customers.csv", { type: "text/csv" });
  state.selectedFile = file;
  els.fileMeta.textContent = `${file.name} (${formatFileSize(file.size)})`;
  els.validateBtn.disabled = false;

  state.columnRules = [
    { name: "id", dtype: "int", allow_null: false, required: true },
    { name: "name", dtype: "str", allow_null: false, required: true },
    { name: "age", dtype: "int", allow_null: false, required: true },
    { name: "balance", dtype: "float", allow_null: false, required: true },
    { name: "signup_date", dtype: "date", allow_null: false, required: true },
    { name: "is_active", dtype: "bool", allow_null: false, required: true },
  ];
  els.dupSubsetInput.value = "id";
  els.fullRowDup.checked = false;
  renderRuleBuilder();
}

function setSubmitting(loading) {
  els.validateBtn.disabled = loading || !state.selectedFile;
  els.submitSpinner.classList.toggle("hidden", !loading);
  els.validateBtnLabel.textContent = loading ? "Validating…" : "Run Validation";
}

async function runValidation() {
  if (!state.selectedFile) return;
  clearError();
  setSubmitting(true);

  try {
    const formData = new FormData();
    formData.append("file", state.selectedFile);
    formData.append("rules", els.rulesJson.value || "{}");

    const res = await fetch(`${API_BASE}/validate`, {
      method: "POST",
      body: formData,
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(formatApiError(body, `Validation failed (HTTP ${res.status}).`));
    }

    renderReportDetail(body);
    await loadReports();
  } catch (err) {
    showError(err.message);
  } finally {
    setSubmitting(false);
  }
}

async function loadReports() {
  try {
    const res = await fetch(`${API_BASE}/reports`);
    if (!res.ok) throw new Error("Failed to load reports");
    const reports = await res.json();
    if (!reports.length) {
      els.reportsList.innerHTML = '<p class="muted">No stored reports yet.</p>';
      return;
    }

    els.reportsList.innerHTML = "";
    reports.forEach((rep) => {
      const div = document.createElement("div");
      div.className = "report-item";
      if (state.activeReport && state.activeReport.id === rep.id) {
        div.classList.add("active");
      }
      div.innerHTML = `
        <div>
          <strong>${escapeHtml(rep.filename)}</strong>
          <div class="muted">${rep.total_rows.toLocaleString()} rows · ${rep.total_issues.toLocaleString()} issues</div>
        </div>
        <div class="report-item-actions">
          <strong>${rep.pass_rate}%</strong>
          <button type="button" class="icon-btn delete-item-btn" title="Delete report">&times;</button>
        </div>
      `;
      div.addEventListener("click", () => fetchReportDetail(rep.id));
      div.querySelector(".delete-item-btn").addEventListener("click", async (e) => {
        e.stopPropagation();
        await deleteReportById(rep.id);
      });
      els.reportsList.appendChild(div);
    });
  } catch {
    els.reportsList.innerHTML = '<p class="muted">Unable to load reports.</p>';
  }
}

async function fetchReportDetail(reportId) {
  const res = await fetch(`${API_BASE}/reports/${reportId}`);
  if (!res.ok) return;
  const detail = await res.json();
  renderReportDetail(detail);
  await loadReports();
}

async function deleteReportById(reportId) {
  const res = await fetch(`${API_BASE}/reports/${reportId}`, { method: "DELETE" });
  if (!res.ok) return;
  if (state.activeReport && state.activeReport.id === reportId) {
    state.activeReport = null;
    els.resultsPanel.classList.add("hidden");
  }
  await loadReports();
}

function renderReportDetail(report) {
  state.activeReport = report;
  els.resultsPanel.classList.remove("hidden");
  els.reportTitle.textContent = `Report #${report.id} — ${report.filename}`;
  els.reportSubtitle.textContent = `Created ${new Date(report.created_at).toLocaleString()}`;

  els.kpiPassRate.textContent = `${report.pass_rate}%`;
  els.kpiRows.textContent = report.total_rows.toLocaleString();
  els.kpiNulls.textContent = report.null_issues_count.toLocaleString();
  els.kpiTypes.textContent = report.type_issues_count.toLocaleString();
  els.kpiDups.textContent = report.duplicate_issues_count.toLocaleString();
  els.kpiDuration.textContent = `${report.duration_ms} ms`;

  els.truncatedNote.classList.toggle("hidden", !report.issues_truncated);
  renderColumnHealth(report);
  renderIssuesTable();
}

function renderColumnHealth(report) {
  const counts = report.per_column_counts || {};
  const entries = Object.entries(counts);
  if (!entries.length) {
    els.columnHealthTbody.innerHTML =
      '<tr><td colspan="4" class="muted">All checked columns passed with 0 violations.</td></tr>';
    return;
  }

  els.columnHealthTbody.innerHTML = entries
    .map(([col, count]) => {
      const pct = report.total_rows ? ((count / report.total_rows) * 100).toFixed(2) : "0.00";
      const statusBadge =
        count > 0
          ? '<span class="badge badge-type">Issues Found</span>'
          : '<span class="badge badge-ok">Healthy</span>';
      return `
        <tr>
          <td><code>${escapeHtml(col)}</code></td>
          <td>${count.toLocaleString()}</td>
          <td>${pct}%</td>
          <td>${statusBadge}</td>
        </tr>
      `;
    })
    .join("");
}

function renderIssuesTable() {
  if (!state.activeReport) return;
  const q = state.searchQuery.toLowerCase();
  const filtered = state.activeReport.issues.filter((item) => {
    const typeMatch =
      state.activeFilter === "all" || item.check_type === state.activeFilter;
    const textMatch =
      !q ||
      item.column_name.toLowerCase().includes(q) ||
      (item.actual_value || "").toLowerCase().includes(q) ||
      item.message.toLowerCase().includes(q);
    return typeMatch && textMatch;
  });

  if (!filtered.length) {
    els.issuesTbody.innerHTML =
      '<tr><td colspan="5" class="muted">No matching sample violations.</td></tr>';
    return;
  }

  els.issuesTbody.innerHTML = filtered
    .map(
      (item) => `
      <tr>
        <td>${item.row_number}</td>
        <td><code>${escapeHtml(item.column_name)}</code></td>
        <td><span class="badge badge-${badgeSuffix(item.check_type)}">${escapeHtml(formatCheckType(item.check_type))}</span></td>
        <td><code>${escapeHtml(item.actual_value ?? "NULL")}</code></td>
        <td>${escapeHtml(item.message)}</td>
      </tr>
    `
    )
    .join("");
}

function formatCheckType(checkType) {
  if (checkType === "type") return "Type Mismatch";
  if (checkType === "null") return "Null";
  return "Duplicate";
}

function badgeSuffix(checkType) {
  if (checkType === "null") return "null";
  if (checkType === "type") return "type";
  return "dup";
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

els.browseBtn.addEventListener("click", (e) => {
  e.stopPropagation();
  els.fileInput.click();
});
els.dropzone.addEventListener("click", () => els.fileInput.click());
els.fileInput.addEventListener("change", (e) => handleFileSelection(e.target.files[0]));

els.dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  els.dropzone.classList.add("dragover");
});
els.dropzone.addEventListener("dragleave", () => els.dropzone.classList.remove("dragover"));
els.dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  els.dropzone.classList.remove("dragover");
  handleFileSelection(e.dataTransfer.files[0]);
});

els.addColBtn.addEventListener("click", () => {
  state.columnRules.push({ name: "", dtype: "str", allow_null: true, required: true });
  renderRuleBuilder();
});
els.dupSubsetInput.addEventListener("input", syncJsonFromBuilder);
els.fullRowDup.addEventListener("change", syncJsonFromBuilder);
els.rulesJson.addEventListener("input", syncBuilderFromJson);
els.loadDemoBtn.addEventListener("click", loadSampleDemo);
els.dismissErrorBtn.addEventListener("click", clearError);
els.validateBtn.addEventListener("click", runValidation);
els.refreshReportsBtn.addEventListener("click", loadReports);
els.deleteReportBtn.addEventListener("click", () => {
  if (state.activeReport) deleteReportById(state.activeReport.id);
});

els.filterTabs.addEventListener("click", (e) => {
  const btn = e.target.closest(".tab-btn");
  if (!btn) return;
  els.filterTabs.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
  state.activeFilter = btn.dataset.type;
  renderIssuesTable();
});

els.issueSearch.addEventListener("input", (e) => {
  state.searchQuery = e.target.value;
  renderIssuesTable();
});

renderRuleBuilder();
checkHealth();
loadReports();
