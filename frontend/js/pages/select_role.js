import { auth } from "../firebase.js";

import CONFIG from "../config.js";


document.getElementById("roleForm").addEventListener("submit", async (e) => {
  e.preventDefault();

  const role = document.getElementById("role").value;
  const name = document.getElementById("name").value;

  if (!role || !name) {
    alert("Please select a role and enter your name");
    return;
  }

  try { 
    const user = auth.currentUser;

    if (!user) {
      alert("Not authenticated");
      window.location.href = "login.html";
      return;
    }

    const idToken = await user.getIdToken();

    const response = await fetch(`${CONFIG.API_BASE}/auth/set-role`, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${idToken}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({ name, role })
    });

    const data = await response.json();

    if (!response.ok) {
      alert(data.error || "Failed to save role");
      return;
    }

    // Redirect after successful role setup
    window.location.href = "dashboard.html";

  } catch (err) {
    alert(err.message);
  }
});
