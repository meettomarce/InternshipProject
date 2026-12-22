/* ==========================================================================
   BEL QMS — Department User Dashboard Controller
   Strict single-department CRUD across all 6 operational modules.
   ========================================================================== */
(function () {
  "use strict";

  const { esc, fmtNum, toast, apiFetch, badge, openModal, closeModal, debounce, buildQueryString } = window.BEL;
  const MODULES = window.BELModules;
  const TODAY = document.body.getAttribute("data-today") || new Date().toISOString().slice(0, 10);

  const state = {
    view: "overview",
    tsrType: "all",       // "all" | "Inhouse" | "Subcontract"
    records: [],
    editingId: null,
    deletingId: null,
    lastSummary: null,
  };

  function setView(viewKey) {
    state.view = viewKey;
    document.querySelectorAll(".nav-item[data-view]").forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-view") === viewKey);
    });
    // Close mobile sidebar after selection
    const sb = document.getElementById("sidebar");
    const bd = document.getElementById("sidebar-backdrop");
    if (sb) sb.classList.remove("open");
    if (bd) bd.classList.remove("open");

    const overviewPane = document.getElementById("overview-pane");
    const modulePane = document.getElementById("module-pane");
    const titleEl = document.getElementById("topbar-title");
    const subEl = document.getElementById("topbar-subtitle");

    if (viewKey === "overview") {
      overviewPane.classList.remove("hidden");
      modulePane.classList.add("hidden");
      titleEl.textContent = "Department Overview";
      subEl.textContent = document.body.getAttribute("data-dept-name") + " — Quality Management SBU";
      loadOverview();
      return;
    }

    const def = MODULES[viewKey];
    if (!def) return;
    overviewPane.classList.add("hidden");
    modulePane.classList.remove("hidden");
    titleEl.textContent = def.label;
    subEl.textContent = def.subtitle;

    // Show TSR tabs only on TSR module
    const tsrTabs = document.getElementById("tsr-tabs");
    if (tsrTabs) tsrTabs.classList.toggle("hidden", viewKey !== "tsr");

    // Populate module-specific filter dropdowns
    renderExtraFilters(def);

    // Clear search/date on module switch
    document.getElementById("mod-search").value = "";
    loadModuleRecords();
  }

  function renderExtraFilters(def) {
    const slot = document.getElementById("mod-extra-filters");
    slot.innerHTML = "";
    const addSelect = function (f) {
      const sel = document.createElement("select");
      sel.className = "form-control";
      sel.style.width = "160px";
      sel.style.padding = "6px 9px";
      sel.setAttribute("data-filter-name", f.name);
      sel.innerHTML = '<option value="all">' + esc(f.label) + "</option>" +
        f.options.map(function (o) { return '<option value="' + esc(o) + '">' + esc(o) + "</option>"; }).join("");
      sel.addEventListener("change", loadModuleRecords);
      slot.appendChild(sel);
    };
    if (def.filterField) addSelect(def.filterField);
    if (def.extraFilterField) addSelect(def.extraFilterField);
  }

  function collectModuleQueryParams() {
    const params = {
      search: document.getElementById("mod-search").value,
      date_from: document.getElementById("mod-date-from").value,
      date_to: document.getElementById("mod-date-to").value,
    };
    if (state.view === "tsr" && state.tsrType !== "all") {
      params.type = state.tsrType;
    }
    document.querySelectorAll("#mod-extra-filters select[data-filter-name]").forEach(function (sel) {
      if (sel.value && sel.value !== "all") {
        params[sel.getAttribute("data-filter-name")] = sel.value;
      }
    });
    return params;
  }

  async function loadOverview() {
    try {
      const data = await apiFetch("/api/dashboard/dept-summary");
      state.lastSummary = data;
      const k = data.kpis;

      document.getElementById("kpi-tsr-val").textContent = fmtNum(k.tsr.total);
      document.getElementById("kpi-tsr-meta").textContent =
        k.tsr.inhouse + " Inhouse • " + k.tsr.subcontract + " Subcontract • " + k.tsr.pass_rate + "% Pass";

      document.getElementById("kpi-air-val").textContent = fmtNum(k.air.total);
      document.getElementById("kpi-air-meta").textContent =
        fmtNum(k.air.lot_qty) + " units received • " + k.air.pending_count + " pending";

      document.getElementById("kpi-insp-val").textContent = fmtNum(k.inspected.qty_inspected);
      document.getElementById("kpi-insp-meta").textContent =
        k.inspected.acceptance_rate + "% acceptance • " + fmtNum(k.inspected.qty_rejected) + " rejected";

      document.getElementById("kpi-co-val").textContent = fmtNum(k.customer_offerings.total);
      document.getElementById("kpi-co-meta").textContent =
        k.customer_offerings.cleared + " cleared • " + k.customer_offerings.pending + " pending";

      document.getElementById("kpi-aud-val").textContent = fmtNum(k.audits.total);
      document.getElementById("kpi-aud-meta").textContent =
        k.audits.open + " open • " + k.audits.in_progress + " in progress • " + k.audits.closed + " closed";

      document.getElementById("kpi-trn-val").textContent = fmtNum(k.trainings.total);
      document.getElementById("kpi-trn-meta").textContent =
        fmtNum(k.trainings.attendees) + " attendees • " + k.trainings.hours + " hrs";

      // Sidebar live badges
      document.getElementById("badge-tsr").textContent = k.tsr.total;
      document.getElementById("badge-air").textContent = k.air.total;
      document.getElementById("badge-inspected").textContent = k.inspected.entries;
      document.getElementById("badge-customer_offerings").textContent = k.customer_offerings.total;
      document.getElementById("badge-audits").textContent = k.audits.total;
      document.getElementById("badge-trainings").textContent = k.trainings.total;

      renderOverviewCharts(data);
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function renderOverviewCharts(data) {
    if (!data) return;
    const trend = data.monthly_inspected || [];
    window.BELCharts.renderGroupedBarChart("dept-inspected-chart", {
      labels: trend.map(function (t) { return t.label; }),
      series: [
        { name: "Accepted", color: "#0ea5e9", values: trend.map(function (t) { return t.accepted; }) },
        { name: "Rejected", color: "#e11d48", values: trend.map(function (t) { return t.rejected; }) },
      ],
      height: 245,
    });

    window.BELCharts.renderDonutChart("dept-tsr-donut", {
      segments: [
        { label: "Inhouse", value: data.kpis.tsr.inhouse, color: "#0284c7" },
        { label: "Subcontract", value: data.kpis.tsr.subcontract, color: "#7c3aed" },
      ],
      centerValue: data.kpis.tsr.total,
      centerLabel: "Total TSRs",
      size: 195,
    });
  }

  async function refreshSidebarCounts() {
    try {
      const data = await apiFetch("/api/dashboard/dept-summary");
      const k = data.kpis;
      document.getElementById("badge-tsr").textContent = k.tsr.total;
      document.getElementById("badge-air").textContent = k.air.total;
      document.getElementById("badge-inspected").textContent = k.inspected.entries;
      document.getElementById("badge-customer_offerings").textContent = k.customer_offerings.total;
      document.getElementById("badge-audits").textContent = k.audits.total;
      document.getElementById("badge-trainings").textContent = k.trainings.total;
      state.lastSummary = data;

      // Update TSR tab counts (all vs inhouse vs subcontract)
      document.getElementById("tsr-count-all").textContent = k.tsr.total;
      document.getElementById("tsr-count-inhouse").textContent = k.tsr.inhouse;
      document.getElementById("tsr-count-subcontract").textContent = k.tsr.subcontract;
    } catch (_e) {
      // ignore background count error
    }
  }

  async function loadModuleRecords() {
    const def = MODULES[state.view];
    if (!def) return;
    const qs = buildQueryString(collectModuleQueryParams());
    try {
      const data = await apiFetch("/api/modules/" + state.view + qs);
      state.records = data.records || [];
      renderTable(def, state.records);
      if (state.view === "tsr") {
        refreshSidebarCounts();
      }
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function renderTable(def, rows) {
    const thead = document.getElementById("mod-thead");
    const tbody = document.getElementById("mod-tbody");
    const foot = document.getElementById("mod-table-count");

    thead.innerHTML =
      "<tr>" +
      def.columns.map(function (c) { return "<th>" + esc(c.label) + "</th>"; }).join("") +
      '<th style="width:100px;text-align:right;">Actions</th>' +
      "</tr>";

    if (!rows.length) {
      tbody.innerHTML =
        '<tr><td colspan="' + (def.columns.length + 1) + '">' +
        '<div class="empty-state"><strong>No records found</strong>Try clearing filters or click "+ Add Record" to create one.</div>' +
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
        "<tr>" + cells +
        '<td style="text-align:right;">' +
        '<div class="cell-actions">' +
        '<button type="button" class="btn-icon" title="Edit" data-edit-id="' + r.id + '">' +
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>' +
        "</button>" +
        '<button type="button" class="btn-icon danger" title="Delete" data-delete-id="' + r.id + '">' +
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>' +
        "</button>" +
        "</div></td></tr>"
      );
    }).join("");

    foot.textContent = "Showing " + rows.length + " record" + (rows.length === 1 ? "" : "s") +
      " — Department scope enforced on server";

    tbody.querySelectorAll("[data-edit-id]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const id = Number(btn.getAttribute("data-edit-id"));
        const rec = state.records.find(function (x) { return x.id === id; });
        if (rec) openRecordModal(rec);
      });
    });
    tbody.querySelectorAll("[data-delete-id]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.deletingId = Number(btn.getAttribute("data-delete-id"));
        openModal("delete-modal");
      });
    });
  }

  function openRecordModal(existingRecord) {
    const def = MODULES[state.view];
    if (!def) return;
    state.editingId = existingRecord ? existingRecord.id : null;

    document.getElementById("record-modal-title").textContent =
      (existingRecord ? "Edit " : "Add ") + def.shortLabel + " Record";
    document.getElementById("record-form-error").classList.add("hidden");

    const fieldsWrap = document.getElementById("record-form-fields");
    fieldsWrap.innerHTML = def.fields.map(function (f) {
      let val = existingRecord ? (existingRecord[f.name] ?? "") : "";
      if (!existingRecord) {
        if (f.defaultToday) val = TODAY;
        else if (f.defaultValue !== undefined) val = f.defaultValue;
        else if (state.view === "tsr" && f.name === "type" && state.tsrType !== "all") val = state.tsrType;
      }

      const reqMark = f.required ? '<span class="req">*</span>' : "";
      const spanClass = f.span === 2 ? " span-2" : "";
      const id = "rf-" + f.name;
      let inputHtml = "";

      if (f.type === "select") {
        inputHtml =
          '<select class="form-control" id="' + id + '" name="' + f.name + '"' + (f.required ? " required" : "") + ">" +
          f.options.map(function (o) {
            return '<option value="' + esc(o) + '"' + (String(val) === o ? " selected" : "") + ">" + esc(o) + "</option>";
          }).join("") +
          "</select>";
      } else if (f.type === "textarea") {
        inputHtml =
          '<textarea class="form-control" id="' + id + '" name="' + f.name + '"' +
          (f.required ? " required" : "") + ' placeholder="' + esc(f.placeholder || "") + '">' + esc(val) + "</textarea>";
      } else {
        const extra =
          (f.min !== undefined ? ' min="' + f.min + '"' : "") +
          (f.step !== undefined ? ' step="' + f.step + '"' : "");
        inputHtml =
          '<input class="form-control" type="' + f.type + '" id="' + id + '" name="' + f.name + '"' +
          ' value="' + esc(val) + '" placeholder="' + esc(f.placeholder || "") + '"' +
          extra + (f.required ? " required" : "") + ">";
      }

      return '<div class="form-group' + spanClass + '" style="margin-bottom:0;">' +
        '<label for="' + id + '">' + esc(f.label) + reqMark + "</label>" +
        inputHtml + "</div>";
    }).join("");

    // Auto-calculate helper for Inspected Items / AIR
    if (state.view === "inspected") {
      const insp = document.getElementById("rf-qty_inspected");
      const acc = document.getElementById("rf-qty_accepted");
      const rej = document.getElementById("rf-qty_rejected");
      if (insp && acc && rej) {
        rej.addEventListener("input", function () {
          const i = Number(insp.value) || 0;
          const r = Number(rej.value) || 0;
          if (i >= r && !existingRecord) acc.value = i - r;
        });
      }
    }

    openModal("record-modal");
  }

  async function saveRecord(e) {
    e.preventDefault();
    const def = MODULES[state.view];
    const errBox = document.getElementById("record-form-error");
    errBox.classList.add("hidden");

    const payload = {};
    def.fields.forEach(function (f) {
      const el = document.getElementById("rf-" + f.name);
      if (el) payload[f.name] = el.value;
    });

    try {
      if (state.editingId) {
        await apiFetch("/api/modules/" + state.view + "/" + state.editingId, {
          method: "PUT",
          body: payload,
        });
        toast(def.shortLabel + " record updated.", "success");
      } else {
        await apiFetch("/api/modules/" + state.view, {
          method: "POST",
          body: payload,
        });
        toast(def.shortLabel + " record added.", "success");
      }
      closeModal("record-modal");
      loadModuleRecords();
      refreshSidebarCounts();
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  }

  async function confirmDelete() {
    if (!state.deletingId) return;
    try {
      await apiFetch("/api/modules/" + state.view + "/" + state.deletingId, { method: "DELETE" });
      closeModal("delete-modal");
      state.deletingId = null;
      toast("Record deleted.", "success");
      loadModuleRecords();
      refreshSidebarCounts();
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function exportCurrentModule(format) {
    if (state.view === "overview") return;
    const params = collectModuleQueryParams();
    params.format = format;
    window.location.href = "/api/export/" + state.view + buildQueryString(params);
  }

  document.addEventListener("DOMContentLoaded", function () {
    // Sidebar navigation
    document.querySelectorAll(".nav-item[data-view]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        setView(btn.getAttribute("data-view"));
      });
    });

    // Overview KPI quick jump
    document.querySelectorAll("[data-jump-view]").forEach(function (el) {
      el.addEventListener("click", function () {
        setView(el.getAttribute("data-jump-view"));
      });
    });

    // TSR Inhouse / Subcontract tabs
    document.querySelectorAll("#tsr-tabs .tab-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("#tsr-tabs .tab-btn").forEach(function (b) { b.classList.remove("active"); });
        btn.classList.add("active");
        state.tsrType = btn.getAttribute("data-tsr-type");
        loadModuleRecords();
      });
    });

    // Search & date filters
    document.getElementById("mod-search").addEventListener("input", debounce(loadModuleRecords, 250));
    document.getElementById("mod-date-from").addEventListener("change", loadModuleRecords);
    document.getElementById("mod-date-to").addEventListener("change", loadModuleRecords);
    document.getElementById("mod-reset-filters").addEventListener("click", function () {
      document.getElementById("mod-search").value = "";
      document.getElementById("mod-date-from").value = "";
      document.getElementById("mod-date-to").value = "";
      document.querySelectorAll("#mod-extra-filters select").forEach(function (s) { s.value = "all"; });
      if (state.view === "tsr") {
        state.tsrType = "all";
        document.querySelectorAll("#tsr-tabs .tab-btn").forEach(function (b) {
          b.classList.toggle("active", b.getAttribute("data-tsr-type") === "all");
        });
      }
      loadModuleRecords();
    });

    // Add / Save / Delete buttons
    document.getElementById("btn-add-record").addEventListener("click", function () { openRecordModal(null); });
    document.getElementById("record-form").addEventListener("submit", saveRecord);
    document.getElementById("confirm-delete-btn").addEventListener("click", confirmDelete);

    // Exports
    document.getElementById("btn-export-csv").addEventListener("click", function () { exportCurrentModule("csv"); });
    document.getElementById("btn-export-xlsx").addEventListener("click", function () { exportCurrentModule("xlsx"); });

    // Responsive chart redraw
    window.addEventListener("resize", debounce(function () {
      if (state.view === "overview" && state.lastSummary) {
        renderOverviewCharts(state.lastSummary);
      }
    }, 220));

    // Initial load
    refreshSidebarCounts();
    loadOverview();
  });
})();
