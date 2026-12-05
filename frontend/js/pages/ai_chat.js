import { auth } from "../firebase.js";
import {
  onAuthStateChanged,
  signOut
} from "https://www.gstatic.com/firebasejs/12.7.0/firebase-auth.js";

import CONFIG from "../config.js";



const chatMessages = document.getElementById("chatMessages");
const chatForm = document.getElementById("chatForm");
const userInput = document.getElementById("userInput");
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

  const res = await fetch(`${CONFIG.API_BASE}/auth/login`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${idToken}`
    }
  });

  const userData = await res.json();
  renderSidebar(userData.role);
});

/* ======================
   SIDEBAR
====================== */
function renderSidebar(role) {
  sidebarMenu.innerHTML = "";

  const items = [
    { name: "Dashboard", link: "dashboard.html" },
    { name: "AI Chat", link: "ai_chat.html" },
    ...(role === "admin" ? [{ name: "Entries", link: "entries.html" }] : []),
    ...(role === "admin" ? [{ name: "Staff review", link: "reviews.html" }] : []),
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


const API_BASE = `${CONFIG.API_BASE}`;
const MAX_HISTORY = 6; // last 6 messages only (3 user + 3 bot)

let chatHistory = [];

/* ======================
   CHAT (RAG)
====================== */
chatForm.addEventListener("submit", async (e) => {
  e.preventDefault();

  const message = userInput.value.trim();
  if (!message) return;

  addMessage(message, "user");
  userInput.value = "";

  chatHistory.push({ role: "user", content: message });

  // Keep history bounded
  if (chatHistory.length > MAX_HISTORY) {
    chatHistory = chatHistory.slice(-MAX_HISTORY);
  }

  const user = auth.currentUser;
  const token = await user.getIdToken();

  try {
    const res = await fetch(`${API_BASE}/api/enquiries`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ question: message })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "The enquiry could not be submitted.");
    const status = data.status === "approved" ? "Verified response" : "Awaiting staff review";
    addMessage(`${status}\n\n${data.answer || "Your question is awaiting staff review."}`, "bot");
    if (data.sources?.length) {
      const sourceText = data.sources.map(source => [source.circular_number, source.title, source.entry_id].filter(Boolean).join(" · ")).join("\n");
      addMessage(`Sources\n${sourceText}`, "bot");
    }
    chatHistory.push({ role: "assistant", content: data.answer || status });
  } catch (error) {
    addMessage(`Could not reach the helpdesk. ${error.message}`, "bot");
  }

  if (chatHistory.length > MAX_HISTORY) {
    chatHistory = chatHistory.slice(-MAX_HISTORY);
  }
});






function addMessage(text, type) {
  const div = document.createElement("div");
  div.className = type === "user" ? "user-message" : "bot-message";
  div.textContent = text;
  chatMessages.appendChild(div);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

/* ======================
   LOGOUT
====================== */
logoutBtn.addEventListener("click", async () => {
  await signOut(auth);
  window.location.href = "login.html";
});
