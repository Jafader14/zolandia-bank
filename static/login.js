const form = document.querySelector("#login-form");
const message = document.querySelector("#form-message");
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  message.textContent = "";
  try {
    const csrfResponse = await fetch("/api/auth/csrf", { cache: "no-store" });
    const { csrf_token: csrf } = await csrfResponse.json();
    const response = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body: JSON.stringify({
        username: document.querySelector("#username").value,
        password: document.querySelector("#password").value,
      }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not sign in.");
    window.location.assign("/dashboard");
  } catch (error) {
    message.textContent = error.message;
  }
});
