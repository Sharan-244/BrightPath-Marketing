/**
 * BrightPath Marketing - Progressive Enhancement Utilities
 * Accessible character counters, clipboard copy, help disclosures, and Chart.js rendering.
 */
(function () {
  "use strict";

  const prefersReducedMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // 1. Live character counter for Content Studio and textareas
  function initCharCounters() {
    const inputs = document.querySelectorAll("[data-char-counter]");
    inputs.forEach(function (input) {
      const targetId = input.getAttribute("data-char-counter");
      const counterEl = document.getElementById(targetId);
      if (!counterEl) return;

      const recommendedMax = parseInt(
        input.getAttribute("data-recommended-max") || "0",
        10
      );

      function updateCount() {
        const len = input.value.length;
        if (recommendedMax > 0) {
          counterEl.textContent =
            len + " characters (recommended up to " + recommendedMax + ")";
          counterEl.classList.toggle("text-warning", len > recommendedMax);
        } else {
          counterEl.textContent = len + " characters";
        }
      }

      input.addEventListener("input", updateCount);
      updateCount();
    });
  }

  // 2. Copy-to-clipboard with accessible live-region feedback
  function initCopyButtons() {
    const buttons = document.querySelectorAll("[data-copy-target]");
    buttons.forEach(function (btn) {
      btn.addEventListener("click", async function () {
        const targetSelector = btn.getAttribute("data-copy-target");
        const statusId = btn.getAttribute("data-copy-status");
        const target = document.querySelector(targetSelector);
        const statusEl = statusId ? document.getElementById(statusId) : null;

        if (!target) return;

        const text =
          "value" in target ? target.value : target.textContent || "";
        try {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(text);
          } else {
            const temp = document.createElement("textarea");
            temp.value = text;
            temp.setAttribute("readonly", "");
            temp.style.position = "absolute";
            temp.style.left = "-9999px";
            document.body.appendChild(temp);
            temp.select();
            document.execCommand("copy");
            document.body.removeChild(temp);
          }
          if (statusEl) {
            statusEl.textContent =
              "Copied to clipboard. Review details before publishing.";
          }
        } catch (err) {
          if (statusEl) {
            statusEl.textContent =
              "Unable to copy automatically. Please select the text and copy manually.";
          }
        }
      });
    });
  }

  // 3. Chart.js analytics rendering with accessible fallback table alongside
  function initCharts() {
    if (typeof window.Chart === "undefined") return;

    const dataScript = document.getElementById("analytics-chart-data");
    if (!dataScript) return;

    let payload;
    try {
      payload = JSON.parse(dataScript.textContent || "{}");
    } catch (e) {
      return;
    }

    const animationConfig = prefersReducedMotion ? false : { duration: 250 };

    // Time series chart (Clicks, Visits, Leads)
    const trendCanvas = document.getElementById("performanceTrendChart");
    if (trendCanvas && Array.isArray(payload.timeline_labels) && payload.timeline_labels.length > 0) {
      new window.Chart(trendCanvas.getContext("2d"), {
        type: "line",
        data: {
          labels: payload.timeline_labels,
          datasets: [
            {
              label: "Clicks",
              data: payload.timeline_clicks || [],
              borderColor: "#0f5c5c",
              backgroundColor: "rgba(15, 92, 92, 0.12)",
              tension: 0.2,
              fill: false,
            },
            {
              label: "Visits",
              data: payload.timeline_visits || [],
              borderColor: "#1e3a8a",
              backgroundColor: "rgba(30, 58, 138, 0.12)",
              tension: 0.2,
              fill: false,
            },
            {
              label: "Leads",
              data: payload.timeline_leads || [],
              borderColor: "#9a4d09",
              backgroundColor: "rgba(154, 77, 9, 0.12)",
              tension: 0.2,
              fill: false,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: animationConfig,
          plugins: {
            legend: { position: "bottom" },
          },
          scales: {
            y: {
              beginAtZero: true,
              ticks: { precision: 0 },
            },
          },
        },
      });
    }

    // Channel breakdown chart
    const channelCanvas = document.getElementById("channelBreakdownChart");
    if (channelCanvas && Array.isArray(payload.channel_labels) && payload.channel_labels.length > 0) {
      new window.Chart(channelCanvas.getContext("2d"), {
        type: "bar",
        data: {
          labels: payload.channel_labels,
          datasets: [
            {
              label: "Recorded Clicks",
              data: payload.channel_clicks || [],
              backgroundColor: "#0f5c5c",
            },
            {
              label: "Recorded Leads",
              data: payload.channel_leads || [],
              backgroundColor: "#9a4d09",
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: animationConfig,
          plugins: {
            legend: { position: "bottom" },
          },
          scales: {
            y: {
              beginAtZero: true,
              ticks: { precision: 0 },
            },
          },
        },
      });
    }
  }

  // 4. Bootstrap popovers/tooltips for metric definitions
  function initPopovers() {
    if (!window.bootstrap || !window.bootstrap.Popover) return;
    const triggers = document.querySelectorAll('[data-bs-toggle="popover"]');
    triggers.forEach(function (el) {
      new window.bootstrap.Popover(el, { trigger: "click focus" });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initCharCounters();
    initCopyButtons();
    initCharts();
    initPopovers();
  });
})();
