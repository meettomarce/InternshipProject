/* ==========================================================================
   BEL QMS — Shared Offline Utilities (Zero Dependencies)
   ========================================================================== */
(function (global) {
  "use strict";

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  function esc(val) {
    if (val === null || val === undefined) return "";
    return String(val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtNum(n) {
    const num = Number(n);
    if (!Number.isFinite(num)) return "0";
    return num.toLocaleString("en-IN");
  }

  function toast(message, type) {
    let container = document.getElementById("toast-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "toast-container";
      container.className = "toast-container";
      document.body.appendChild(container);
    }
    const el = document.createElement("div");
    el.className = "toast " + (type || "info");
    el.textContent = message;
    container.appendChild(el);
    setTimeout(function () {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.25s ease";
      setTimeout(function () {
        el.remove();
      }, 260);
    }, 3400);
  }

  async function apiFetch(url, options) {
    const opts = Object.assign({ method: "GET", headers: {} }, options || {});
    const method = (opts.method || "GET").toUpperCase();
    if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
      opts.headers["X-CSRF-Token"] = getCsrfToken();
      if (opts.body && typeof opts.body !== "string") {
        opts.headers["Content-Type"] = "application/json";
        opts.body = JSON.stringify(opts.body);
      }
    }
    const resp = await fetch(url, opts);
    if (resp.status === 401) {
      window.location.href = "/login";
      throw new Error("Session expired. Redirecting to login...");
    }
    const data = await resp.json().catch(function () { return {}; });
    if (!resp.ok) {
      throw new Error(data.error || "Request failed (" + resp.status + ").");
    }
    return data;
  }

  function badge(text) {
    const t = String(text || "");
    const map = {
      "Pass": "badge-success",
      "Accepted": "badge-success",
      "Cleared": "badge-success",
      "Closed": "badge-success",
      "Compliant": "badge-success",
      "Evaluated": "badge-success",
      "Completed": "badge-success",

      "Conditional Pass": "badge-warning",
      "Partially Accepted": "badge-warning",
      "Pending": "badge-warning",
      "Observations": "badge-warning",
      "Observation": "badge-warning",
      "In Progress": "badge-info",
      "Scheduled": "badge-info",
      "Minor": "badge-warning",

      "Fail": "badge-danger",
      "Rejected": "badge-danger",
      "Deferred": "badge-danger",
      "Major": "badge-danger",
      "Open": "badge-danger",

      "Inhouse": "badge-inhouse",
      "Subcontract": "badge-subcon",
      "Internal": "badge-navy",
      "External": "badge-info",
    };
    const cls = map[t] || "badge-slate";
    return '<span class="badge ' + cls + '">' + esc(t || "-") + "</span>";
  }

  function openModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove("hidden");
  }

  function closeModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add("hidden");
  }

  function bindCommonUI() {
    // Mobile sidebar toggle
    const menuBtn = document.getElementById("mobile-menu-btn");
    const sidebar = document.getElementById("sidebar");
    const backdrop = document.getElementById("sidebar-backdrop");
    if (menuBtn && sidebar && backdrop) {
      menuBtn.addEventListener("click", function () {
        sidebar.classList.toggle("open");
        backdrop.classList.toggle("open");
      });
      backdrop.addEventListener("click", function () {
        sidebar.classList.remove("open");
        backdrop.classList.remove("open");
      });
    }

    // Close modals via [data-close-modal]
    document.querySelectorAll("[data-close-modal]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        closeModal(btn.getAttribute("data-close-modal"));
      });
    });

    // Change Password modal wiring
    const pwBtn = document.getElementById("open-password-modal");
    const pwForm = document.getElementById("password-form");
    if (pwBtn) {
      pwBtn.addEventListener("click", function () {
        if (pwForm) pwForm.reset();
        const err = document.getElementById("pw-error");
        if (err) err.classList.add("hidden");
        openModal("password-modal");
      });
    }
    if (pwForm) {
      pwForm.addEventListener("submit", async function (e) {
        e.preventDefault();
        const errBox = document.getElementById("pw-error");
        const cur = document.getElementById("pw-current").value;
        const next = document.getElementById("pw-new").value;
        const conf = document.getElementById("pw-confirm").value;
        if (next !== conf) {
          errBox.textContent = "New password and confirmation do not match.";
          errBox.classList.remove("hidden");
          return;
        }
        try {
          await apiFetch("/api/change-password", {
            method: "POST",
            body: { current_password: cur, new_password: next },
          });
          closeModal("password-modal");
          toast("Password updated successfully.", "success");
        } catch (err) {
          errBox.textContent = err.message;
          errBox.classList.remove("hidden");
        }
      });
    }
  }

  function debounce(fn, waitMs) {
    let timer = null;
    return function () {
      const ctx = this;
      const args = arguments;
      clearTimeout(timer);
      timer = setTimeout(function () { fn.apply(ctx, args); }, waitMs || 250);
    };
  }

  function buildQueryString(params) {
    const usp = new URLSearchParams();
    Object.keys(params || {}).forEach(function (k) {
      const v = params[k];
      if (v !== null && v !== undefined && String(v).trim() !== "" && v !== "all") {
        usp.set(k, String(v).trim());
      }
    });
    const str = usp.toString();
    return str ? "?" + str : "";
  }

  document.addEventListener("DOMContentLoaded", bindCommonUI);

  global.BEL = {
    esc: esc,
    fmtNum: fmtNum,
    toast: toast,
    apiFetch: apiFetch,
    badge: badge,
    openModal: openModal,
    closeModal: closeModal,
    debounce: debounce,
    buildQueryString: buildQueryString,
    getCsrfToken: getCsrfToken,
  };
})(window);
