let csrfToken = "";

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.method && options.method !== "GET") headers.set("X-CSRF-Token", csrfToken);
  if (options.body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, { ...options, headers, cache: "no-store" });
  const result = await response.json();
  if (response.status === 401) {
    window.location.assign("/login");
    throw new Error("Please sign in again.");
  }
  if (!response.ok) throw new Error(result.detail || "The request could not be completed.");
  return result;
}

function renderTransactions(rows) {
  const list = document.querySelector("#transactions");
  list.replaceChildren();
  if (!rows.length) {
    list.append(element("p", "py-5 text-sm text-slate-500", "No transactions yet."));
    return;
  }
  for (const item of rows) {
    const row = element("div", "flex items-start justify-between gap-4 py-4");
    const details = element("div", "min-w-0");
    details.append(element("p", "text-sm font-medium", `${item.direction === "in" ? "From" : "To"} ${item.counterparty}`));
    details.append(element("p", "mt-1 text-xs text-slate-500", new Date(item.created_at).toLocaleString()));
    if (item.message) details.append(element("p", "mt-2 break-words text-sm text-slate-400", item.message));
    const value = element("p", `shrink-0 font-semibold tabular-nums ${item.direction === "in" ? "text-emerald-300" : "text-slate-100"}`, `${item.direction === "in" ? "+" : "−"}${item.amount} ZNX`);
    row.append(details, value);
    list.append(row);
  }
}

function renderNotifications(rows) {
  const list = document.querySelector("#notifications");
  list.replaceChildren();
  if (!rows.length) {
    list.append(element("p", "py-5 text-sm text-slate-500", "You’re all caught up."));
    return;
  }
  for (const item of rows) {
    const row = element("div", "flex items-start justify-between gap-3 py-4");
    const details = element("div", "min-w-0");
    details.append(element("p", "text-sm font-medium", item.title));
    details.append(element("p", "mt-1 break-words text-sm text-slate-400", item.body));
    details.append(element("p", "mt-1 text-xs text-slate-500", new Date(item.created_at).toLocaleString()));
    if (!item.unread) details.append(element("span", "mt-2 inline-block text-xs text-slate-500", "Read"));
    row.append(details);
    if (item.unread) {
      const button = element("button", "shrink-0 text-xs text-amber-200 hover:text-amber-100", "Mark read");
      button.type = "button";
      button.addEventListener("click", async () => {
        try { await api(`/api/notifications/${item.id}/read`, { method: "POST" }); await loadDashboard(); }
        catch (error) { document.querySelector("#account-status").textContent = error.message; }
      });
      row.append(button);
    }
    list.append(row);
  }
}

async function loadDashboard() {
  const data = await api("/api/dashboard");
  document.querySelector("#greeting").textContent = data.user.username;
  document.querySelector("#account-status").textContent = `Roblox account ${data.user.roblox_user_id} · ${data.user.status}`;
  document.querySelector("#balance").textContent = `${data.account.balance} ZNX`;
  document.querySelector("#credit-score").textContent = data.user.credit_score;
  document.querySelector("#rank").textContent = data.user.government_rank;
  document.querySelector("#debt").textContent = `${data.account.debt} ZNX`;
  document.querySelector("#notes").value = data.user.personal_notes;
  document.querySelector("#notification-count").textContent = `Notifications: ${data.unread_count} unread`;
  document.querySelector("#unread-label").textContent = `${data.unread_count} unread`;
  const sendButton = document.querySelector("#send-button");
  sendButton.disabled = !data.account.can_send;
  sendButton.classList.toggle("opacity-50", !data.account.can_send);
  sendButton.classList.toggle("cursor-not-allowed", !data.account.can_send);
  document.querySelector("#transfer-status").textContent = data.account.can_send
    ? "Transfers are validated by the bank server."
    : "Sending is paused while outstanding debt is above 350 ZNX. You can still receive money.";
  renderTransactions(data.transactions);
  renderNotifications(data.notifications);
}

async function init() {
  const session = await fetch("/api/auth/session", { cache: "no-store" }).then((r) => r.json());
  if (!session.authenticated) { window.location.assign("/login"); return; }
  const csrf = await fetch("/api/auth/csrf", { cache: "no-store" }).then((r) => r.json());
  csrfToken = csrf.csrf_token;
  await loadDashboard();
}

document.querySelector("#transfer-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const status = document.querySelector("#transfer-result");
  status.className = "text-sm";
  status.textContent = "";
  const amount = document.querySelector("#amount").value;
  if (!window.confirm(`Send ${amount} ZNX to ${document.querySelector("#recipient").value}?`)) return;
  try {
    const result = await api("/api/transfers", {
      method: "POST",
      body: JSON.stringify({
        recipient_username: document.querySelector("#recipient").value,
        amount,
        message: document.querySelector("#message").value,
      }),
    });
    status.classList.add("text-emerald-300");
    status.textContent = `${result.amount} ZNX sent to ${result.recipient}.`;
    document.querySelector("#transfer-form").reset();
    await loadDashboard();
  } catch (error) {
    status.classList.add("text-rose-300");
    status.textContent = error.message;
  }
});

document.querySelector("#notes-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const status = document.querySelector("#notes-result");
  try {
    await api("/api/notes", { method: "PATCH", body: JSON.stringify({ notes: document.querySelector("#notes").value }) });
    status.className = "mt-2 text-sm text-emerald-300";
    status.textContent = "Notes saved.";
  } catch (error) {
    status.className = "mt-2 text-sm text-rose-300";
    status.textContent = error.message;
  }
});

document.querySelector("#logout").addEventListener("click", async () => {
  try { await api("/api/auth/logout", { method: "POST" }); window.location.assign("/login"); }
  catch (error) { document.querySelector("#account-status").textContent = error.message; }
});

init().catch((error) => { document.querySelector("#account-status").textContent = error.message; });
