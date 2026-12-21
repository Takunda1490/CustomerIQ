import { api, fmt, showError } from "./api.js";
import { DataManager } from "./dataManager.js";

let riskChartInstance = null;
let tierChartInstance = null;

function renderKpis(summary, valueData) {
  document.getElementById("kpiTotalCustomers").textContent = fmt.number(
    summary.total_customers,
  );
  document.getElementById("kpiPortfolioValue").textContent =
    `Portfolio CLV: ${fmt.currency(valueData.total_portfolio_value)}`;

  document.getElementById("kpiTotalVar").textContent = fmt.currency(
    summary.total_value_at_risk,
  );
  document.getElementById("kpiHighRiskVar").textContent =
    `${fmt.currency(summary.high_risk_value_at_risk)} in High-risk band`;

  document.getElementById("kpiHighRisk").textContent = fmt.number(
    summary.high_risk_count,
  );
  document.getElementById("kpiAvgChurn").textContent =
    `Avg churn prob: ${fmt.pct(summary.avg_churn_probability)}`;

  document.getElementById("kpiHvChurn").textContent = fmt.pct(
    summary.high_value_churn_rate,
  );
}

function renderRiskChart(breakdown) {
  const ctx = document.getElementById("riskChart").getContext("2d");
  if (riskChartInstance) riskChartInstance.destroy();

  riskChartInstance = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: breakdown.map((b) => `${b.risk_band} Risk (${b.customer_count})`),
      datasets: [
        {
          data: breakdown.map((b) => b.total_value_at_risk),
          backgroundColor: ["#dc2626", "#d97706", "#059669"],
          borderWidth: 2,
          borderColor: "#ffffff",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "66%",
      plugins: {
        legend: { position: "bottom", labels: { boxWidth: 12, padding: 14 } },
        tooltip: {
          callbacks: {
            label: (c) => ` VaR: ${fmt.currency(c.parsed)}`,
          },
        },
      },
    },
  });
}

function renderTierChart(segments) {
  const ctx = document.getElementById("tierChart").getContext("2d");
  if (tierChartInstance) tierChartInstance.destroy();

  tierChartInstance = new Chart(ctx, {
    type: "bar",
    data: {
      labels: segments.map((s) => s.tier),
      datasets: [
        {
          label: "Total CLV",
          data: segments.map((s) => s.total_value),
          backgroundColor: "#1d4ed8",
          borderRadius: 6,
        },
        {
          label: "Value-at-Risk",
          data: segments.map((s) => s.total_value_at_risk),
          backgroundColor: "#dc2626",
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position: "bottom", labels: { boxWidth: 12, padding: 14 } },
        tooltip: {
          callbacks: {
            label: (c) => ` ${c.dataset.label}: ${fmt.currency(c.parsed.y)}`,
          },
        },
      },
      scales: {
        x: { grid: { display: false } },
        y: {
          grid: { color: "#eef2f7" },
          ticks: { callback: (v) => fmt.currency(v) },
        },
      },
    },
  });
}

function renderInsights(insights) {
  const container = document.getElementById("insightsList");
  container.innerHTML = insights
    .map(
      (ins) => `
      <div class="insight-item ${ins.severity}">
        <div class="insight-head">
          <div class="insight-title">${ins.title}</div>
          <span class="badge badge-${ins.severity}">${ins.severity.toUpperCase()}</span>
        </div>
        <div class="insight-detail">${ins.detail}</div>
        <div class="insight-action">Recommended: ${ins.recommended_action}</div>
      </div>`,
    )
    .join("");
}

function renderTierTable(segments) {
  const tbody = document.getElementById("tierTableBody");
  tbody.innerHTML = segments
    .map(
      (s) => `
      <tr>
        <td>${fmt.tierBadge(s.tier)}</td>
        <td class="num">${fmt.number(s.customer_count)}</td>
        <td class="num">${fmt.currency(s.avg_value_score)}</td>
        <td class="num">${fmt.currency(s.total_value_at_risk)}</td>
      </tr>`,
    )
    .join("");
}

async function init() {
  try {
    const [health, summary, valueData, insightData] = await Promise.all([
      api.health(),
      api.churnSummary(),
      api.valueSegments(),
      api.insights(),
    ]);

    const pill = document.getElementById("healthPill");
    pill.innerHTML = `<span class="status-dot"></span> Model Ready · AUC ${Number(health.roc_auc || 0).toFixed(3)}`;

    renderKpis(summary, valueData);
    renderRiskChart(summary.risk_band_breakdown);
    renderTierChart(valueData.segments);
    renderInsights(insightData.insights || []);
    renderTierTable(valueData.segments);

    // --- Data Management (Generate / Import) ---
    const dataMgr = new DataManager({
      onSuccess: () => {
        // Auto-reload so charts/KPIs reflect the new data
        window.location.reload();
      },
    });

    document.getElementById("dataBtn").addEventListener("click", () => dataMgr.open());
  } catch (err) {
    showError(`Failed to load Executive Dashboard: ${err.message}`);
  }
}

init();