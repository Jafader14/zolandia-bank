const verifyButton = document.querySelector("#verify-button");
const verificationMessage = document.querySelector("#verification-message");
const verifiedProfile = document.querySelector("#verified-profile");
const registerForm = document.querySelector("#register-form");
const formMessage = document.querySelector("#form-message");

async function loadVerification() {
  try {
    const configResponse = await fetch("/api/auth/config", { cache: "no-store" });
    const config = await configResponse.json();
    if (!config.roblox_verification_available) {
      verifyButton.classList.add("pointer-events-none", "opacity-50");
      verifyButton.setAttribute("aria-disabled", "true");
      verificationMessage.textContent = "Roblox verification is not configured on this deployment yet.";
      return;
    }
    const response = await fetch("/api/auth/roblox/verified", { cache: "no-store" });
    if (!response.ok) return;
    const profile = await response.json();
    verifiedProfile.classList.remove("hidden");
    document.querySelector("#verified-name").textContent = `Roblox username: ${profile.roblox_username}`;
    document.querySelector("#verified-id").textContent = `Roblox UserID: ${profile.roblox_user_id}`;
    registerForm.classList.remove("hidden");
    verifyButton.classList.add("hidden");
  } catch {
    verificationMessage.textContent = "Could not load verification status. Refresh and try again.";
  }
}

verifyButton.addEventListener("click", (event) => {
  if (verifyButton.getAttribute("aria-disabled") === "true") {
    event.preventDefault();
    verificationMessage.textContent = "Roblox verification is not configured on this deployment yet.";
  }
});

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  formMessage.textContent = "";
  try {
    const csrfResponse = await fetch("/api/auth/csrf", { cache: "no-store" });
    const { csrf_token: csrf } = await csrfResponse.json();
    const response = await fetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body: JSON.stringify({
        username: document.querySelector("#username").value,
        password: document.querySelector("#password").value,
        confirm_roblox_username: document.querySelector("#confirm").checked,
      }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not create your account.");
    window.location.assign("/dashboard");
  } catch (error) {
    formMessage.textContent = error.message;
  }
});

loadVerification();
