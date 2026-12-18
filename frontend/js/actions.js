import { api, fmt, showError } from "./api.js";

let roiChart = null;
let currentNbaItems = [];

function renderRoiChart(res) {
  const ctx = document.getElementById("roiChart").getContext("2d");
  if (roiChart) roiChart.destroy();

  roiChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: [
        "Retained Value",
        "Cross-Sell Upside",
        "Total Impact",
        "Campaign Cost",
        "Net Impact",
      ],
      datasets: [
        {
          label: "USD ($)",
          data: [
            res.estimated_retained_value,
            res.estimated_cross_sell_value,
            res.total_estimated_impact,
            res.estimated_campaign_cost,
            res.net_impact,
          ],
          backgroundColor: [
            "#1d4ed8",
            "#d97706",
            "#0284c7",
            "#64748b",
            "#059669",
          ],
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (c) => ` ${fmt.currencyExact(c.parsed.y)}`,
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

async function runSimulation() {
  try {
    const payload = {
      risk_band: document.getElementById("simRiskBand").value,
      value_tier: document.getElementById("simValueTier").value,
      top_n: Number(document.getElementById("simTopN").value || 100),
      assumed_retention_lift:
        Number(document.getElementById("simLift").value || 15) / 100,
      cost_per_customer: Number(document.getElementById("simCost").value || 25),
    };

    const res = await api.simulateRoi(payload);
    document.getElementById("roiVar").textContent = fmt.currency(
      res.value_at_risk_targeted,
    );
    document.getElementById("roiCount").textContent =
      `${fmt.number(res.targeted_customers)} accounts targeted`;
    document.getElementById("roiRetained").textContent = fmt.currency(
      res.estimated_retained_value,
    );
    document.getElementById("roiCrossSell").textContent = fmt.currency(
      res.estimated_cross_sell_value,
    );
    document.getElementById("roiNet").textContent = fmt.currency(
      res.net_impact,
    );
    document.getElementById("roiMultiple").textContent =
      `ROI: ${res.roi_multiple}x · Cost ${fmt.currency(res.estimated_campaign_cost)}`;

    renderRoiChart(res);
  } catch (err) {
    showError(`Simulation failed: ${err.message}`);
  }
}

async function loadNbaQueue() {
  try {
    const data = await api.nbaRecommendations({
      risk_band: document.getElementById("nbaRiskFilter").value,
      value_tier: document.getElementById("nbaTierFilter").value,
      nba_product: document.getElementById("nbaProductFilter").value,
      top_n: document.getElementById("nbaTopN").value,
    });

    currentNbaItems = data.items || [];
    document.getElementById("nbaSummary").textContent =
      `Showing ${currentNbaItems.length} of ${fmt.number(data.total)} matching accounts · Queue NBA Value ${fmt.currency(data.total_expected_value)}`;

    const tbody = document.getElementById("nbaTableBody");
    tbody.innerHTML = currentNbaItems
      .map(
        (item, idx) => `
        <tr>
          <td class="num">${idx + 1}</td>
          <td><strong>${item.customer_id}</strong></td>
          <td>${fmt.riskBadge(item.risk_band)}</td>
          <td class="num">${fmt.pct(item.churn_probability)}</td>
          <td>${fmt.tierBadge(item.value_tier)}</td>
          <td class="num">${fmt.currency(item.value_at_risk)}</td>
          <td>${item.next_best_action}</td>
          <td class="num">${fmt.pct(item.nba_propensity)}</td>
          <td class="num">${fmt.currency(item.nba_expected_value)}</td>
          <td class="num"><strong>${fmt.currency(item.priority_score)}</strong></td>
        </tr>`,
      )
      .join("");
  } catch (err) {
    showError(`Failed to load RM action list: ${err.message}`);
  }
}

function exportCsv() {
  if (!currentNbaItems.length) return;
  const headers = [
    "rank",
    "customer_id",
    "risk_band",
    "churn_probability",
    "value_tier",
    "value_score",
    "value_at_risk",
    "nba_product",
    "next_best_action",
    "nba_propensity",
    "nba_expected_value",
    "priority_score",
  ];
  const escapeCell = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const rows = currentNbaItems.map((item, i) =>
    [
      i + 1,
      item.customer_id,
      item.risk_band,
      item.churn_probability,
      item.value_tier,
      item.value_score,
      item.value_at_risk,
      item.nba_product,
      item.next_best_action,
      item.nba_propensity,
      item.nba_expected_value,
      item.priority_score,
    ]
      .map(escapeCell)
      .join(","),
  );

  const csv = [headers.join(","), ...rows].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "customeriq_rm_actions.csv";
  a.click();
  URL.revokeObjectURL(url);
}

function bindEvents() {
  document.getElementById("roiForm").addEventListener("submit", (e) => {
    e.preventDefault();
    runSimulation();
  });

  ["nbaRiskFilter", "nbaTierFilter", "nbaProductFilter", "nbaTopN"].forEach(
    (id) => {
      document.getElementById(id).addEventListener("change", loadNbaQueue);
    },
  );

  document.getElementById("exportCsvBtn").addEventListener("click", exportCsv);
}

async function init() {
  try {
    bindEvents();
    const health = await api.health();
    document.getElementById("healthPill").innerHTML =
      `<span class="status-dot"></span> Model Ready · AUC ${Number(health.roc_auc || 0).toFixed(3)}`;

    await Promise.all([runSimulation(), loadNbaQueue()]);
  } catch (err) {
    showError(`Failed to initialize Actions & ROI page: ${err.message}`);
  }
}

init();