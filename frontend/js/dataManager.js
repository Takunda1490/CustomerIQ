/**
 * DataManager — shared modal for regenerating or importing data.
 *
 * Works on any page. Builds its own modal HTML, talks to the existing
 * backend admin endpoints, and invokes an optional onSuccess callback so
 * the host page can refresh its charts/KPIs after data changes.
 */
const API_BASE = "/api";

export class DataManager {
  constructor({ onSuccess } = {}) {
    this.onSuccess = onSuccess;
    this.modal = null;
    this.dropzone = null;
    this.fileInput = null;
    this.processing = null;
    this.result = null;
    this.statusText = null;
    this.lastRefreshed = null;
    this.isProcessing = false;

    this.init();
  }

  init() {
    this.createModal();
    this.bindEvents();
  }

  createModal() {
    const html = `
      <div class="data-manager-modal" id="dataManagerModal" style="display:none;">
        <div class="data-manager-backdrop"></div>
        <div class="data-manager-dialog">
          <div class="data-manager-header">
            <h2>Data Management</h2>
            <button class="data-manager-close" aria-label="Close">&times;</button>
          </div>
          <div class="data-manager-body">
            <div class="data-manager-section">
              <h3>Generate New Data</h3>
              <p>Replace all data with fresh synthetic transactions and retrain the churn, value and NBA models.</p>
              <button class="btn data-btn-generate" type="button">Generate New Data</button>
            </div>

            <div class="data-manager-section">
              <h3>Import CSV File</h3>
              <p>Upload a transactions CSV to replace current data and retrain models. Required columns: <code>customer_id</code>, <code>transaction_date</code>, <code>amount</code>.</p>
              <div class="data-manager-dropzone" id="dataManagerDropzone">
                <p class="dropzone-hint">Drag &amp; drop a CSV file here</p>
                <p class="dropzone-or">or</p>
                <button class="btn btn-secondary data-btn-browse" type="button">Choose file</button>
                <input type="file" id="dataManagerFileInput" accept=".csv" style="display:none;" />
              </div>
            </div>

            <div class="data-manager-processing" id="dataManagerProcessing" style="display:none;">
              <div class="spinner" aria-hidden="true"></div>
              <p id="dataManagerStatus">Processing&hellip; This may take a moment while models retrain.</p>
            </div>

            <div class="data-manager-result" id="dataManagerResult" style="display:none;"></div>

            <div class="data-manager-last-refreshed">
              <span>Last refreshed:</span>
              <span id="dataManagerLastRefreshed">—</span>
            </div>
          </div>
          <div class="data-manager-footer">
            <button class="btn btn-secondary data-manager-close-btn" type="button">Close</button>
          </div>
        </div>
      </div>
    `;
    document.body.insertAdjacentHTML("beforeend", html);

    this.modal = document.getElementById("dataManagerModal");
    this.dropzone = document.getElementById("dataManagerDropzone");
    this.fileInput = document.getElementById("dataManagerFileInput");
    this.processing = document.getElementById("dataManagerProcessing");
    this.result = document.getElementById("dataManagerResult");
    this.statusText = document.getElementById("dataManagerStatus");
    this.lastRefreshed = document.getElementById("dataManagerLastRefreshed");
  }

  bindEvents() {
    this.modal.querySelectorAll(".data-manager-close, .data-manager-close-btn").forEach((btn) => {
      btn.addEventListener("click", () => this.close());
    });

    this.modal.querySelector(".data-manager-backdrop").addEventListener("click", () => this.close());

    this.modal.querySelector(".data-btn-generate").addEventListener("click", () => this.handleGenerate());

    this.modal.querySelector(".data-btn-browse").addEventListener("click", () => this.fileInput.click());

    this.fileInput.addEventListener("change", (e) => {
      if (e.target.files.length) this.handleImport(e.target.files[0]);
    });

    this.dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      this.dropzone.classList.add("drag-over");
    });
    this.dropzone.addEventListener("dragleave", () => {
      this.dropzone.classList.remove("drag-over");
    });
    this.dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      this.dropzone.classList.remove("drag-over");
      const files = e.dataTransfer.files;
      if (files.length) this.handleImport(files[0]);
    });

    document.addEventListener("dragover", (e) => e.preventDefault());
    document.addEventListener("drop", (e) => {
      e.preventDefault();
      if (this.modal.style.display !== "none") {
        const files = e.dataTransfer.files;
        if (files.length) this.handleImport(files[0]);
      }
    });
  }

  open() {
    this.modal.style.display = "flex";
    this.result.style.display = "none";
    this.processing.style.display = "none";
    this.lastRefreshed.textContent = localStorage.getItem("dataManagerLastRefreshed") || "—";
  }

  close() {
    this.modal.style.display = "none";
  }

  setProcessing(processing) {
    this.isProcessing = processing;
    this.processing.style.display = processing ? "block" : "none";
    const generateBtn = this.modal.querySelector(".data-btn-generate");
    const browseBtn = this.modal.querySelector(".data-btn-browse");
    generateBtn.disabled = processing;
    browseBtn.disabled = processing;
    this.fileInput.disabled = processing;
  }

  showResult({ type, message, details }) {
    this.result.style.display = "block";
    this.result.className = `data-manager-result data-manager-result-${type}`;
    let html = `<strong>${type === "success" ? "Success!" : "Error!"}</strong> ${message}`;
    if (details) {
      html += `<div class="data-manager-details">${details}</div>`;
    }
    this.result.innerHTML = html;
  }

  async handleGenerate() {
    this.setProcessing(true);
    this.result.style.display = "none";
    this.statusText.textContent = "Regenerating synthetic data and retraining models&hellip;";
    try {
      const res = await fetch(`${API_BASE}/admin/reset-data`, {
        method: "POST",
      });
      if (!res.ok) {
        const errText = await res.text();
        throw new Error(`API ${res.status}: ${errText}`);
      }
      const data = await res.json();
      this.setProcessing(false);
      this.lastRefreshed.textContent = new Date().toLocaleString();
      localStorage.setItem("dataManagerLastRefreshed", this.lastRefreshed.textContent);
      this.showResult({
        type: "success",
        message: "Data regenerated successfully!",
        details: `Customers: ${data.customers} &bull; Transactions: ${data.transactions}`,
      });
      if (this.onSuccess) this.onSuccess(data);
    } catch (err) {
      this.setProcessing(false);
      this.showResult({ type: "error", message: err.message });
    }
  }

  async handleImport(file) {
    this.setProcessing(true);
    this.result.style.display = "none";
    this.statusText.textContent = `Importing <strong>${file.name}</strong>&hellip;`;
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch(`${API_BASE}/admin/import-data`, {
        method: "POST",
        body: formData,
      });
      if (!res.ok) {
        const errText = await res.text();
        throw new Error(`API ${res.status}: ${errText}`);
      }
      const data = await res.json();
      this.setProcessing(false);
      this.lastRefreshed.textContent = new Date().toLocaleString();
      localStorage.setItem("dataManagerLastRefreshed", this.lastRefreshed.textContent);
      this.showResult({
        type: "success",
        message: "File imported successfully!",
        details: `Customers: ${data.customers} &bull; Transactions: ${data.transactions}`,
      });
      if (this.onSuccess) this.onSuccess(data);
    } catch (err) {
      this.setProcessing(false);
      this.showResult({ type: "error", message: err.message });
    }
  }
}
