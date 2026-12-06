/* Chart.js helpers: one accent green, neutral greys for secondary series. */
window.LmprCharts = (function () {
  const GREEN = "#15803d";
  const GREEN_SOFT = "rgba(21, 128, 61, 0.12)";
  const GREEN_MID = "rgba(21, 128, 61, 0.55)";
  const GREY = "#9aa59d";
  const GRID = "rgba(23, 32, 26, 0.07)";
  const TEXT = "#5a665d";
  const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const taka = (v) => "৳" + Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 });

  if (window.Chart) {
    Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
    Chart.defaults.font.size = 12;
    Chart.defaults.color = TEXT;
    if (reduced) Chart.defaults.animation = false;
  }

  const scales = (yMoney) => ({
    x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkipPadding: 16 } },
    y: { grid: { color: GRID }, border: { display: false }, ticks: yMoney ? { callback: taka } : { precision: 0 }, beginAtZero: !yMoney },
  });

  function priceLine(id, data) {
    const el = document.getElementById(id);
    if (!el || !data) return;
    new Chart(el, {
      type: "line",
      data: {
        labels: data.labels,
        datasets: [
          { label: "Average", data: data.avg, borderColor: GREEN, backgroundColor: GREEN_SOFT, fill: true, tension: 0.3, pointRadius: 3, borderWidth: 2 },
          { label: "Lowest", data: data.low, borderColor: GREY, borderDash: [4, 4], pointRadius: 0, borderWidth: 1.5, fill: false, tension: 0.3 },
          { label: "Highest", data: data.high, borderColor: "#c7cec9", borderDash: [2, 3], pointRadius: 0, borderWidth: 1.5, fill: false, tension: 0.3 },
        ],
      },
      options: {
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: { legend: { position: "bottom", labels: { boxWidth: 12, boxHeight: 2 } },
          tooltip: { callbacks: { label: (c) => c.dataset.label + ": " + taka(c.parsed.y) } } },
        scales: scales(true),
      },
    });
  }

  function marketBars(id, data) {
    const el = document.getElementById(id);
    if (!el || !data) return;
    const colors = data.avg.map((_, i) => (i === 0 ? GREEN : GREEN_MID));
    new Chart(el, {
      type: "bar",
      data: { labels: data.labels, datasets: [{ label: "Average price", data: data.avg, backgroundColor: colors, borderRadius: 4, maxBarThickness: 40 }] },
      options: {
        maintainAspectRatio: false,
        indexAxis: data.labels.length > 6 ? "y" : "x",
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => taka(c.parsed[c.chart.options.indexAxis === "y" ? "x" : "y"]) } } },
        scales: data.labels.length > 6
          ? { x: { grid: { color: GRID }, border: { display: false }, ticks: { callback: taka } }, y: { grid: { display: false } } }
          : scales(true),
      },
    });
  }

  function countLine(id, data, label) {
    const el = document.getElementById(id);
    if (!el || !data) return;
    new Chart(el, {
      type: "line",
      data: { labels: data.labels, datasets: [{ label: label || "Reports", data: data.values, borderColor: GREEN, backgroundColor: GREEN_SOFT, fill: true, tension: 0.3, pointRadius: 2, borderWidth: 2 }] },
      options: { maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: scales(false) },
    });
  }

  function countBars(id, data, label) {
    const el = document.getElementById(id);
    if (!el || !data) return;
    new Chart(el, {
      type: "bar",
      data: { labels: data.labels, datasets: [{ label: label || "Count", data: data.values, backgroundColor: data.colors || GREEN_MID, borderRadius: 4, maxBarThickness: 36 }] },
      options: { maintainAspectRatio: false, plugins: { legend: { display: false } },
        scales: Object.assign(scales(false), { x: { grid: { display: false }, ticks: { autoSkip: false, maxRotation: 0, font: { size: 11 } } } }) },
    });
  }

  return { priceLine, marketBars, countLine, countBars };
})();
