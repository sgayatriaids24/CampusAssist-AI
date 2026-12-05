import {
  auth,
  createUserWithEmailAndPassword
} from "../firebase.js";

import CONFIG from "../config.js";



document.getElementById("registerForm").addEventListener("submit", async (e) => {
  e.preventDefault();

  const name = document.getElementById("name").value.trim();
  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value.trim();
  const role = document.getElementById("role").value;

  if (!name || !email || !password || !role) {
    alert("Please fill all fields");
    return;
  }

  try {
    // 1️⃣ Create user in Firebase Auth
    const userCredential = await createUserWithEmailAndPassword(
      auth,
      email,
      password
    );

    // 2️⃣ Get Firebase ID token (JWT)
    const idToken = await userCredential.user.getIdToken();

    // 3️⃣ Send token + role to backend
    await fetch(`${CONFIG.API_BASE}/auth/register`, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${idToken}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        name,
        role
      })
    });

    alert("Registration successful!");
    window.location.href = "login.html";

  } catch (error) {
    alert(error.message);
  }
});
