// Chart.js wrappers styled to the design system. One series, one axis, recessive grid.
import { reducedMotion } from "../motion.js";

const INK = { text: "#959cb3", grid: "rgba(255,255,255,0.06)", line: "#9584ff", surface: "#151824", fg: "#eceef6" };

/**
 * Readiness trend line.
 * @param {HTMLCanvasElement} canvas
 * @param {{date: string, time: string, score: number}[]} points
 */
export function trendChart(canvas, points) {
  if (!canvas || !window.Chart || points.length < 2) return null;
  const context = canvas.getContext("2d");
  const fill = context.createLinearGradient(0, 0, 0, canvas.parentElement.clientHeight || 240);
  fill.addColorStop(0, "rgba(116,98,255,0.28)");
  fill.addColorStop(1, "rgba(116,98,255,0)");

  return new window.Chart(context, {
    type: "line",
    data: {
      labels: points.map((p) => p.date),
      datasets: [{
        label: "Readiness score",
        data: points.map((p) => p.score),
        borderColor: INK.line,
        borderWidth: 2,
        backgroundColor: fill,
        fill: true,
        tension: 0.3,
        pointRadius: points.length > 14 ? 0 : 4,
        pointHoverRadius: 6,
        pointBackgroundColor: INK.line,
        pointBorderColor: "#10121a",
        pointBorderWidth: 2,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: reducedMotion.matches ? false : { duration: 900, easing: "easeOutQuart" },
      interaction: { mode: "index", intersect: false },
      scales: {
        x: {
          grid: { display: false },
          border: { color: INK.grid },
          ticks: { color: INK.text, font: { family: "Inter", size: 11 }, maxRotation: 0, autoSkipPadding: 16 },
        },
        y: {
          min: 0,
          max: 100,
          border: { display: false },
          grid: { color: INK.grid },
          ticks: { color: INK.text, font: { family: "Inter", size: 11 }, stepSize: 25 },
        },
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: INK.surface,
          borderColor: "rgba(255,255,255,0.1)",
          borderWidth: 1,
          titleColor: INK.text,
          bodyColor: INK.fg,
          titleFont: { family: "Inter", size: 11, weight: "500" },
          bodyFont: { family: "Inter", size: 13, weight: "600" },
          padding: 10,
          displayColors: false,
          callbacks: {
            title: (items) => points[items[0].dataIndex].time,
            label: (item) => `Readiness ${item.parsed.y.toFixed(1)} / 100`,
          },
        },
      },
    },
  });
}

/** Read the JSON island a page embeds for its chart. */
export function readJSON(id, fallback = null) {
  try {
    return JSON.parse(document.getElementById(id).textContent);
  } catch {
    return fallback;
  }
}
