import { auth } from "../firebase.js";
import {
  onAuthStateChanged,
  signOut
} from "https://www.gstatic.com/firebasejs/12.7.0/firebase-auth.js";


import CONFIG from "../config.js";


async function getAuthHeader() {
  const user = auth.currentUser;
  const token = await user.getIdToken();
  return {
    Authorization: `Bearer ${token}`
  };
}



const sidebarMenu = document.getElementById("sidebarMenu");
const logoutBtn = document.getElementById("logoutBtn");
const entriesList = document.getElementById("entriesList");
const entriesNotice = document.getElementById("entriesNotice");
function showEntriesNotice(message, type = "danger") {
  entriesNotice.className = `alert alert-${type} mt-3`;
  entriesNotice.textContent = message;
}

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

  const data = await res.json();

  if (data.role !== "admin") {
    window.location.href = "dashboard.html";
    return;
  }

  renderSidebar();
  loadEntries();
  
});

/* ======================
   SIDEBAR
====================== */
function renderSidebar() {
  const items = [
    { name: "Dashboard", link: "dashboard.html" },
    { name: "AI Chat", link: "ai_chat.html" },
    { name: "Entries", link: "entries.html" },
    { name: "Locker", link: "locker.html" },
    { name: "Profile", link: "profile.html" }
  ];

  sidebarMenu.innerHTML = items.map(
    item => `
      <li class="nav-item">
        <a class="nav-link" href="${item.link}">${item.name}</a>
      </li>
    `
  ).join("");
}


// ======================
// LOAD ENTRIES
// ======================

async function loadEntries() {
  try {
    const headers = await getAuthHeader();
    const res = await fetch(`${CONFIG.API_BASE}/api/entries`, { headers });
    const entries = await res.json();
    if (!res.ok) throw new Error(entries.error || "Could not load entries");
    entriesList.innerHTML = "";
    entries.forEach(entry => {
    entriesList.innerHTML += `
      <div class="entry-card">
        <div class="entry-title">${entry.title}</div>
        <div class="entry-meta">
          Added on ${new Date(entry.created_at?.seconds * 1000).toLocaleDateString()}
        </div>
        <p class="mt-2">${entry.content}</p>

        <div class="entry-actions">
          <button class="btn btn-sm btn-outline-primary"
            onclick="editEntry('${entry.entry_id}')">Edit</button>
          <button class="btn btn-sm btn-outline-danger"
            onclick="deleteEntry('${entry.entry_id}')">Delete</button>
        </div>
      </div>
    `;
    });
    entriesNotice.className = "alert d-none mt-3";
  } catch (error) {
    showEntriesNotice(error.message || "Could not load entries");
  }
}





/* ======================
   LOGOUT
====================== */
logoutBtn.addEventListener("click", async () => {
  await signOut(auth);
  window.location.href = "login.html";
});



const expiryToggle = document.getElementById("expiryToggle");
const expiryDate = document.getElementById("expiryDate");

expiryToggle.addEventListener("change", () => {
  expiryDate.disabled = !expiryToggle.checked;

  if (!expiryToggle.checked) {
    expiryDate.value = ""; // reset if turned off
  }
});


// ======================
// SUBMIT ENTRY FORM Modal
// ======================

const entryForm = document.getElementById("entryForm");

entryForm.addEventListener("submit", async (e) => {
  e.preventDefault();

  const headers = await getAuthHeader();
  const formData = new FormData(entryForm);

  // Expiry handling (optional, backend-ready)
  if (expiryToggle.checked) {
    formData.append("expiry_date", expiryDate.value);
  }

  try {
    const response = await fetch(`${CONFIG.API_BASE}/api/entries`, { method: "POST", headers, body: formData });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not save entry");
  } catch (error) {
    showEntriesNotice(error.message || "Could not save entry");
    return;
  }

  bootstrap.Modal.getInstance(
    document.getElementById("entryModal")
  ).hide();

  entryForm.reset();
  expiryDate.disabled = true;

  loadEntries();
});



// ======================
// Delete ENTRY
// ======================


window.deleteEntry = async function (id) {
  if (!confirm("Delete this entry permanently?")) return;

  const headers = await getAuthHeader();

  const response = await fetch(`${CONFIG.API_BASE}/api/entries/${id}`, {
    method: "DELETE",
    headers
  });
  if (!response.ok) {
    const data = await response.json();
    showEntriesNotice(data.error || "Could not delete entry");
    return;
  }

  loadEntries();
};



// ======================
// Edit ENTRY (UI Placeholder)
// ======================

window.editEntry = function (id) {
  alert("Edit flow is ready backend-side. UI edit can be added next.");
};
