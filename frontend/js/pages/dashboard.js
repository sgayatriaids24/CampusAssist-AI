import { auth } from "../firebase.js";
import { onAuthStateChanged, signOut } from
  "https://www.gstatic.com/firebasejs/12.7.0/firebase-auth.js";

import CONFIG from "../config.js";



const sidebarMenu = document.getElementById("sidebarMenu");
const logoutBtn = document.getElementById("logoutBtn");

/* ======================
   AUTH GUARD
====================== */
onAuthStateChanged(auth, async (user) => {
  if (!user) {
    window.location.href = "login.html";
    return;
  }

  const idToken = await user.getIdToken();

  // Ask backend who this user is
  const res = await fetch(`${CONFIG.API_BASE}/auth/login`, {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${idToken}`
    }
  });

  if (!res.ok) {
    window.location.href = "login.html";
    return;
  }

  const userData = await res.json();
  renderSidebar(userData.role);
});

/* ======================
   SIDEBAR RENDERING
====================== */
function renderSidebar(role) {
  sidebarMenu.innerHTML = "";

  const commonItems = [
    { name: "Dashboard", link: "dashboard.html" },
    { name: "AI Chat", link: "ai_chat.html" },
    { name: "Locker", link: "locker.html" },
    { name: "Profile", link: "profile.html" }
  ];

  const adminExtra = [
    { name: "Entries", link: "entries.html" }
  ];

  let finalItems = [...commonItems];

  if (role === "admin") {
    finalItems.splice(2, 0, adminExtra[0]); // insert Entries
  }

  finalItems.forEach(item => {
    const li = document.createElement("li");
    li.className = "nav-item";

    const a = document.createElement("a");
    a.className = "nav-link";
    a.href = item.link;
    a.textContent = item.name;

    li.appendChild(a);
    sidebarMenu.appendChild(li);
  });
}

/* ======================
   LOGOUT
====================== */
logoutBtn.addEventListener("click", async () => {
  await signOut(auth);
  window.location.href = "login.html";
});
