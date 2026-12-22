/* ==========================================================================
   BEL QMS — Local Zero-Dependency Interactive SVG Chart Engine
   100% Offline: Grouped Bars, Multi-Line/Column Charts & Donut Charts
   ========================================================================== */
(function (global) {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  function el(tag, attrs, parent) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        node.setAttribute(k, attrs[k]);
      });
    }
    if (parent) parent.appendChild(node);
    return node;
  }

  function ensureTooltip() {
    let tip = document.getElementById("bel-chart-tooltip");
    if (!tip) {
      tip = document.createElement("div");
      tip.id = "bel-chart-tooltip";
      tip.className = "chart-tooltip";
      document.body.appendChild(tip);
    }
    return tip;
  }

  function showTip(evt, html) {
    const tip = ensureTooltip();
    tip.innerHTML = html;
    tip.classList.add("visible");
    positionTip(evt);
  }

  function positionTip(evt) {
    const tip = ensureTooltip();
    const pad = 14;
    let x = evt.clientX + pad;
    let y = evt.clientY - pad - tip.offsetHeight;
    if (x + tip.offsetWidth > window.innerWidth - 10) {
      x = evt.clientX - tip.offsetWidth - pad;
    }
    if (y < 10) {
      y = evt.clientY + pad;
    }
    tip.style.left = Math.max(8, x) + "px";
    tip.style.top = Math.max(8, y) + "px";
  }

  function hideTip() {
    const tip = ensureTooltip();
    tip.classList.remove("visible");
  }

  function niceMax(rawMax) {
    if (rawMax <= 0) return 4;
    const exp = Math.floor(Math.log10(rawMax));
    const base = Math.pow(10, exp);
    const frac = rawMax / base;
    let nice;
    if (frac <= 1) nice = 1;
    else if (frac <= 2) nice = 2;
    else if (frac <= 2.5) nice = 2.5;
    else if (frac <= 5) nice = 5;
    else nice = 10;
    return Math.ceil((rawMax / (nice * base)) * 1) * nice * base;
  }

  function appendLegend(container, items) {
    const legend = document.createElement("div");
    legend.className = "chart-legend";
    items.forEach(function (it) {
      const span = document.createElement("span");
      span.className = "chart-legend-item";
      const sw = document.createElement("span");
      sw.className = "chart-legend-swatch";
      sw.style.backgroundColor = it.color;
      span.appendChild(sw);
      const txt = document.createElement("span");
      txt.textContent = it.label;
      span.appendChild(txt);
      legend.appendChild(span);
    });
    container.appendChild(legend);
  }

  function renderEmpty(container, msg) {
    container.innerHTML = '<div class="chart-empty">' + global.BEL.esc(msg || "No data available for current filter.") + "</div>";
  }

  /* ------------------------------------------------------------------------
     Grouped Bar Chart
     opts: { labels: [], series: [{ name, color, values: [] }], height }
     ------------------------------------------------------------------------ */
  function renderGroupedBarChart(containerId, opts) {
    const container = document.getElementById(containerId);
    if (!container) return;
    const labels = opts.labels || [];
    const series = opts.series || [];
    if (!labels.length || !series.length) {
      renderEmpty(container);
      return;
    }

    let maxVal = 0;
    series.forEach(function (s) {
      (s.values || []).forEach(function (v) { if (v > maxVal) maxVal = v; });
    });
    const yMax = niceMax(maxVal);
    const width = Math.max(container.clientWidth || 520, 320);
    const height = opts.height || 240;
    const pad = { top: 18, right: 16, bottom: 38, left: 46 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    container.innerHTML = "";
    const svg = el("svg", { viewBox: "0 0 " + width + " " + height, role: "img" }, container);

    // Y gridlines & labels
    const ticks = 4;
    for (let i = 0; i <= ticks; i++) {
      const val = (yMax / ticks) * i;
      const y = pad.top + plotH - (val / yMax) * plotH;
      el("line", {
        x1: pad.left, y1: y, x2: width - pad.right, y2: y,
        stroke: i === 0 ? "#cbd5e1" : "#e2e8f0",
        "stroke-dasharray": i === 0 ? "" : "3,3",
        "stroke-width": "1",
      }, svg);
      const t = el("text", {
        x: pad.left - 8, y: y + 4,
        "text-anchor": "end", fill: "#64748b", "font-size": "11",
      }, svg);
      t.textContent = Number.isInteger(val) ? val.toLocaleString("en-IN") : Math.round(val).toLocaleString("en-IN");
    }

    // Bars
    const groupW = plotW / labels.length;
    const barGap = 4;
    const innerPad = Math.max(8, groupW * 0.22);
    const usableW = Math.max(12, groupW - innerPad * 2);
    const barW = Math.max(6, Math.min(34, (usableW - barGap * (series.length - 1)) / series.length));
    const totalBarsW = barW * series.length + barGap * (series.length - 1);

    labels.forEach(function (lbl, gi) {
      const groupCenter = pad.left + gi * groupW + groupW / 2;
      const startX = groupCenter - totalBarsW / 2;

      series.forEach(function (s, si) {
        const val = Number((s.values && s.values[gi]) || 0);
        const h = yMax > 0 ? Math.max(0, (val / yMax) * plotH) : 0;
        const x = startX + si * (barW + barGap);
        const y = pad.top + plotH - h;

        const rect = el("rect", {
          x: x, y: y, width: barW, height: Math.max(h, val > 0 ? 2 : 0),
          rx: 4, ry: 4, fill: s.color, opacity: "0.92", style: "cursor:pointer",
        }, svg);

        rect.addEventListener("mouseenter", function (e) {
          rect.setAttribute("opacity", "1");
          showTip(
            e,
            "<strong>" + global.BEL.esc(lbl) + "</strong>" +
            global.BEL.esc(s.name) + ": <b>" + global.BEL.fmtNum(val) + "</b>"
          );
        });
        rect.addEventListener("mousemove", positionTip);
        rect.addEventListener("mouseleave", function () {
          rect.setAttribute("opacity", "0.92");
          hideTip();
        });

        if (val > 0 && barW >= 18) {
          const valLbl = el("text", {
            x: x + barW / 2, y: y - 5,
            "text-anchor": "middle", fill: "#334155", "font-size": "10.5", "font-weight": "600",
          }, svg);
          valLbl.textContent = val;
        }
      });

      const xText = el("text", {
        x: groupCenter, y: height - 14,
        "text-anchor": "middle", fill: "#475569", "font-size": "11.5", "font-weight": "600",
      }, svg);
      xText.textContent = lbl.length > 16 ? lbl.slice(0, 15) + "…" : lbl;
    });

    if (opts.showLegend !== false) {
      appendLegend(container, series.map(function (s) {
        return { label: s.name, color: s.color };
      }));
    }
  }

  /* ------------------------------------------------------------------------
     Multi-Series Line Chart
     opts: { labels: [], series: [{ name, color, values: [] }], height }
     ------------------------------------------------------------------------ */
  function renderMultiLineChart(containerId, opts) {
    const container = document.getElementById(containerId);
    if (!container) return;
    const labels = opts.labels || [];
    const series = opts.series || [];
    if (!labels.length || !series.length) {
      renderEmpty(container);
      return;
    }

    let maxVal = 0;
    series.forEach(function (s) {
      (s.values || []).forEach(function (v) { if (v > maxVal) maxVal = v; });
    });
    const yMax = niceMax(maxVal);
    const width = Math.max(container.clientWidth || 560, 320);
    const height = opts.height || 245;
    const pad = { top: 20, right: 20, bottom: 38, left: 48 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    container.innerHTML = "";
    const svg = el("svg", { viewBox: "0 0 " + width + " " + height, role: "img" }, container);

    const ticks = 4;
    for (let i = 0; i <= ticks; i++) {
      const val = (yMax / ticks) * i;
      const y = pad.top + plotH - (val / yMax) * plotH;
      el("line", {
        x1: pad.left, y1: y, x2: width - pad.right, y2: y,
        stroke: i === 0 ? "#cbd5e1" : "#e2e8f0",
        "stroke-dasharray": i === 0 ? "" : "3,3",
      }, svg);
      const t = el("text", {
        x: pad.left - 8, y: y + 4,
        "text-anchor": "end", fill: "#64748b", "font-size": "11",
      }, svg);
      t.textContent = Math.round(val).toLocaleString("en-IN");
    }

    function xFor(idx) {
      if (labels.length === 1) return pad.left + plotW / 2;
      return pad.left + (idx / (labels.length - 1)) * plotW;
    }
    function yFor(val) {
      return pad.top + plotH - (val / yMax) * plotH;
    }

    // X labels
    labels.forEach(function (lbl, idx) {
      const t = el("text", {
        x: xFor(idx), y: height - 14,
        "text-anchor": "middle", fill: "#475569", "font-size": "11.5", "font-weight": "600",
      }, svg);
      t.textContent = lbl;
    });

    // Series paths + dots
    series.forEach(function (s) {
      const pts = labels.map(function (_, idx) {
        return { x: xFor(idx), y: yFor(Number((s.values && s.values[idx]) || 0)), v: Number((s.values && s.values[idx]) || 0) };
      });
      if (pts.length > 1) {
        const d = pts.map(function (p, i) { return (i === 0 ? "M" : "L") + p.x.toFixed(1) + "," + p.y.toFixed(1); }).join(" ");
        el("path", {
          d: d, fill: "none", stroke: s.color, "stroke-width": "2.6", "stroke-linecap": "round", "stroke-linejoin": "round",
        }, svg);
      }
      pts.forEach(function (p, idx) {
        const dot = el("circle", {
          cx: p.x, cy: p.y, r: "4.2", fill: "#ffffff", stroke: s.color, "stroke-width": "2.4", style: "cursor:pointer",
        }, svg);
        dot.addEventListener("mouseenter", function (e) {
          dot.setAttribute("r", "6");
          showTip(
            e,
            "<strong>" + global.BEL.esc(labels[idx]) + "</strong>" +
            global.BEL.esc(s.name) + ": <b>" + global.BEL.fmtNum(p.v) + "</b>"
          );
        });
        dot.addEventListener("mousemove", positionTip);
        dot.addEventListener("mouseleave", function () {
          dot.setAttribute("r", "4.2");
          hideTip();
        });
      });
    });

    // Hover columns for multi-series comparison
    labels.forEach(function (lbl, idx) {
      const colW = labels.length === 1 ? plotW : plotW / (labels.length - 1);
      const x = xFor(idx) - colW / 2;
      const guide = el("line", {
        x1: xFor(idx), y1: pad.top, x2: xFor(idx), y2: pad.top + plotH,
        stroke: "#94a3b8", "stroke-width": "1", "stroke-dasharray": "3,3", opacity: "0",
      }, svg);
      const hit = el("rect", {
        x: Math.max(pad.left, x), y: pad.top, width: Math.max(16, Math.min(colW, width - pad.right - Math.max(pad.left, x))),
        height: plotH, fill: "transparent", style: "cursor:crosshair",
      }, svg);
      hit.addEventListener("mouseenter", function (e) {
        guide.setAttribute("opacity", "0.7");
        const lines = series.map(function (s) {
          const val = Number((s.values && s.values[idx]) || 0);
          return '<div style="display:flex;justify-content:space-between;gap:14px;">' +
            '<span><span style="display:inline-block;width:8px;height:8px;border-radius:2px;background:' + s.color + ';margin-right:6px;"></span>' +
            global.BEL.esc(s.name) + '</span><b>' + global.BEL.fmtNum(val) + "</b></div>";
        }).join("");
        showTip(e, "<strong>" + global.BEL.esc(lbl) + "</strong>" + lines);
      });
      hit.addEventListener("mousemove", positionTip);
      hit.addEventListener("mouseleave", function () {
        guide.setAttribute("opacity", "0");
        hideTip();
      });
    });

    appendLegend(container, series.map(function (s) {
      return { label: s.name, color: s.color };
    }));
  }

  /* ------------------------------------------------------------------------
     Donut Chart
     opts: { segments: [{ label, value, color }], centerValue, centerLabel, size }
     ------------------------------------------------------------------------ */
  function renderDonutChart(containerId, opts) {
    const container = document.getElementById(containerId);
    if (!container) return;
    const segments = (opts.segments || []).filter(function (s) { return Number(s.value) > 0; });
    const total = segments.reduce(function (sum, s) { return sum + Number(s.value); }, 0);

    container.innerHTML = "";
    if (total <= 0) {
      renderEmpty(container, "No records yet for this chart.");
      return;
    }

    const size = opts.size || 190;
    const cx = size / 2;
    const cy = size / 2;
    const r = size * 0.36;
    const strokeW = size * 0.145;
    const circumference = 2 * Math.PI * r;

    const wrap = document.createElement("div");
    wrap.style.display = "flex";
    wrap.style.flexDirection = "column";
    wrap.style.alignItems = "center";
    wrap.style.justifyContent = "center";
    container.appendChild(wrap);

    const svg = el("svg", {
      viewBox: "0 0 " + size + " " + size,
      style: "width:" + size + "px;height:" + size + "px;margin:0 auto;",
      role: "img",
    }, wrap);

    // Track ring
    el("circle", {
      cx: cx, cy: cy, r: r, fill: "none", stroke: "#f1f5f9", "stroke-width": strokeW,
    }, svg);

    let offset = 0;
    segments.forEach(function (s) {
      const val = Number(s.value);
      const pct = val / total;
      const dash = pct * circumference;
      const seg = el("circle", {
        cx: cx, cy: cy, r: r,
        fill: "none",
        stroke: s.color,
        "stroke-width": strokeW,
        "stroke-dasharray": dash.toFixed(2) + " " + circumference.toFixed(2),
        "stroke-dashoffset": (-offset).toFixed(2),
        transform: "rotate(-90 " + cx + " " + cy + ")",
        style: "cursor:pointer;transition:stroke-width 0.15s ease",
      }, svg);
      offset += dash;

      seg.addEventListener("mouseenter", function (e) {
        seg.setAttribute("stroke-width", strokeW + 5);
        showTip(
          e,
          "<strong>" + global.BEL.esc(s.label) + "</strong>" +
          "Count: <b>" + global.BEL.fmtNum(val) + "</b> (" + (pct * 100).toFixed(1) + "%)"
        );
      });
      seg.addEventListener("mousemove", positionTip);
      seg.addEventListener("mouseleave", function () {
        seg.setAttribute("stroke-width", strokeW);
        hideTip();
      });
    });

    const centerVal = el("text", {
      x: cx, y: cy + 3, "text-anchor": "middle",
      fill: "#0f172a", "font-size": "24", "font-weight": "800",
    }, svg);
    centerVal.textContent = opts.centerValue !== undefined ? String(opts.centerValue) : global.BEL.fmtNum(total);

    const centerLbl = el("text", {
      x: cx, y: cy + 20, "text-anchor": "middle",
      fill: "#64748b", "font-size": "11", "font-weight": "600",
    }, svg);
    centerLbl.textContent = opts.centerLabel || "Total";

    appendLegend(wrap, (opts.segments || []).map(function (s) {
      return { label: s.label + " (" + global.BEL.fmtNum(s.value) + ")", color: s.color };
    }));
  }

  global.BELCharts = {
    renderGroupedBarChart: renderGroupedBarChart,
    renderMultiLineChart: renderMultiLineChart,
    renderDonutChart: renderDonutChart,
  };
})(window);
