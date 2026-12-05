const currencyNames = { ZNX: "Zolandian Zenix", USD: "US Dollar", AUD: "Australian Dollar", GBP: "British Pound", EUR: "Euro", CAD: "Canadian Dollar", NZD: "New Zealand Dollar", JPY: "Japanese Yen", CHF: "Swiss Franc" };
let latestRates = {};
const amountInput = document.querySelector("#amount");
const fromSelect = document.querySelector("#from-currency");
const toSelect = document.querySelector("#to-currency");

function formatMoney(value, currency) {
  const maximumFractionDigits = currency === "JPY" ? 0 : 4;
  return new Intl.NumberFormat(undefined, { style: "currency", currency, maximumFractionDigits }).format(value);
}

function updateConversion() {
  const amount = Number(amountInput.value);
  const fromRate = latestRates[fromSelect.value];
  const toRate = latestRates[toSelect.value];
  const result = document.querySelector("#conversion-result");
  if (!Number.isFinite(amount) || amount < 0 || !fromRate || !toRate) {
    result.textContent = "Rates unavailable";
    return;
  }
  // Rates are quoted as currency per 1 ZNX, so convert through ZNX as the common base.
  result.textContent = formatMoney(amount / fromRate * toRate, toSelect.value);
}

function renderRates(rates) {
  const list = document.querySelector("#rate-list");
  list.replaceChildren();
  for (const [code, value] of Object.entries(rates)) {
    const row = document.createElement("div");
    row.className = "rate-row";
    const label = document.createElement("div");
    const codeLabel = document.createElement("p");
    codeLabel.className = "rate-code";
    codeLabel.textContent = code;
    const nameLabel = document.createElement("p");
    nameLabel.className = "rate-name";
    nameLabel.textContent = currencyNames[code] || code;
    label.append(codeLabel, nameLabel);
    const price = document.createElement("p");
    price.className = "rate-value font-medium";
    price.textContent = formatMoney(value, code);
    row.append(label, price);
    list.append(row);
  }
}

async function refreshRates() {
  const status = document.querySelector("#status");
  try {
    const response = await fetch("/api/rates", { cache: "no-store" });
    if (!response.ok) throw new Error("Rates request failed");
    const data = await response.json();
    latestRates = data.rates;
    document.querySelector("#headline-usd").textContent = formatMoney(data.znx_usd, "USD");
    document.querySelector("#silver-price").textContent = formatMoney(data.silver_oz_usd, "USD") + " / troy oz";
    document.querySelector("#updated-at").textContent = data.silver_updated_at ? new Date(data.silver_updated_at).toLocaleString() : "Waiting for first update";
    renderRates(data.rates);
    status.textContent = data.fx_stale ? "Showing cached rates; the FX provider has not refreshed yet." : "Rates are up to date. This page refreshes every minute.";
    updateConversion();
  } catch (error) {
    status.textContent = "Could not reach the rates service. Previously loaded values remain available.";
  }
}

for (const control of [amountInput, fromSelect, toSelect]) control.addEventListener("input", updateConversion);
refreshRates();
window.setInterval(refreshRates, 60_000);
