/* ==========================================================================
   BEL QMS — Shared Module Metadata (Columns, Labels, Form Schemas)
   ========================================================================== */
(function (global) {
  "use strict";

  const esc = function (v) { return global.BEL.esc(v); };
  const badge = function (v) { return global.BEL.badge(v); };
  const fmtNum = function (v) { return global.BEL.fmtNum(v); };

  const MODULE_DEFS = {
    tsr: {
      key: "tsr",
      label: "Test Summary Report (TSR)",
      shortLabel: "TSR",
      subtitle: "Track Inhouse and Subcontract test summary reports and outcomes",
      columns: [
        { key: "report_no", label: "Report No", render: function (r) { return '<span class="mono"><strong>' + esc(r.report_no) + "</strong></span>"; } },
        { key: "type", label: "Type", render: function (r) { return badge(r.type); } },
        { key: "product_name", label: "Product / Assembly", render: function (r) { return '<div class="cell-truncate" title="' + esc(r.product_name) + '">' + esc(r.product_name) + "</div>"; } },
        { key: "serial_or_batch", label: "Serial / Batch", render: function (r) { return '<span class="mono">' + esc(r.serial_or_batch || "—") + "</span>"; } },
        { key: "test_date", label: "Test Date" },
        { key: "vendor_name", label: "Test Bay / Vendor", render: function (r) { return esc(r.vendor_name || "—"); } },
        { key: "result", label: "Result", render: function (r) { return badge(r.result); } },
        { key: "tested_by", label: "Tested By", render: function (r) { return esc(r.tested_by || "—"); } },
      ],
      fields: [
        { name: "report_no", label: "Report No", type: "text", required: true, placeholder: "e.g. TSR/NRH/2026/008" },
        { name: "type", label: "TSR Type", type: "select", required: true, options: ["Inhouse", "Subcontract"] },
        { name: "product_name", label: "Product / Assembly Name", type: "text", required: true, span: 2 },
        { name: "serial_or_batch", label: "Serial / Batch No", type: "text", placeholder: "e.g. SN-4430 / LOT-102" },
        { name: "test_date", label: "Test Date", type: "date", required: true, defaultToday: true },
        { name: "vendor_name", label: "Test Bay / Vendor Name", type: "text", placeholder: "Internal bay or subcontractor" },
        { name: "result", label: "Test Result", type: "select", required: true, options: ["Pass", "Fail", "Conditional Pass", "Pending"] },
        { name: "tested_by", label: "Tested By", type: "text" },
        { name: "remarks", label: "Remarks / Observations", type: "textarea", span: 2 },
      ],
      filterField: { name: "result", label: "All Results", options: ["Pass", "Fail", "Conditional Pass", "Pending"] },
    },

    air: {
      key: "air",
      label: "Acceptance Inspection Report (AIR)",
      shortLabel: "AIR",
      subtitle: "Incoming material lot inspections, PO traceability, and acceptance status",
      columns: [
        { key: "air_no", label: "AIR No", render: function (r) { return '<span class="mono"><strong>' + esc(r.air_no) + "</strong></span>"; } },
        { key: "item_name", label: "Item Name", render: function (r) { return '<div class="cell-truncate" title="' + esc(r.item_name) + '">' + esc(r.item_name) + "</div>"; } },
        { key: "po_number", label: "PO No", render: function (r) { return '<span class="mono">' + esc(r.po_number || "—") + "</span>"; } },
        { key: "supplier_name", label: "Supplier", render: function (r) { return esc(r.supplier_name || "—"); } },
        { key: "inspection_date", label: "Date" },
        { key: "lot_qty", label: "Lot", render: function (r) { return fmtNum(r.lot_qty); } },
        { key: "accepted_qty", label: "Acc / Rej", render: function (r) { return '<span style="color:#047857;font-weight:600">' + fmtNum(r.accepted_qty) + '</span> / <span style="color:#be123c;font-weight:600">' + fmtNum(r.rejected_qty) + "</span>"; } },
        { key: "status", label: "Status", render: function (r) { return badge(r.status); } },
      ],
      fields: [
        { name: "air_no", label: "AIR No", type: "text", required: true, placeholder: "e.g. AIR/NRH/2026/016" },
        { name: "inspection_date", label: "Inspection Date", type: "date", required: true, defaultToday: true },
        { name: "item_name", label: "Item Name", type: "text", required: true, span: 2 },
        { name: "po_number", label: "PO Number", type: "text", placeholder: "e.g. PO-450320" },
        { name: "supplier_name", label: "Supplier Name", type: "text" },
        { name: "lot_qty", label: "Lot Qty", type: "number", min: 0, required: true, defaultValue: 0 },
        { name: "accepted_qty", label: "Accepted Qty", type: "number", min: 0, required: true, defaultValue: 0 },
        { name: "rejected_qty", label: "Rejected Qty", type: "number", min: 0, required: true, defaultValue: 0 },
        { name: "status", label: "Inspection Status", type: "select", required: true, options: ["Accepted", "Partially Accepted", "Rejected", "Pending"] },
        { name: "inspector_name", label: "Inspector Name", type: "text", span: 2 },
        { name: "remarks", label: "Remarks", type: "textarea", span: 2 },
      ],
      filterField: { name: "status", label: "All Statuses", options: ["Accepted", "Partially Accepted", "Rejected", "Pending"] },
    },

    inspected: {
      key: "inspected",
      label: "No. of Inspected Items",
      shortLabel: "Inspected Items",
      subtitle: "Batch-wise quantities inspected, accepted, rejected, and rejection reasons",
      columns: [
        { key: "record_date", label: "Date" },
        { key: "item_category", label: "Item Category", render: function (r) { return "<strong>" + esc(r.item_category) + "</strong>"; } },
        { key: "part_number", label: "Part No", render: function (r) { return '<span class="mono">' + esc(r.part_number || "—") + "</span>"; } },
        { key: "qty_inspected", label: "Inspected", render: function (r) { return "<strong>" + fmtNum(r.qty_inspected) + "</strong>"; } },
        { key: "qty_accepted", label: "Accepted", render: function (r) { return '<span style="color:#047857;font-weight:600">' + fmtNum(r.qty_accepted) + "</span>"; } },
        { key: "qty_rejected", label: "Rejected", render: function (r) { return '<span style="color:#be123c;font-weight:600">' + fmtNum(r.qty_rejected) + "</span>"; } },
        { key: "yield", label: "Yield %", render: function (r) {
          const t = Number(r.qty_inspected) || 0;
          const pct = t > 0 ? ((Number(r.qty_accepted) / t) * 100).toFixed(1) + "%" : "—";
          return "<strong>" + pct + "</strong>";
        }},
        { key: "rejection_reason", label: "Rejection Reason", render: function (r) { return '<div class="cell-truncate" title="' + esc(r.rejection_reason || "") + '">' + esc(r.rejection_reason || "—") + "</div>"; } },
      ],
      fields: [
        { name: "record_date", label: "Record Date", type: "date", required: true, defaultToday: true },
        { name: "part_number", label: "Part Number", type: "text", placeholder: "e.g. PN-NRH-621" },
        { name: "item_category", label: "Item Category", type: "text", required: true, span: 2 },
        { name: "qty_inspected", label: "Qty Inspected", type: "number", min: 0, required: true, defaultValue: 0 },
        { name: "qty_accepted", label: "Qty Accepted", type: "number", min: 0, required: true, defaultValue: 0 },
        { name: "qty_rejected", label: "Qty Rejected", type: "number", min: 0, required: true, defaultValue: 0 },
        { name: "inspector_name", label: "Inspector Name", type: "text" },
        { name: "rejection_reason", label: "Primary Rejection Reason", type: "text", span: 2 },
        { name: "remarks", label: "Remarks", type: "textarea", span: 2 },
      ],
    },

    customer_offerings: {
      key: "customer_offerings",
      label: "Customer Offering",
      shortLabel: "Customer Offering",
      subtitle: "Systems offered to Defence / Space customers (DGQA, DQA, CQAL, DRDO, ISRO)",
      columns: [
        { key: "offering_no", label: "Offering No", render: function (r) { return '<span class="mono"><strong>' + esc(r.offering_no) + "</strong></span>"; } },
        { key: "customer_name", label: "Customer / Agency", render: function (r) { return esc(r.customer_name); } },
        { key: "product_or_system", label: "Product / System", render: function (r) { return '<div class="cell-truncate" title="' + esc(r.product_or_system) + '">' + esc(r.product_or_system) + "</div>"; } },
        { key: "offering_date", label: "Offering Date" },
        { key: "qty_offered", label: "Off / Clr", render: function (r) { return fmtNum(r.qty_offered) + " / <strong>" + fmtNum(r.qty_cleared) + "</strong>"; } },
        { key: "clearance_status", label: "Clearance", render: function (r) { return badge(r.clearance_status); } },
        { key: "representative_name", label: "Customer Rep", render: function (r) { return esc(r.representative_name || "—"); } },
      ],
      fields: [
        { name: "offering_no", label: "Offering No", type: "text", required: true, placeholder: "e.g. CO/NRH/2026/004" },
        { name: "offering_date", label: "Offering Date", type: "date", required: true, defaultToday: true },
        { name: "customer_name", label: "Customer / Inspection Agency", type: "text", required: true, placeholder: "e.g. Indian Air Force (DGQA)" },
        { name: "representative_name", label: "Customer Representative", type: "text" },
        { name: "product_or_system", label: "Product / System Offered", type: "text", required: true, span: 2 },
        { name: "qty_offered", label: "Qty Offered", type: "number", min: 0, required: true, defaultValue: 1 },
        { name: "qty_cleared", label: "Qty Cleared", type: "number", min: 0, required: true, defaultValue: 0 },
        { name: "clearance_status", label: "Clearance Status", type: "select", required: true, options: ["Cleared", "Observations", "Pending", "Deferred"], span: 2 },
        { name: "remarks", label: "Remarks / Punch Points", type: "textarea", span: 2 },
      ],
      filterField: { name: "clearance_status", label: "All Clearance Status", options: ["Cleared", "Observations", "Pending", "Deferred"] },
    },

    audits: {
      key: "audits",
      label: "Audits",
      shortLabel: "Audits",
      subtitle: "Internal & external quality audits, findings, corrective actions, and closure status",
      columns: [
        { key: "audit_no", label: "Audit No", render: function (r) { return '<span class="mono"><strong>' + esc(r.audit_no) + "</strong></span>"; } },
        { key: "audit_type", label: "Type", render: function (r) { return badge(r.audit_type); } },
        { key: "audit_standard", label: "Standard", render: function (r) { return esc(r.audit_standard || "—"); } },
        { key: "audit_date", label: "Date" },
        { key: "findings", label: "Findings", render: function (r) { return '<div class="cell-truncate" title="' + esc(r.findings) + '">' + esc(r.findings) + "</div>"; } },
        { key: "severity", label: "Severity", render: function (r) { return badge(r.severity); } },
        { key: "status", label: "Status", render: function (r) { return badge(r.status); } },
      ],
      fields: [
        { name: "audit_no", label: "Audit No", type: "text", required: true, placeholder: "e.g. AUD/NRH/2026/04" },
        { name: "audit_type", label: "Audit Type", type: "select", required: true, options: ["Internal", "External"] },
        { name: "audit_standard", label: "Standard / Scope", type: "text", placeholder: "e.g. ISO 9001:2015, AS9100D" },
        { name: "audit_date", label: "Audit Date", type: "date", required: true, defaultToday: true },
        { name: "auditor_name", label: "Auditor Name / Agency", type: "text", required: true },
        { name: "severity", label: "Finding Severity", type: "select", required: true, options: ["Compliant", "Observation", "Minor", "Major"] },
        { name: "findings", label: "Audit Findings", type: "textarea", required: true, span: 2 },
        { name: "action_taken", label: "Corrective / Preventive Action Taken", type: "textarea", span: 2 },
        { name: "target_date", label: "Target Closure Date", type: "date" },
        { name: "status", label: "Status", type: "select", required: true, options: ["Open", "In Progress", "Closed"] },
      ],
      filterField: { name: "audit_type", label: "All Audit Types", options: ["Internal", "External"] },
      extraFilterField: { name: "status", label: "All Statuses", options: ["Open", "In Progress", "Closed"] },
    },

    trainings: {
      key: "trainings",
      label: "Trainings",
      shortLabel: "Trainings",
      subtitle: "Quality, safety, technical, and SOP competency training programs",
      columns: [
        { key: "training_date", label: "Date" },
        { key: "topic", label: "Topic", render: function (r) { return '<div class="cell-truncate" title="' + esc(r.topic) + '"><strong>' + esc(r.topic) + "</strong></div>"; } },
        { key: "trainer", label: "Trainer" },
        { key: "training_type", label: "Category", render: function (r) { return '<span class="badge badge-slate">' + esc(r.training_type) + "</span>"; } },
        { key: "attendees_count", label: "Attendees", render: function (r) { return "<strong>" + fmtNum(r.attendees_count) + "</strong>"; } },
        { key: "duration_hours", label: "Duration", render: function (r) { return r.duration_hours + " hrs"; } },
        { key: "effectiveness_status", label: "Status", render: function (r) { return badge(r.effectiveness_status); } },
      ],
      fields: [
        { name: "topic", label: "Training Topic", type: "text", required: true, span: 2 },
        { name: "trainer", label: "Trainer Name", type: "text", required: true },
        { name: "training_type", label: "Category", type: "select", required: true, options: ["Technical", "Quality Standards", "Safety", "Process/SOP", "Soft Skills"] },
        { name: "training_date", label: "Training Date", type: "date", required: true, defaultToday: true },
        { name: "attendees_count", label: "Attendees Count", type: "number", min: 0, required: true, defaultValue: 10 },
        { name: "duration_hours", label: "Duration (Hours)", type: "number", step: "0.5", min: 0.5, required: true, defaultValue: 2 },
        { name: "location", label: "Location / Hall", type: "text" },
        { name: "effectiveness_status", label: "Status", type: "select", required: true, options: ["Completed", "Evaluated", "Scheduled"], span: 2 },
        { name: "remarks", label: "Remarks / Evaluation", type: "textarea", span: 2 },
      ],
      filterField: { name: "training_type", label: "All Categories", options: ["Technical", "Quality Standards", "Safety", "Process/SOP", "Soft Skills"] },
    },
  };

  global.BELModules = MODULE_DEFS;
})(window);
