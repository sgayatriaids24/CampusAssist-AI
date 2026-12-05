import { auth } from "../firebase.js";
import { onAuthStateChanged, signOut } from "https://www.gstatic.com/firebasejs/12.7.0/firebase-auth.js";
import CONFIG from "../config.js";

const list = document.getElementById("reviewList");
const notice = document.getElementById("notice");
async function api(path, options = {}) {
  const token = await auth.currentUser.getIdToken();
  const response = await fetch(`${CONFIG.API_BASE}${path}`, { ...options, headers: { Authorization: `Bearer ${token}`, ...(options.body ? { "Content-Type": "application/json" } : {}), ...options.headers } });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}
function showNotice(text, type = "danger") { notice.className = `alert alert-${type}`; notice.textContent = text; }
onAuthStateChanged(auth, async user => {
  if (!user) { window.location.href = "login.html"; return; }
  try {
    const profile = await api("/auth/login", { method: "POST" });
    if (profile.role !== "admin") { window.location.href = "dashboard.html"; return; }
    document.getElementById("sidebarMenu").innerHTML = ["dashboard", "ai_chat", "entries", "reviews"].map(page => `<li class="nav-item"><a class="nav-link" href="${page}.html">${page.replace("_", " ")}</a></li>`).join("");
    await loadQueue();
  } catch (error) { showNotice(error.message); }
});
async function loadQueue() {
  try {
    const cases = await api("/api/staff/enquiries/pending");
    list.replaceChildren();
    if (!cases.length) { list.textContent = "No enquiries are awaiting review."; return; }
    for (const item of cases) {
      const card = document.createElement("section"); card.className = "card p-3";
      const title = document.createElement("h5"); title.textContent = `${item.topic} · ${item.enquiry_id}`;
      const question = document.createElement("p"); question.textContent = item.question;
      const reason = document.createElement("p"); reason.textContent = `Review reason: ${(item.review_reasons || []).join("; ")}`;
      const evidence = document.createElement("details"); const summary = document.createElement("summary"); summary.textContent = `Evidence (${(item.evidence || []).length} chunks)`; evidence.append(summary);
      for (const ev of item.evidence || []) { const p = document.createElement("p"); p.className = "small mt-2"; p.textContent = `${ev.entry_id} · ${ev.metadata?.circular_number || "Circular unknown"} · ${ev.metadata?.title || "Untitled"}\n${ev.text}`; evidence.append(p); }
      const answer = document.createElement("textarea"); answer.className = "form-control my-2"; answer.rows = 3; answer.value = item.draft_answer || ""; answer.placeholder = "Write or edit a verified response";
      const comments = document.createElement("input"); comments.className = "form-control mb-2"; comments.placeholder = "Staff comments (optional)";
      const actions = document.createElement("div"); actions.className = "d-flex gap-2";
      for (const [label, decision] of [["Approve", "approve"], ["Save edited response", "edit"], ["Reject", "reject"]]) { const button = document.createElement("button"); button.className = `btn ${decision === "reject" ? "btn-outline-danger" : "btn-primary"}`; button.textContent = label; button.onclick = async () => { try { await api(`/api/staff/enquiries/${encodeURIComponent(item.enquiry_id)}/decision`, { method: "POST", body: JSON.stringify({ decision, response: answer.value, comments: comments.value }) }); await loadQueue(); showNotice("Review decision saved.", "success"); } catch (error) { showNotice(error.message); } }; actions.append(button); }
      card.append(title, question, reason, evidence, answer, comments, actions); list.append(card);
    }
  } catch (error) { showNotice(error.message); }
}
document.getElementById("logoutBtn").addEventListener("click", async () => { await signOut(auth); window.location.href = "login.html"; });
