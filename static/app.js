const input = document.querySelector("#text-input");
const referenceInput = document.querySelector("#reference-input");
const checkButton = document.querySelector("#check-button");
const clearButton = document.querySelector("#clear-button");
const performanceButton = document.querySelector("#performance-button");
const output = document.querySelector("#output");
const status = document.querySelector("#status");
const evaluationPanel = document.querySelector("#evaluation-panel");
const evaluationRows = document.querySelector("#evaluation-rows");
const metricCards = document.querySelector("#metric-cards");
const metricChart = document.querySelector("#metric-chart");
const evaluationStatus = document.querySelector("#evaluation-status");
const historyRows = document.querySelector("#history-rows");
const historyStatus = document.querySelector("#history-status");
const clearHistoryButton = document.querySelector("#clear-history-button");

checkButton.addEventListener("click", checkGrammar);
performanceButton.addEventListener("click", runPerformanceEvaluation);
clearButton.addEventListener("click", () => {
  input.value = "";
  output.innerHTML = '<div class="empty-state">Your correction results will appear here.</div>';
  status.textContent = "";
  input.focus();
});
clearHistoryButton.addEventListener("click", () => clearHistory().catch((error) => {
  historyStatus.textContent = `Unable to clear shared history: ${error.message}`;
}));
input.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") checkGrammar();
});

loadSharedHistory().catch((error) => {
  historyStatus.textContent = `Unable to load shared history: ${error.message}`;
});

async function checkGrammar() {
  const text = input.value.trim();
  if (!text) {
    status.textContent = "Please enter some text.";
    input.focus();
    return;
  }

  checkButton.disabled = true;
  status.textContent = "Checking...";
  output.innerHTML = "";
  const referenceText = referenceInput.value.trim();
  const references = referenceText
    ? referenceText.split(/\r?\n/).map((reference) => reference.trim())
    : [];

  try {
    const response = await fetch("/correct", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, references })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Unable to check the text.");
    if (!Array.isArray(data.results) || !Array.isArray(data.history) || !data.summary) {
      throw new Error("Invalid response received from the backend.");
    }
    renderResults(data.results);
    renderHistory(data.history);
    renderEvaluation(data);
    performanceButton.hidden = data.history.length === 0;
    status.textContent = `${data.results.length} sentence${data.results.length === 1 ? "" : "s"} checked and saved to shared history.`;
    performanceButton.hidden = false;
  } catch (error) {
    status.textContent = "";
    output.innerHTML = `<div class="empty-state">${escapeHtml(error.message)}</div>`;
  } finally {
    checkButton.disabled = false;
  }
}

async function runPerformanceEvaluation() {
  performanceButton.disabled = true;
  evaluationPanel.hidden = false;
  evaluationStatus.textContent = "Loading shared recent checks...";
  evaluationRows.innerHTML = "";

  try {
    const response = await fetch("/history");
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Unable to load shared history.");
    if (!data.summary || !Array.isArray(data.history)) {
      throw new Error("Invalid history response received from the backend.");
    }
    renderHistory(data.history);
    renderEvaluation(data);
    evaluationStatus.textContent = `${data.summary.labeled} of ${data.summary.processed} recent checks have reference corrections.`;
  } catch (error) {
    evaluationStatus.textContent = `Performance evaluation failed: ${error.message}`;
  } finally {
    performanceButton.disabled = false;
  }
}

function renderEvaluation(data) {
  const summary = data.summary;
  const cards = [
    ["Recent checks", summary.processed],
    ["With references", summary.labeled],
    ["Precision", formatMetric(summary.precision)],
    ["Recall", formatMetric(summary.recall)],
    ["F0.5", formatMetric(summary.f05)],
    ["Exact-match accuracy", formatMetric(summary.exact_match)]
  ];
  metricCards.innerHTML = cards.map(([label, value]) => `
    <article class="metric-card">
      <span>${escapeHtml(label)}</span>
      <strong>${escapeHtml(value)}</strong>
    </article>
  `).join("");

  const chartMetrics = [
    ["Precision", summary.precision],
    ["Recall", summary.recall],
    ["F0.5", summary.f05],
    ["Exact match", summary.exact_match]
  ];
  const availableMetrics = chartMetrics.filter(([, value]) => value !== null);
  metricChart.innerHTML = availableMetrics.length ? availableMetrics.map(([label, value]) => {
    const amount = Math.max(0, Math.min(100, Number(value) * 100));
    return `
      <div class="chart-row">
        <span>${escapeHtml(label)}</span>
        <div class="chart-track"><div class="chart-bar" style="width:${amount}%"></div></div>
        <strong>${formatMetric(value)}</strong>
      </div>
    `;
  }).join("") : '<p class="no-metrics">Add an expected correction when checking a sentence to calculate evaluation metrics.</p>';

  evaluationRows.innerHTML = data.history.map((item, index) => {
    const metrics = item.metrics;
    return `
      <tr class="${metrics ? (metrics.exact_match ? "evaluation-correct" : "evaluation-mismatch") : ""}">
        <td>${index + 1}</td>
        <td>${escapeHtml(formatDateTime(item.checked_at))}</td>
        <td>${escapeHtml(item.original)}</td>
        <td>${escapeHtml(item.corrected)}</td>
        <td>${escapeHtml(item.expected || "—")}</td>
        <td><span class="category">${escapeHtml(item.category)}</span></td>
        <td>${formatMetric(metrics && metrics.precision)}</td>
        <td>${formatMetric(metrics && metrics.recall)}</td>
        <td>${formatMetric(metrics && metrics.f05)}</td>
        <td>${metrics
          ? `<span class="match-badge ${metrics.exact_match ? "match-good" : "match-bad"}">${metrics.exact_match ? "Yes" : "No"}</span>`
          : "Reference needed"}</td>
      </tr>
    `;
  }).join("");
}

function formatPercent(value) {
  return `${(Number(value) * 100).toFixed(1)}%`;
}

function formatMetric(value) {
  return value === null || value === undefined ? "N/A" : formatPercent(value);
}

async function loadSharedHistory() {
  const response = await fetch("/history");
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Unable to load shared history.");
  if (!Array.isArray(data.history) || !data.summary) {
    throw new Error("Invalid history response received from the backend.");
  }
  renderHistory(data.history);
  renderEvaluation(data);
  performanceButton.hidden = data.history.length === 0;
}

function renderHistory(history) {
  historyRows.innerHTML = history.length
    ? history.map((item) => `
          <tr>
            <td>${escapeHtml(formatDateTime(item.checked_at))}</td>
            <td>${escapeHtml(item.original)}</td>
            <td>${escapeHtml(item.corrected)}</td>
            <td>${escapeHtml(item.expected || "—")}</td>
            <td><span class="category">${escapeHtml(item.category)}</span></td>
          </tr>
        `).join("")
    : '<tr><td class="history-empty" colspan="5">No checks yet.</td></tr>';
  historyStatus.textContent = "";
}

async function clearHistory() {
  if (!window.confirm("This deletes the shared recent history for everyone using this app. Continue?")) return;
  const response = await fetch("/history", { method: "DELETE" });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Unable to clear shared history.");
  renderHistory(data.history);
  renderEvaluation(data);
  evaluationRows.innerHTML = "";
  evaluationPanel.hidden = true;
  performanceButton.hidden = true;
}

function formatDateTime(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function renderResults(results) {
  if (!results.length) {
    output.innerHTML = '<div class="empty-state">No text was found to check.</div>';
    return;
  }

  output.innerHTML = results.map((item) => {
    const errors = item.errors || [];
    const shownErrors = errors.every((error) => error.category === "No error")
      ? ""
      : errors.map((error) => `
          <div class="error-item">
            <div>
              ${error.incorrect ? `<span class="wrong">${escapeHtml(error.incorrect)}</span>` : ""}
              ${error.suggestion ? ` → <span class="right">${escapeHtml(error.suggestion)}</span>` : ""}
            </div>
            <p>${escapeHtml(error.explanation || "Review this grammatical issue.")}</p>
          </div>
        `).join("");

    return `
      <article class="result-card">
        <span class="category">${escapeHtml(item.error_category)}</span>
        <div class="sentence-grid">
          <div class="sentence-box original">
            <strong>Original</strong>
            ${escapeHtml(item.original)}
          </div>
          <div class="sentence-box corrected">
            <strong>Corrected</strong>
            ${escapeHtml(item.corrected)}
          </div>
        </div>
        ${shownErrors || '<div class="error-item"><div><span class="right">No correction needed</span></div><p>This sentence is grammatically valid according to the available checks.</p></div>'}
      </article>
    `;
  }).join("");
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
