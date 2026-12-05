import { auth } from "../firebase.js";
import {
  onAuthStateChanged,
  signOut
} from "https://www.gstatic.com/firebasejs/12.7.0/firebase-auth.js";

import CONFIG from "../config.js";


const sidebarMenu = document.getElementById("sidebarMenu");
const logoutBtn = document.getElementById("logoutBtn");

onAuthStateChanged(auth, async (user) => {
  if (!user) {
    window.location.href = "login.html";
    return;
  }

  const idToken = await user.getIdToken();

  const res = await fetch(`${CONFIG.API_BASE}/auth/login`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${idToken}`
    }
  });

  const userData = await res.json();
  renderSidebar(userData.role);
});

function renderSidebar(role) {
  sidebarMenu.innerHTML = "";

  const items = [
    { name: "Dashboard", link: "dashboard.html" },
    { name: "AI Chat", link: "ai_chat.html" },
    ...(role === "admin" ? [{ name: "Entries", link: "entries.html" }] : []),
    { name: "Locker", link: "locker.html" },
    { name: "Profile", link: "profile.html" }
  ];

  items.forEach(item => {
    sidebarMenu.innerHTML += `
      <li class="nav-item">
        <a class="nav-link" href="${item.link}">${item.name}</a>
      </li>
    `;
  });
}

logoutBtn.addEventListener("click", async () => {
  await signOut(auth);
  window.location.href = "login.html";
});
