import { api, fmt, showError } from "./api.js";

let shapGlobalChart = null;
let calibrationChart = null;
let customerShapChart = null;

const state = {
  page: 1,
  pageSize: 12,
  selectedId: null,
};

function renderModelMetrics(metrics) {
  document.getElementById("kpiRocAuc").textContent = Number(
    metrics.roc_auc || 0,
  ).toFixed(4);
  document.getElementById("kpiPrAuc").textContent = Number(
    metrics.pr_auc || 0,
  ).toFixed(4);
  document.getElementById("kpiBrier").textContent = Number(
    metrics.brier_score || 0,
  ).toFixed(4);
  document.getElementById("kpiP10").textContent = fmt.pct(
    metrics.precision_at_k?.top_10_pct || 0,
  );

  const split = metrics.split_info || {};
  document.getElementById("kpiSplitDates").textContent =
    `Train ${split.train_cutoff || "—"} · Test ${split.test_cutoff || "—"}`;
  document.getElementById("kpiTestChurnRate").textContent =
    `Test churn rate: ${fmt.pct(split.test_churn_rate || 0)}`;
  document.getElementById("kpiProxyLabel").textContent =
    split.proxy_label || "90-day inactivity proxy";
}

function renderGlobalShapChart(importance) {
  const top10 = (importance || []).slice(0, 10).reverse();
  const ctx = document.getElementById("shapGlobalChart").getContext("2d");
  if (shapGlobalChart) shapGlobalChart.destroy();

  shapGlobalChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: top10.map((d) => d.feature),
      datasets: [
        {
          label: "Mean |SHAP|",
          data: top10.map((d) => d.mean_abs_shap),
          backgroundColor: "#1d4ed8",
          borderRadius: 5,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: "#eef2f7" } },
        y: { grid: { display: false } },
      },
    },
  });
}

function renderCalibrationChart(curve) {
  const pts = curve || [];
  const ctx = document.getElementById("calibrationChart").getContext("2d");
  if (calibrationChart) calibrationChart.destroy();

  calibrationChart = new Chart(ctx, {
    type: "line",
    data: {
      datasets: [
        {
          label: "Calibrated XGBoost",
          data: pts.map((p) => ({
            x: p.mean_predicted,
            y: p.fraction_positive,
          })),
          borderColor: "#1d4ed8",
          backgroundColor: "#1d4ed8",
          tension: 0.25,
          pointRadius: 4,
        },
        {
          label: "Perfect Calibration",
          data: [
            { x: 0, y: 0 },
            { x: 1, y: 1 },
          ],
          borderColor: "#94a3b8",
          borderDash: [5, 5],
          pointRadius: 0,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { position: "bottom" } },
      scales: {
        x: {
          type: "linear",
          min: 0,
          max: 1,
          title: { display: true, text: "Mean Predicted Probability" },
          grid: { color: "#eef2f7" },
        },
        y: {
          min: 0,
          max: 1,
          title: { display: true, text: "Observed Churn Rate" },
          grid: { color: "#eef2f7" },
        },
      },
    },
  });
}

function renderCustomerShap(reasons) {
  const ordered = [...(reasons || [])].reverse();
  const ctx = document.getElementById("customerShapChart").getContext("2d");
  if (customerShapChart) customerShapChart.destroy();

  customerShapChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: ordered.map((r) => r.feature),
      datasets: [
        {
          label: "SHAP Impact",
          data: ordered.map((r) => r.impact),
          backgroundColor: ordered.map((r) =>
            r.impact >= 0 ? "#dc2626" : "#059669",
          ),
          borderRadius: 4,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: "#eef2f7" } },
        y: { grid: { display: false } },
      },
    },
  });
}

async function loadCustomerDetail(customerId) {
  try {
    state.selectedId = customerId;
    document.querySelectorAll("#customersTableBody tr").forEach((tr) => {
      tr.classList.toggle("selected", tr.dataset.id === customerId);
    });

    const d = await api.customerDetail(customerId);
    document.getElementById("detailTitle").textContent = d.customer_id;
    document.getElementById("detailSubtitle").textContent =
      `Propensity ${fmt.pct(d.nba_propensity)} · Est. NBA Value ${fmt.currencyExact(d.nba_expected_value)}`;
    document.getElementById("detailBadges").innerHTML =
      `${fmt.riskBadge(d.risk_band)} ${fmt.tierBadge(d.value_tier)}`;

    document.getElementById("dChurnProb").textContent = fmt.pct(
      d.churn_probability,
    );
    document.getElementById("dVar").textContent = fmt.currencyExact(
      d.value_at_risk,
    );
    document.getElementById("dClv").textContent = fmt.currencyExact(
      d.value_score,
    );
    document.getElementById("dNba").textContent = d.next_best_action;

    renderCustomerShap(d.top_reasons);

    const keyFields = [
      ["Recency (days)", d.features.recency_days],
      ["90d Transactions", d.features.txn_count_90d],
      ["Freq Ratio (90d)", d.features.freq_ratio_90d],
      ["90d Spend", fmt.currencyExact(d.features.spend_90d || 0)],
      ["Support Tickets", d.features.support_tickets],
      ["Tenure (months)", d.features.tenure_months],
    ];
document.getElementById("detailFeaturesGrid").innerHTML = keyFields
      .map(
        ([label, val]) =>
          `<div class="metric-kv"><span>${label}</span><strong>${val ?? "—"}</strong></div>`,
      )
      .join("");

    updateWhatIfStatus("Enter overrides to re-score this account live.", false);
  } catch (err) {
    showError(`Failed to load customer ${customerId}: ${err.message}`);
  }
}

function renderWhatIfResult(d) {
  document.getElementById("dChurnProb").textContent = fmt.pct(
    d.churn_probability,
  );
  document.getElementById("dVar").textContent = fmt.currencyExact(
    d.value_at_risk,
  );
  document.getElementById("dClv").textContent = fmt.currencyExact(
    d.value_score,
  );
  document.getElementById("dNba").textContent = d.next_best_action;
  document.getElementById("detailBadges").innerHTML =
    `${fmt.riskBadge(d.risk_band)} ${fmt.tierBadge(d.value_tier)} <span class="badge badge-info">LIVE</span>`;

  renderCustomerShap(d.top_reasons);

  const keyFields = [
    ["Recency (days)", d.features.recency_days],
    ["90d Transactions", d.features.txn_count_90d],
    ["Freq Ratio (90d)", d.features.freq_ratio_90d],
    ["90d Spend", fmt.currencyExact(d.features.spend_90d || 0)],
    ["Support Tickets", d.features.support_tickets],
    ["Tenure (months)", d.features.tenure_months],
  ];
  document.getElementById("detailFeaturesGrid").innerHTML = keyFields
    .map(
      ([label, val]) =>
        `<div class="metric-kv"><span>${label}</span><strong>${val ?? "—"}</strong></div>`,
    )
    .join("");
}

function updateWhatIfStatus(text, tagVisible = false) {
  const status = document.getElementById("wiStatus");
  if (status) status.textContent = text;
  const tag = document.getElementById("liveScoreTag");
  if (tag) tag.style.display = tagVisible ? "inline-block" : "none";
}

  async function scoreWhatIf() {
  if (!state.selectedId) {
    updateWhatIfStatus("Select a customer from the table first.");
    return;
  }
  const id = state.selectedId;
  const payload = {};
    const num = (el) => {
      const v = document.getElementById(el).value;
      return v === "" || v === null ? null : Number(v);
    };

    const recency = num("wiRecency");
    const txns = num("wiTxn90d");
    const spend = num("wiSpend90d");
    const tickets = num("wiTickets");

    if (recency !== null) payload.recency_days = recency;
    if (txns !== null) payload.txn_count_90d = txns;
    if (spend !== null) payload.spend_90d = spend;
    if (tickets !== null) payload.support_tickets = tickets;

    if (Object.keys(payload).length === 0) {
      updateWhatIfStatus("Enter at least one value to re-score.");
      return;
    }

    try {
      updateWhatIfStatus("Scoring…", false);
      const d = await api.scoreCustomerLive(id, payload);
      await renderWhatIfResult(d);
      updateWhatIfStatus(
        `Scored ${id} live with ${d.applied_overrides ? Object.keys(d.applied_overrides).length : 0} override(s).`,
        true,
      );
    } catch (err) {
      updateWhatIfStatus(`Score failed: ${err.message}`, false);
    }
  }

async function bindWhatIf() {
  const form = document.getElementById("whatIfForm");
  if (!form) return;
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    scoreWhatIf();
  });

  const reset = document.getElementById("wiResetBtn");
  if (reset) {
    reset.addEventListener("click", () => {
      ["wiRecency", "wiTxn90d", "wiSpend90d", "wiTickets"].forEach((id) => {
        document.getElementById(id).value = "";
      });
      updateWhatIfStatus("Reset. Ready to re-score.", false);
    });
  }
}

async function loadCustomersTable() {
  try {
    const data = await api.customers({
      search: document.getElementById("searchInput").value.trim(),
      risk_band: document.getElementById("riskFilter").value,
      value_tier: document.getElementById("tierFilter").value,
      sort_by: document.getElementById("sortSelect").value,
      page: state.page,
      page_size: state.pageSize,
    });

    const tbody = document.getElementById("customersTableBody");
    tbody.innerHTML = data.items
      .map(
        (c) => `
        <tr class="clickable ${c.customer_id === state.selectedId ? "selected" : ""}" data-id="${c.customer_id}">
          <td><strong>${c.customer_id}</strong></td>
          <td>${fmt.riskBadge(c.risk_band)}</td>
          <td class="num">${fmt.pct(c.churn_probability)}</td>
          <td>${fmt.tierBadge(c.value_tier)}</td>
          <td class="num">${fmt.currency(c.value_at_risk)}</td>
        </tr>`,
      )
      .join("");

    tbody.querySelectorAll("tr").forEach((tr) => {
      tr.addEventListener("click", () => loadCustomerDetail(tr.dataset.id));
    });

    const totalPages = Math.max(1, Math.ceil(data.total / state.pageSize));
    document.getElementById("paginationInfo").textContent =
      `Page ${data.page} of ${totalPages} (${fmt.number(data.total)} accounts)`;
    document.getElementById("prevPageBtn").disabled = state.page <= 1;
    document.getElementById("nextPageBtn").disabled = state.page >= totalPages;

    if (!state.selectedId && data.items.length > 0) {
      await loadCustomerDetail(data.items[0].customer_id);
    }
  } catch (err) {
    showError(`Failed to load customers: ${err.message}`);
  }
}

function bindEvents() {
  let debounceTimer = null;
  document.getElementById("searchInput").addEventListener("input", () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      state.page = 1;
      loadCustomersTable();
    }, 220);
  });

  ["riskFilter", "tierFilter", "sortSelect"].forEach((id) => {
    document.getElementById(id).addEventListener("change", () => {
      state.page = 1;
      loadCustomersTable();
    });
  });

  bindWhatIf();

  document.getElementById("prevPageBtn").addEventListener("click", () => {
    if (state.page > 1) {
      state.page -= 1;
      loadCustomersTable();
    }
  });

  document.getElementById("nextPageBtn").addEventListener("click", () => {
    state.page += 1;
    loadCustomersTable();
  });
}

async function init() {
  try {
    bindEvents();
    const [health, summary] = await Promise.all([
      api.health(),
      api.churnSummary(),
    ]);

    document.getElementById("healthPill").innerHTML =
      `<span class="status-dot"></span> Model Ready · AUC ${Number(health.roc_auc || 0).toFixed(3)}`;

    const metrics = summary.model_metrics || {};
    renderModelMetrics(metrics);
    renderGlobalShapChart(metrics.global_feature_importance);
    renderCalibrationChart(metrics.calibration_curve);

    await loadCustomersTable();
  } catch (err) {
    showError(`Failed to load Analyst Dashboard: ${err.message}`);
  }
}

init();
