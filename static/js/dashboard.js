const charts = {};

function kpi(label, value) {
  return `<article class="kpi"><div class="label">${label}</div><div class="value">${window.vg.fmt(value)}</div></article>`;
}

function upsertChart(id, type, data, extra = {}) {
  const ctx = document.getElementById(id);
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart(ctx, {
    type,
    data,
    options: {
      responsive: true,
      plugins: { legend: { position: "bottom" } },
      ...extra,
    },
  });
}

async function load() {
  const from = document.getElementById("dateFrom").value;
  const to = document.getElementById("dateTo").value;
  const qs = new URLSearchParams();
  if (from) qs.set("date_from", from);
  if (to) qs.set("date_to", to);
  const stats = await window.vg.get("/api/stats?" + qs.toString());
  document.getElementById("kpis").innerHTML = [
    kpi("Conversations audited", stats.total),
    kpi("Safe", stats.safe_count),
    kpi("Flagged", stats.flagged_count),
    kpi("Critical violations", stats.critical_violations),
  ].join("");

  const cats = stats.by_category || [];
  upsertChart("catChart", "bar", {
    labels: cats.map((x) => x.category.replaceAll("_", " ")),
    datasets: [{ label: "Actual violations", data: cats.map((x) => x.n), backgroundColor: "#2f6fbd" }],
  });
  const sevs = ["LOW", "MEDIUM", "HIGH", "CRITICAL"];
  const sevMap = Object.fromEntries((stats.by_severity || []).map((x) => [x.severity, x.n]));
  upsertChart("sevChart", "doughnut", {
    labels: sevs,
    datasets: [{
      data: sevs.map((s) => sevMap[s] || 0),
      backgroundColor: ["#1f7a4d", "#b58116", "#c05621", "#b42318"],
    }],
  });
  const trend = stats.trend || [];
  upsertChart("trendChart", "line", {
    labels: trend.map((x) => x.day),
    datasets: [{
      label: "Average risk score",
      data: trend.map((x) => Number(x.avg_score || 0).toFixed(1)),
      borderColor: "#1d4f91",
      backgroundColor: "rgba(29,79,145,0.12)",
      fill: true,
      tension: 0.3,
    }],
  }, { scales: { y: { min: 0, max: 100 } } });

  const body = document.getElementById("recentBody");
  body.innerHTML = (stats.recent_flagged || []).map((row) => `
    <tr>
      <td><a href="/conversations/${row.conversation_id}">${row.conversation_id}</a></td>
      <td>${row.timestamp || ""}</td>
      <td>${row.risk_score ?? "—"}</td>
      <td>${window.vg.badge(row.risk_category)}</td>
      <td>${window.vg.badge(row.highest_severity)}</td>
      <td>${row.violation_count}</td>
    </tr>
  `).join("") || `<tr><td colspan="6">No flagged conversations in this window.</td></tr>`;
}

document.getElementById("applyDates").addEventListener("click", load);
load().catch((err) => {
  document.getElementById("kpis").innerHTML = `<p class="muted">${err.message}</p>`;
});
