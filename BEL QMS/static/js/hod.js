/* ==========================================================================
   BEL QMS — HOD / SBU Head Executive Dashboard Controller
   Full read, cross-department filter, local SVG analytics, and CSV/XLSX export.
   ========================================================================== */
(function () {
  "use strict";

  const { esc, fmtNum, toast, apiFetch, badge, openModal, debounce, buildQueryString } = window.BEL;
  const MODULES = window.BELModules;
  const DEPT_COLORS = ["#0284c7", "#0f2a4a", "#059669", "#d97706"];

  const state = {
    departmentId: "all",
    dateFrom: "",
    dateTo: "",
    module: "tsr",
    tsrType: "all",
    search: "",
    monthlyMode: "line", // "line" | "bar"
    lastSummary: null,
    records: [],
  };

  function getGlobalFilterParams() {
    return {
      department_id: state.departmentId !== "all" ? state.departmentId : "",
      date_from: state.dateFrom,
      date_to: state.dateTo,
    };
  }

  async function loadSummary() {
    try {
      const qs = buildQueryString(getGlobalFilterParams());
      const data = await apiFetch("/api/dashboard/hod-summary" + qs);
      state.lastSummary = data;
      renderTotals(data.totals);
      renderDeptCards(data.departments);
      renderCharts(data);
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function renderTotals(t) {
    document.getElementById("sbu-tsr-val").textContent = fmtNum(t.tsr_total);
    document.getElementById("sbu-tsr-meta").textContent =
      t.tsr_inhouse + " Inhouse • " + t.tsr_subcontract + " Subcontract • " + t.tsr_pass_rate + "% Pass";

    document.getElementById("sbu-insp-val").textContent = fmtNum(t.inspected);
    document.getElementById("sbu-insp-meta").textContent =
      t.acceptance_rate + "% accepted • " + fmtNum(t.rejected) + " rejected";

    document.getElementById("sbu-air-val").textContent = fmtNum(t.air_total);
    document.getElementById("sbu-air-meta").textContent = fmtNum(t.air_lot_qty) + " total lot units";

    document.getElementById("sbu-aud-val").textContent = fmtNum(t.audits_total);
    document.getElementById("sbu-aud-meta").textContent =
      t.audits_open + " open • " + t.audits_in_progress + " in prog. • " + t.audits_closed + " closed";

    document.getElementById("sbu-co-val").textContent = fmtNum(t.co_cleared) + "/" + fmtNum(t.co_total);
    document.getElementById("sbu-co-meta").textContent =
      t.co_pending + " pending • " + t.co_observations + " obs.";

    document.getElementById("sbu-trn-val").textContent = fmtNum(t.trainings_attendees);
    document.getElementById("sbu-trn-meta").textContent =
      t.trainings_total + " sessions • " + t.trainings_hours + " hrs";
  }

  function renderDeptCards(departments) {
    const grid = document.getElementById("dept-cards-grid");
    grid.innerHTML = departments.map(function (d) {
      const k = d.kpis;
      const isActive = state.departmentId !== "all" && String(d.id) === String(state.departmentId);
      const isDimmed = state.departmentId !== "all" && !isActive;
      return (
        '<button type="button" class="dept-card' +
        (isActive ? " active-focus" : "") + (isDimmed ? " dimmed" : "") +
        '" data-dept-id="' + d.id + '">' +
        '<div class="dept-card-header">' +
        '<span class="dept-code-badge">' + esc(d.code) + "</span>" +
        '<span class="dept-rate-pill">' + k.inspected.acceptance_rate + "% Yield</span>" +
        "</div>" +
        '<div class="dept-card-name">' + esc(d.name) + "</div>" +
        '<div class="dept-mini-stats">' +
        '<div class="dept-mini-stat"><div class="label">TSRs</div><div class="val">' + k.tsr.total +
        '</div><div class="sub">' + k.tsr.inhouse + " IH / " + k.tsr.subcontract + " SC</div></div>" +
        '<div class="dept-mini-stat"><div class="label">Inspected</div><div class="val">' + fmtNum(k.inspected.qty_inspected) +
        '</div><div class="sub">' + fmtNum(k.inspected.qty_rejected) + " Rej</div></div>" +
        '<div class="dept-mini-stat"><div class="label">AIR / CO</div><div class="val">' + k.air.total + " / " + k.customer_offerings.total +
        '</div><div class="sub">' + k.customer_offerings.cleared + " cleared</div></div>" +
        '<div class="dept-mini-stat"><div class="label">Audits / Trn</div><div class="val">' + k.audits.total + " / " + k.trainings.total +
        '</div><div class="sub">' + (k.audits.open + k.audits.in_progress) + " open aud.</div></div>" +
        "</div></button>"
      );
    }).join("");

    grid.querySelectorAll("[data-dept-id]").forEach(function (card) {
      card.addEventListener("click", function () {
        const clickedId = card.getAttribute("data-dept-id");
        state.departmentId = (String(state.departmentId) === clickedId) ? "all" : clickedId;
        document.getElementById("hod-filter-dept").value = state.departmentId;
        refreshAll();
      });
    });
  }

  function renderCharts(data) {
    if (!data) return;

    // 1. TSR Inhouse vs Subcontract comparison chart
    const tsrComp = data.tsr_comparison || [];
    window.BELCharts.renderGroupedBarChart("hod-tsr-chart", {
      labels: tsrComp.map(function (c) { return c.name; }),
      series: [
        { name: "Inhouse TSR", color: "#0284c7", values: tsrComp.map(function (c) { return c.inhouse; }) },
        { name: "Subcontract TSR", color: "#7c3aed", values: tsrComp.map(function (c) { return c.subcontract; }) },
      ],
      height: 255,
    });

    // 2. Monthly Inspected Items across departments
    const mi = data.monthly_inspected || { labels: [], series: [] };
    const lineSeries = (mi.series || []).map(function (s, idx) {
      return {
        name: s.name,
        color: DEPT_COLORS[idx % DEPT_COLORS.length],
        values: s.values,
      };
    });
    if (state.monthlyMode === "bar") {
      window.BELCharts.renderGroupedBarChart("hod-monthly-chart", {
        labels: mi.labels,
        series: lineSeries,
        height: 255,
      });
    } else {
      window.BELCharts.renderMultiLineChart("hod-monthly-chart", {
        labels: mi.labels,
        series: lineSeries,
        height: 255,
      });
    }

    // 3. Audit Status Donut
    const t = data.totals;
    window.BELCharts.renderDonutChart("hod-audit-donut", {
      segments: [
        { label: "Closed", value: t.audits_closed, color: "#059669" },
        { label: "In Progress", value: t.audits_in_progress, color: "#0284c7" },
        { label: "Open", value: t.audits_open, color: "#e11d48" },
      ],
      centerValue: t.audits_total,
      centerLabel: "Audits",
      size: 185,
    });

    // 4. Customer Offerings Donut
    window.BELCharts.renderDonutChart("hod-co-donut", {
      segments: [
        { label: "Cleared", value: t.co_cleared, color: "#059669" },
        { label: "Observations", value: t.co_observations, color: "#f59e0b" },
        { label: "Pending", value: t.co_pending, color: "#0284c7" },
        { label: "Deferred", value: t.co_deferred, color: "#e11d48" },
      ],
      centerValue: t.co_total,
      centerLabel: "Offerings",
      size: 185,
    });
  }

  function collectTableParams() {
    const params = Object.assign(getGlobalFilterParams(), {
      search: state.search,
    });
    if (state.module === "tsr" && state.tsrType !== "all") {
      params.type = state.tsrType;
    }
    return params;
  }

  async function loadModuleTable() {
    const def = MODULES[state.module];
    if (!def) return;
    document.getElementById("hod-table-title").textContent = def.label;
    document.getElementById("hod-table-subtitle").textContent =
      state.departmentId === "all"
        ? "Showing records across all 4 departments"
        : "Filtered to selected department";
    document.getElementById("hod-tsr-tabs").classList.toggle("hidden", state.module !== "tsr");

    try {
      const data = await apiFetch("/api/modules/" + state.module + buildQueryString(collectTableParams()));
      state.records = data.records || [];
      renderTable(def, state.records);
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function renderTable(def, rows) {
    const thead = document.getElementById("hod-thead");
    const tbody = document.getElementById("hod-tbody");
    const foot = document.getElementById("hod-table-count");

    thead.innerHTML =
      "<tr><th>Dept</th>" +
      def.columns.map(function (c) { return "<th>" + esc(c.label) + "</th>"; }).join("") +
      '<th style="width:68px;text-align:right;">View</th></tr>';

    if (!rows.length) {
      tbody.innerHTML =
        '<tr><td colspan="' + (def.columns.length + 2) + '">' +
        '<div class="empty-state"><strong>No matching records</strong>Adjust the department, date range, or search filters.</div>' +
        "</td></tr>";
      foot.textContent = "Showing 0 records";
      return;
    }

    tbody.innerHTML = rows.map(function (r) {
      const cells = def.columns.map(function (c) {
        const html = c.render ? c.render(r) : esc(r[c.key] === null || r[c.key] === undefined ? "—" : r[c.key]);
        return "<td>" + html + "</td>";
      }).join("");
      return (
        '<tr><td><span class="dept-code-badge" title="' + esc(r.department_name) + '">' + esc(r.department_code) + "</span></td>" +
        cells +
        '<td style="text-align:right;">' +
        '<button type="button" class="btn-icon" title="Inspect Record" data-view-id="' + r.id + '">' +
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>' +
        "</button></td></tr>"
      );
    }).join("");

    foot.textContent = "Showing " + rows.length + " record" + (rows.length === 1 ? "" : "s") + " (Read-only SBU view)";

    tbody.querySelectorAll("[data-view-id]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const id = Number(btn.getAttribute("data-view-id"));
        const rec = state.records.find(function (x) { return x.id === id; });
        if (rec) openDetailModal(def, rec);
      });
    });
  }

  function openDetailModal(def, rec) {
    document.getElementById("detail-modal-title").textContent =
      def.shortLabel + " Details — " + rec.department_name;
    const grid = document.getElementById("detail-modal-body");
    const items = [
      { label: "Department", value: rec.department_name + " (" + rec.department_code + ")", span: 2 },
    ];
    def.fields.forEach(function (f) {
      items.push({
        label: f.label,
        value: rec[f.name] === null || rec[f.name] === undefined || rec[f.name] === "" ? "—" : rec[f.name],
        span: f.span === 2 ? 2 : 1,
      });
    });
    grid.innerHTML = items.map(function (it) {
      return '<div class="detail-item' + (it.span === 2 ? " span-2" : "") + '">' +
        '<div class="d-label">' + esc(it.label) + "</div>" +
        '<div class="d-val">' + esc(it.value) + "</div></div>";
    }).join("");
    openModal("detail-modal");
  }

  function syncSidebarModule(modKey) {
    state.module = modKey;
    document.getElementById("hod-filter-module").value = modKey;
    document.querySelectorAll(".nav-item[data-mod]").forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-mod") === modKey);
    });
  }

  function refreshAll() {
    loadSummary();
    loadModuleTable();
  }

  document.addEventListener("DOMContentLoaded", function () {
    // Sidebar quick module links
    document.querySelectorAll(".nav-item[data-mod]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const mod = btn.getAttribute("data-mod");
        syncSidebarModule(mod);
        loadModuleTable();
        const tbl = document.getElementById("hod-records-section");
        if (tbl) tbl.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });

    document.getElementById("nav-sbu-top").addEventListener("click", function () {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    // Global filter controls
    document.getElementById("hod-filter-dept").addEventListener("change", function (e) {
      state.departmentId = e.target.value;
      refreshAll();
    });
    document.getElementById("hod-filter-from").addEventListener("change", function (e) {
      state.dateFrom = e.target.value;
      refreshAll();
    });
    document.getElementById("hod-filter-to").addEventListener("change", function (e) {
      state.dateTo = e.target.value;
      refreshAll();
    });
    document.getElementById("hod-filter-module").addEventListener("change", function (e) {
      syncSidebarModule(e.target.value);
      loadModuleTable();
    });
    document.getElementById("hod-reset-btn").addEventListener("click", function () {
      state.departmentId = "all";
      state.dateFrom = "";
      state.dateTo = "";
      state.search = "";
      state.tsrType = "all";
      document.getElementById("hod-filter-dept").value = "all";
      document.getElementById("hod-filter-from").value = "";
      document.getElementById("hod-filter-to").value = "";
      document.getElementById("hod-search").value = "";
      document.querySelectorAll("#hod-tsr-tabs .tab-btn").forEach(function (b) {
        b.classList.toggle("active", b.getAttribute("data-tsr-type") === "all");
      });
      refreshAll();
    });

    // TSR filter pills
    document.querySelectorAll("#hod-tsr-tabs .tab-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("#hod-tsr-tabs .tab-btn").forEach(function (b) { b.classList.remove("active"); });
        btn.classList.add("active");
        state.tsrType = btn.getAttribute("data-tsr-type");
        loadModuleTable();
      });
    });

    // Monthly chart toggle (Line / Bar)
    document.querySelectorAll("[data-monthly-mode]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("[data-monthly-mode]").forEach(function (b) { b.classList.remove("active"); });
        btn.classList.add("active");
        state.monthlyMode = btn.getAttribute("data-monthly-mode");
        if (state.lastSummary) renderCharts(state.lastSummary);
      });
    });

    // Table search
    document.getElementById("hod-search").addEventListener("input", debounce(function (e) {
      state.search = e.target.value;
      loadModuleTable();
    }, 250));

    // Export actions
    document.getElementById("btn-export-summary-csv").addEventListener("click", function () {
      const p = Object.assign(getGlobalFilterParams(), { format: "csv" });
      window.location.href = "/api/export/summary" + buildQueryString(p);
    });
    document.getElementById("btn-export-full-xlsx").addEventListener("click", function () {
      const p = Object.assign(getGlobalFilterParams(), { format: "xlsx" });
      window.location.href = "/api/export/summary" + buildQueryString(p);
    });
    document.getElementById("btn-export-module-csv").addEventListener("click", function () {
      const p = Object.assign(collectTableParams(), { format: "csv" });
      window.location.href = "/api/export/" + state.module + buildQueryString(p);
    });
    document.getElementById("btn-export-module-xlsx").addEventListener("click", function () {
      const p = Object.assign(collectTableParams(), { format: "xlsx" });
      window.location.href = "/api/export/" + state.module + buildQueryString(p);
    });

    // Resize redraw
    window.addEventListener("resize", debounce(function () {
      if (state.lastSummary) renderCharts(state.lastSummary);
    }, 220));

    // Initial load
    syncSidebarModule("tsr");
    refreshAll();
  });
})();
