import {
  auth,
  provider,
  signInWithEmailAndPassword,
  signInWithPopup
} from "../firebase.js";

import CONFIG from "../config.js";


/* =========================
   EMAIL + PASSWORD LOGIN
========================= */
document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();

  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value.trim();

  if (!email || !password) {
    alert("Please enter email and password");
    return;
  }

  try {
    // 1️⃣ Firebase authentication
    const userCredential = await signInWithEmailAndPassword(
      auth,
      email,
      password
    );

    // 2️⃣ Get Firebase ID token (JWT)
    const idToken = await userCredential.user.getIdToken();

    // 3️⃣ Send token to backend
    const response = await fetch(`${CONFIG.API_BASE}/auth/login`, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${idToken}`,
        "Content-Type": "application/json"
      }
    });

    const data = await response.json();

    // 4️⃣ Redirect based on role
    if (data.role === "admin") {
      window.location.href = "dashboard.html";
    } else {
      window.location.href = "dashboard.html";
    }

  } catch (error) {
    alert(error.message);
  }
});

/* =========================
   GOOGLE LOGIN
========================= */
document.getElementById("googleLoginBtn").addEventListener("click", async () => {
  try {
    // 1️⃣ Google sign-in popup
    const result = await signInWithPopup(auth, provider);

    // 2️⃣ Get Firebase ID token
    const idToken = await result.user.getIdToken();


    // 3️⃣ Send token to backend
    const response = await fetch(`${CONFIG.API_BASE}/auth/google-login`, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${idToken}`
      }
    });

    const data = await response.json();

    // 4️⃣ First-time Google login → role selection
    if (data.firstLogin) {
      window.location.href = "select_role.html";
    } else {
      window.location.href = "dashboard.html";
    }

  } catch (error) {
    alert(error.message);
  }
});
