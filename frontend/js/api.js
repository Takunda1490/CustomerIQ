const API_BASE = "/api";

function cleanParams(params = {}) {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== null && v !== undefined && v !== "") {
      sp.set(k, String(v));
    }
  });
  return sp.toString();
}

async function getJSON(path) {
  const res = await fetch(API_BASE + path);
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`API ${res.status}: ${errText}`);
  }
  return res.json();
}

async function postJSON(path, payload) {
  const res = await fetch(API_BASE + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`API ${res.status}: ${errText}`);
  }
  return res.json();
}

export const api = {
  health: () => getJSON("/health"),
  churnSummary: () => getJSON("/churn/summary"),
  churnScores: (params = {}) => getJSON(`/churn/scores?${cleanParams(params)}`),
  valueSegments: () => getJSON("/value/segments"),
  customers: (params = {}) => getJSON(`/customers?${cleanParams(params)}`),
    customerDetail: (id) => getJSON(`/customers/${encodeURIComponent(id)}`),
  scoreCustomerLive: (id, payload = {}) =>
    postJSON(`/customers/${encodeURIComponent(id)}/score`, payload),
  nbaRecommendations: (params = {}) =>
    getJSON(`/nba/recommendations?${cleanParams(params)}`),
  insights: () => getJSON("/insights"),
  simulateRoi: (payload) => postJSON("/roi/simulate", payload),
};

export const fmt = {
  currency: (val) =>
    new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      maximumFractionDigits: 0,
    }).format(Number(val || 0)),
  currencyExact: (val) =>
    new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(Number(val || 0)),
  pct: (val, digits = 1) => `${(Number(val || 0) * 100).toFixed(digits)}%`,
  number: (val) => new Intl.NumberFormat("en-US").format(Number(val || 0)),
  riskBadge: (band) =>
    `<span class="badge badge-${String(band).toLowerCase()}">${band}</span>`,
  tierBadge: (tier) =>
    `<span class="badge badge-${String(tier).toLowerCase()}">${tier}</span>`,
};

export function showError(msg) {
  const el = document.getElementById("errorBanner");
  if (!el) return;
  el.textContent = msg;
  el.style.display = "block";
}
