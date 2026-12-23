const API_BASE = "https://aarohi-rbub.onrender.com";
const form = document.querySelector("#chat-form");
const input = document.querySelector("#message");
const conversation = document.querySelector("#conversation");
const welcome = document.querySelector("#welcome");
const send = document.querySelector("#send");
const statusLabel = document.querySelector("#status-label");
const statusDot = document.querySelector(".status-dot");
const providerSelect = document.querySelector("#provider-select");
const providerNote = document.querySelector("#provider-note");
const memoryButton = document.querySelector("#save-memory");
const chatHistory = document.querySelector("#chat-history");
const sidebar = document.querySelector("#sidebar");
const CHAT_STORE_KEY = "aarohi_chat_sessions_v1";
let sessions = [];
try { sessions = JSON.parse(localStorage.getItem(CHAT_STORE_KEY) || "[]"); } catch { sessions = []; }
if (!Array.isArray(sessions)) sessions = [];
sessions = sessions.filter(s => s && typeof s.id === "string" && Array.isArray(s.messages)).slice(0, 30);
let activeSessionId = sessions[0]?.id || "";
let history = [];
let savedMemory = localStorage.getItem("aarohi_saved_memory") || "";
let providers = [];

function createPrivateWorkspaceId() {
  if (window.crypto?.randomUUID) return window.crypto.randomUUID().replace(/-/g, "");
  if (!window.crypto?.getRandomValues) {
    throw new Error("This browser cannot create a secure Aarohi workspace identity. Please use an updated browser.");
  }
  const bytes = new Uint8Array(32);
  window.crypto.getRandomValues(bytes);
  return "ws_" + Array.from(bytes, value => value.toString(16).padStart(2, "0")).join("");
}
let workspaceId = localStorage.getItem("aarohi_workspace_id") || "";
if (!/^[A-Za-z0-9_-]{32,80}$/.test(workspaceId)) {
  workspaceId = createPrivateWorkspaceId();
  localStorage.setItem("aarohi_workspace_id", workspaceId);
}
const WORKSPACE_STORE_KEY = "aarohi_workspace_files_v1";
const WORKSPACE_MAX_FILES = 10;
const WORKSPACE_MAX_FILE_BYTES = 16_384;
const WORKSPACE_MAX_TOTAL_BYTES = 65_536;

function cloudWorkspaceStorageDescription() {
  // Keep the user-facing label provider-neutral: Turso is primary, PostgreSQL is legacy fallback.
  return "connected cloud storage";
}

function readLocalWorkspace() {
  try {
    const parsed = JSON.parse(localStorage.getItem(WORKSPACE_STORE_KEY) || "{}");
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
  } catch {
    return {};
  }
}
function workspaceBytes(value) {
  return new TextEncoder().encode(String(value)).length;
}
function parseWorkspaceCommand(message) {
  const m = message.trim();
  if (/^(?:list|show|display)\s+(?:(?:all|my)\s+)?(?:files?|workspace files?|all files saved in (?:my )?(?:Aarohi )?workspace)\s*[.!]?$/i.test(m)) return { method: "GET", path: "/api/workspace/files" };
  let x = m.match(/^read\s+(?:(?:the\s+)?(?:complete\s+contents\s+of|contents\s+of|file))\s+(.+?)(?:\s+from\s+my\s+workspace)?\s*[.!]?$/i);
  if (x) return { method: "READ", name: x[1].replace(/^file\s+/i, "").trim() };
  x = m.match(/^download\s+(?:(?:the\s+)?file\s+)?(.+?)(?:\s+as\s+(?:a\s+)?(?:text|txt)\s+file)?\s*[.!]?$/i);
  if (x) return { method: "DOWNLOAD", name: x[1].replace(/^the\s+file\s+/i, "").trim() };
  x = m.match(/^delete\s+(?:(?:the\s+)?file\s+)?(.+?)(?:\s+from\s+my\s+workspace)?\s*[.!]?$/i);
  if (x) return { method: "DELETE", name: x[1].replace(/^the\s+file\s+/i, "").trim() };
  x = m.match(/^(create|creat|save|write)\s+(?:a\s+)?file\s+([^:]+):\s*([\s\S]*)$/i);
  if (x) return { method: "PUT", body: { name: x[2].trim(), content: x[3] } };
  x = m.match(/^(?:create|creat|make)\s+(?:a\s+)?file\s+named\s+(.+?)\s+with\s+(?:this\s+exact\s+)?content:\s*([\s\S]*)$/i);
  if (x) return { method: "PUT", body: { name: x[1].trim(), content: x[2] } };
  x = m.match(/^(?:create|creat|make)\s+(?:a\s+)?file\s+named\s+(.+?)\s+with\s+content\s+([\s\S]*)$/i);
  if (x) return { method: "PUT", body: { name: x[1].trim(), content: x[2] } };
  // Natural-language forms, including the common typo "creat".
  x = m.match(/^(?:create|creat|make)\s+(?:a\s+)?file\s+named\s+(.+?)\s+and\s+save\s+the\s+text\s+([\s\S]+?)\s+inside\s+it[.!]?$/i);
  if (x) return { method: "PUT", body: { name: x[1].trim(), content: x[2].trim() } };
  x = m.match(/^save\s+the\s+text\s+([\s\S]+?)\s+in(?:to)?\s+(?:a\s+)?file\s+named\s+(.+?)[.!]?$/i);
  if (x) return { method: "PUT", body: { name: x[2].trim(), content: x[1].trim() } };
  return null;
}
function validateLocalFilename(name) {
  const clean = String(name || "").trim();
  if (!/^[A-Za-z0-9][A-Za-z0-9._ -]{0,63}$/.test(clean) || clean === "." || clean === ".." || clean.includes("..")) {
    throw new Error("Use a simple filename (letters, numbers, spaces, dot, dash or underscore; max 64 characters).");
  }
  return clean;
}
function isDurableCloudStorageAvailable(healthData) {
  return Boolean(healthData) &&
    ["turso_configured", "postgresql_configured"].includes(healthData.workspace_storage) &&
    healthData.workspace_connection === "connected";
}

async function runWorkspaceCommand(command) {
  // Prefer the configured durable cloud database (Turso primary; PostgreSQL legacy fallback).
  // If no database is configured, retain the existing browser-local mode.
  let cloudEnabled = false;
  if (typeof fetch === "function") {
    try {
      const health = await fetch(API_BASE + "/api/health");
      if (health.ok) {
        const healthData = await health.json();
        cloudEnabled = isDurableCloudStorageAvailable(healthData);
      }
    } catch {}
  }
  if (!cloudEnabled && command.requireCloud === true) {
    throw new Error("Cloud storage is not currently reachable. Your restored backup remains saved on this device; no cloud success is being reported.");
  }
  if (cloudEnabled) {
    const cloudRequest = async (method, path, body) => {
      const response = await fetch(API_BASE + path, {
        method,
        headers: {
          "Content-Type": "application/json",
          "X-Aarohi-Workspace-ID": workspaceId
        },
        ...(body === undefined ? {} : { body: JSON.stringify(body) })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Cloud workspace request failed.");
      return data;
    };
    // Migrate browser-local files into an empty cloud workspace, and add only
    // missing names when cloud files already exist. Never overwrite cloud content.
    const cloudIndex = await cloudRequest("GET", "/api/workspace/files");
    if (cloudIndex.temporary !== false || !["turso", "postgresql"].includes(cloudIndex.storage)) {
      throw new Error("The server did not confirm durable cloud workspace storage.");
    }
    const cloudNames = new Set((cloudIndex.files || []).map(file => file.name));
    for (const [localName, localContent] of Object.entries(readLocalWorkspace())) {
      if (!cloudNames.has(localName)) {
        const saved = await cloudRequest("PUT", "/api/workspace/files", { name: localName, content: localContent });
        if (!saved.saved || saved.temporary !== false || saved.name !== localName) {
          throw new Error("Cloud migration was not confirmed for " + localName + ".");
        }
        const verified = await cloudRequest("GET", "/api/workspace/files/" + encodeURIComponent(localName));
        if (verified.content !== localContent) {
          throw new Error("Cloud migration read-back failed for " + localName + ".");
        }
        cloudNames.add(localName);
      }
    }
    if (command.method === "GET") {
      const data = await cloudRequest("GET", "/api/workspace/files");
      return data.files?.length
        ? "Cloud workspace files:\n" + data.files.map(file => file.name + " (" + file.size + " bytes)").join("\n")
        : "Cloud workspace is empty. Create a file to save it permanently in the connected database.";
    }
    const name = validateLocalFilename(command.name || command.body?.name);
    if (command.method === "READ" || command.method === "DOWNLOAD") {
      const data = await cloudRequest("GET", "/api/workspace/files/" + encodeURIComponent(name));
      if (command.method === "READ") return "File: " + name + "\n\n" + data.content;
      const extension = name.split(".").pop().toLowerCase();
      const mime = ({ txt: "text/plain;charset=utf-8", py: "text/x-python;charset=utf-8", js: "text/javascript;charset=utf-8", html: "text/html;charset=utf-8", css: "text/css;charset=utf-8", json: "application/json;charset=utf-8", md: "text/markdown;charset=utf-8", csv: "text/csv;charset=utf-8", xml: "application/xml;charset=utf-8" })[extension] || "application/octet-stream";
      const url = URL.createObjectURL(new Blob([data.content], { type: mime }));
      const link = document.createElement("a");
      link.href = url;
      link.download = name;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 15000);
      return "Downloaded " + name + " from cloud workspace (" + mime.split(";")[0] + ").";
    }
    if (command.method === "DELETE") {
      await cloudRequest("DELETE", "/api/workspace/files/" + encodeURIComponent(name));
      return "Deleted " + name + " from cloud workspace.";
    }
    if (command.method === "PUT") {
      const content = String(command.body?.content ?? "");
      const size = workspaceBytes(content);
      if (size > WORKSPACE_MAX_FILE_BYTES) throw new Error("This file is too large. Maximum size is 16 KB.");
      const saved = await cloudRequest("PUT", "/api/workspace/files", { name, content });
      if (!saved.saved || saved.name !== name || saved.size !== size) throw new Error("Cloud save could not be verified.");
      const verify = await cloudRequest("GET", "/api/workspace/files/" + encodeURIComponent(name));
      if (verify.content !== content) throw new Error("Cloud save verification failed. The existing file was not changed.");
      return "Saved and verified " + name + " (" + size + " bytes) in " + cloudWorkspaceStorageDescription() + ".";
    }
    throw new Error("Unsupported workspace command.");
  }
  const files = readLocalWorkspace();
  if (command.method === "GET") {
    const entries = Object.entries(files).sort(([a], [b]) => a.localeCompare(b));
    return entries.length
      ? "Workspace files (saved on this device):\n" + entries.map(([name, content]) => name + " (" + workspaceBytes(content) + " bytes)").join("\n")
      : "Workspace is empty on this device. Create a file first; saved files will remain available in this browser.";
  }
  const name = validateLocalFilename(command.name || command.body?.name);
  if (command.method === "READ" || command.method === "DOWNLOAD") {
    if (typeof files[name] !== "string") throw new Error("File not found: " + name + ". Use 'Show my files' to see saved files.");
    if (command.method === "READ") return "File: " + name + "\n\n" + files[name];
    const extension = name.split(".").pop().toLowerCase();
    const mime = ({ txt: "text/plain;charset=utf-8", py: "text/x-python;charset=utf-8", js: "text/javascript;charset=utf-8", html: "text/html;charset=utf-8", css: "text/css;charset=utf-8", json: "application/json;charset=utf-8", md: "text/markdown;charset=utf-8", csv: "text/csv;charset=utf-8", xml: "application/xml;charset=utf-8" })[extension] || "application/octet-stream";
    const url = URL.createObjectURL(new Blob([files[name]], { type: mime }));
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 15000);
    return "Downloaded " + name + " (" + mime.split(";")[0] + ").";
  }
  if (command.method === "DELETE") {
    if (typeof files[name] !== "string") throw new Error("File not found: " + name + ".");
    delete files[name];
    localStorage.setItem(WORKSPACE_STORE_KEY, JSON.stringify(files));
    return "Deleted " + name + " from this device's workspace.";
  }
  if (command.method === "PUT") {
    const content = String(command.body?.content ?? "");
    const size = workspaceBytes(content);
    if (size > WORKSPACE_MAX_FILE_BYTES) throw new Error("This file is too large. Maximum size is 16 KB.");
    if (!(name in files) && Object.keys(files).length >= WORKSPACE_MAX_FILES) throw new Error("Workspace file limit reached (10 files).");
    const total = Object.entries(files).reduce((sum, [key, value]) => sum + workspaceBytes(value), 0);
    const oldSize = workspaceBytes(files[name] || "");
    if (total - oldSize + size > WORKSPACE_MAX_TOTAL_BYTES) throw new Error("Workspace storage limit reached (64 KB).");
    files[name] = content;
    try {
      localStorage.setItem(WORKSPACE_STORE_KEY, JSON.stringify(files));
    } catch {
      throw new Error("This browser could not save the file. Check available device storage and try again.");
    }
    const verified = readLocalWorkspace();
    if (typeof verified[name] !== "string" || verified[name] !== content) throw new Error("File save could not be verified. Please try again.");
    return "Saved and verified " + name + " (" + size + " bytes) on this device. It will remain available in this browser after reloads.";
  }
  throw new Error("Unsupported workspace command.");
}

function currentSession() { return sessions.find(s => s.id === activeSessionId); }
let cloudProfileEnabled = false;
let cloudSyncQueue = Promise.resolve();
function cloudProfileHeaders() {
  return { "Content-Type": "application/json", "X-Aarohi-Workspace-ID": workspaceId };
}
function cloudProfileMatchesSnapshot(snapshot, cloud) {
  if (!snapshot || !cloud || cloud.temporary !== false) return false;
  if (!["turso", "postgresql"].includes(cloud.storage)) return false;
  if (cloud.memory !== snapshot.memory || !Array.isArray(cloud.sessions)) return false;

  const normalizeSession = session => {
    if (!session || typeof session !== "object") return null;
    const normalizeMessages = field => (Array.isArray(session[field]) ? session[field] : [])
      .filter(item => item && typeof item === "object" && !Array.isArray(item))
      .slice(-40)
      .map(item => ({
        role: String(item.role || "user").slice(0, 20),
        content: String(item.content ?? "").slice(0, 20000),
      }));
    return {
      id: String(session.id || "").slice(0, 80),
      title: String(session.title || "Chat").slice(0, 120),
      updatedAt: session.updatedAt ?? 0,
      messages: normalizeMessages("messages"),
      apiHistory: normalizeMessages("apiHistory"),
    };
  };

  const expected = snapshot.sessions.map(normalizeSession).filter(Boolean).sort((a, b) => a.id.localeCompare(b.id));
  const actual = cloud.sessions.map(normalizeSession).filter(Boolean).sort((a, b) => a.id.localeCompare(b.id));
  return expected.length === snapshot.sessions.length &&
    actual.length === cloud.sessions.length &&
    JSON.stringify(actual) === JSON.stringify(expected);
}

function syncCloudProfile() {
  if (!cloudProfileEnabled) return;
  const snapshot = {
    memory: savedMemory,
    sessions: sessions.slice(0, 30),
  };
  cloudSyncQueue = cloudSyncQueue.catch(() => {}).then(async () => {
    const response = await fetch(API_BASE + "/api/profile", {
      method: "PUT",
      headers: cloudProfileHeaders(),
      body: JSON.stringify(snapshot),
    });
    const saved = await response.json().catch(() => ({}));
    if (!response.ok || saved.saved !== true || saved.temporary !== false ||
        !["turso", "postgresql"].includes(saved.storage)) {
      throw new Error(saved.detail || "Cloud profile save was not confirmed by the server.");
    }

    // A successful HTTP write is not enough: read the profile back and compare
    // every persisted field before reporting cloud sync as healthy.
    const verifyResponse = await fetch(API_BASE + "/api/profile", {
      method: "GET",
      headers: cloudProfileHeaders(),
    });
    const verified = await verifyResponse.json().catch(() => ({}));
    if (!verifyResponse.ok || !cloudProfileMatchesSnapshot(snapshot, verified)) {
      throw new Error("Cloud profile save could not be verified by reading it back.");
    }
  }).then(() => {
    cloudSyncError = "";
    refreshMemoryStatus();
  }).catch(error => {
    // Keep cloud sync enabled so a later save can retry after a transient outage.
    cloudSyncError = "Cloud sync issue: " + (error.message || "unavailable") + ". Local data and backups remain available.";
    refreshMemoryStatus();
  });
  return cloudSyncQueue;
}
async function loadCloudProfile() {
  try {
    const response = await fetch(API_BASE + "/api/profile", { headers: cloudProfileHeaders() });
    if (!response.ok) return;
    const cloud = await response.json();
    if (!["turso", "postgresql"].includes(cloud.storage) || !Array.isArray(cloud.sessions)) return;
    const merged = new Map();
    [...cloud.sessions, ...sessions].forEach(session => {
      if (!session || typeof session.id !== "string" || !Array.isArray(session.messages)) return;
      const previous = merged.get(session.id);
      if (!previous || Number(session.updatedAt || 0) >= Number(previous.updatedAt || 0)) merged.set(session.id, session);
    });
    sessions = [...merged.values()].sort((a, b) => Number(b.updatedAt || 0) - Number(a.updatedAt || 0)).slice(0, 30);
    // Existing cloud profiles are authoritative, including an intentionally empty memory.
    // If no cloud row exists yet, preserve local memory so it can be migrated on first sync.
    if (cloud.profile_exists === true && typeof cloud.memory === "string") {
      savedMemory = cloud.memory.slice(0, 4000);
    } else if (cloud.profile_exists !== false && !savedMemory && typeof cloud.memory === "string") {
      savedMemory = cloud.memory.slice(0, 4000);
    }
    localStorage.setItem(CHAT_STORE_KEY, JSON.stringify(sessions));
    if (savedMemory) localStorage.setItem("aarohi_saved_memory", savedMemory);
    else localStorage.removeItem("aarohi_saved_memory");
    cloudProfileEnabled = true;
    cloudSyncError = "";
    refreshMemoryStatus();
    if (activeSessionId && !sessions.some(session => session.id === activeSessionId)) activeSessionId = "";
    if (activeSessionId) openSession(activeSessionId);
    else if (sessions.length) { activeSessionId = sessions[0].id; openSession(activeSessionId); }
    else newChat();
    renderChatList();
    syncCloudProfile();
    if (memoryButton) memoryButton.title = "Memory and chat history sync through your configured cloud database.";
  } catch {
    cloudProfileEnabled = false;
  }
}
function saveSessions() {
  try { localStorage.setItem(CHAT_STORE_KEY, JSON.stringify(sessions.slice(0, 30))); } catch {}
  syncCloudProfile();
}
function exportAarohiBackup() {
  const payload = { app: "Aarohi AI", version: 2, exportedAt: new Date().toISOString(), memory: savedMemory, sessions, workspace: readLocalWorkspace(), workspaceId };
  const escapeHtml = value => String(value ?? "").replace(/[&<>\"\']/g, char => { if (char === "&") return "&amp;"; if (char === "<") return "&lt;"; if (char === ">") return "&gt;"; if (char === "\"") return "&quot;"; return "&#39;"; });
  const readableChats = sessions.map(session => {
    const messages = (Array.isArray(session.messages) ? session.messages : []).map(message =>
      '<article class="message"><b>' + escapeHtml(message.role || "message") + '</b><pre>' + escapeHtml(message.content || "") + '</pre></article>'
    ).join("");
    return '<section><h2>' + escapeHtml(session.title || "Chat") + '</h2>' + (messages || '<p>No messages in this chat.</p>') + '</section>';
  }).join("");
  // Keep the restore data inside the readable HTML file; escape script-closing characters.
  const embedded = JSON.stringify(payload).replace(/</g, "\\u003c").replace(/>/g, "\\u003e").replace(/&/g, "\\u0026");
  const html = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Aarohi Backup</title>' +
    '<style>body{font:16px/1.6 system-ui,sans-serif;max-width:850px;margin:32px auto;padding:0 18px;color:#202638;background:#f6f7fb}h1{margin-bottom:4px}small,.muted{color:#68738a}section{background:white;border:1px solid #e0e4ed;border-radius:14px;padding:18px;margin:18px 0}h2{font-size:18px;margin:0 0 12px}.message{border-top:1px solid #edf0f5;padding:12px 0}.message b{text-transform:capitalize;color:#6256ad}.message pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.6 system-ui,sans-serif;margin:6px 0 0}</style></head><body>' +
    '<h1>Aarohi conversation backup</h1><p class="muted">Exported ' + escapeHtml(payload.exportedAt) + '</p><section><h2>Saved memory</h2><p>' + escapeHtml(savedMemory || "No saved memory") + '</p></section>' +
    (readableChats || '<section>No saved chats.</section>') +
    '<script type="application/json" id="aarohi-backup-data">' + embedded + '</script></body></html>';
  const blob = new Blob([html], { type: "text/html;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "aarohi-backup.html";
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 15000);
}
async function importAarohiBackup(file) {
  if (!file || file.size > 2_000_000) throw new Error("Backup file is too large (2 MB maximum).");
  const raw = await file.text();
  let parsed;
  try { parsed = JSON.parse(raw); }
  catch {
    const doc = new DOMParser().parseFromString(raw, "text/html");
    const embedded = doc.getElementById("aarohi-backup-data");
    if (!embedded) throw new Error("This is not a valid Aarohi backup file.");
    parsed = JSON.parse(embedded.textContent || "{}");
  }
  if (!parsed || parsed.app !== "Aarohi AI" || !Array.isArray(parsed.sessions)) throw new Error("This is not a valid Aarohi backup.");
  const importedWorkspaceId = parsed.workspaceId === undefined ? null : String(parsed.workspaceId);
  if (importedWorkspaceId !== null && !/^[A-Za-z0-9_-]{32,80}$/.test(importedWorkspaceId)) {
    throw new Error("Backup workspace identity is invalid.");
  }
  // Validate the entire workspace snapshot before writing anything. Older
  // version-1 backups simply restore an empty workspace.
  const importedWorkspace = parsed.workspace === undefined ? readLocalWorkspace() : {};
  if (parsed.workspace !== undefined && (!parsed.workspace || typeof parsed.workspace !== "object" || Array.isArray(parsed.workspace))) {
    throw new Error("Backup workspace data is invalid.");
  }
  for (const [rawName, rawContent] of Object.entries(parsed.workspace || {})) {
    const name = validateLocalFilename(rawName);
    if (typeof rawContent !== "string") throw new Error("Backup contains invalid workspace file content.");
    if (workspaceBytes(rawContent) > WORKSPACE_MAX_FILE_BYTES) throw new Error("Backup contains a file larger than 16 KB.");
    importedWorkspace[name] = rawContent;
    if (Object.keys(importedWorkspace).length > WORKSPACE_MAX_FILES) throw new Error("Backup contains more than 10 workspace files.");
    const totalBytes = Object.values(importedWorkspace).reduce((sum, value) => sum + workspaceBytes(value), 0);
    if (totalBytes > WORKSPACE_MAX_TOTAL_BYTES) throw new Error("Backup workspace exceeds the 64 KB limit.");
  }
  const imported = parsed.sessions.filter(item => item && typeof item.id === "string" && Array.isArray(item.messages))
    .slice(0, 30).map(item => ({
      id: item.id.slice(0, 100),
      title: makeTitle(item.title || "Imported chat"),
      updatedAt: Number(item.updatedAt) || Date.now(),
      apiHistory: Array.isArray(item.apiHistory) ? item.apiHistory.filter(m => m && ["user","assistant"].includes(m.role) && typeof m.content === "string").slice(-20) : [],
      messages: item.messages.filter(m => m && ["user","assistant"].includes(m.role) && typeof m.content === "string")
        .slice(-200).map(m => ({ role: m.role, content: m.content.slice(0, 12000), isError: Boolean(m.isError) }))
    }));
  const nextSessions = [...imported, ...sessions].filter((item, index, all) => all.findIndex(other => other.id === item.id) === index)
    .sort((a,b) => b.updatedAt - a.updatedAt).slice(0, 30);
  const hasImportedMemory = typeof parsed.memory === "string";
  const nextMemory = hasImportedMemory ? parsed.memory.slice(0, 4000) : savedMemory;
  const previousStorage = {
    chats: localStorage.getItem(CHAT_STORE_KEY),
    memory: localStorage.getItem("aarohi_saved_memory"),
    workspace: localStorage.getItem(WORKSPACE_STORE_KEY),
    workspaceId: localStorage.getItem("aarohi_workspace_id")
  };
  try {
    // Persist and verify every backup section before changing the in-memory UI state.
    // If one storage write fails (for example, the browser quota is full), restore
    // the previous values so a failed import cannot leave a half-restored backup.
    localStorage.setItem(WORKSPACE_STORE_KEY, JSON.stringify(importedWorkspace));
    if (importedWorkspaceId) {
      localStorage.setItem("aarohi_workspace_id", importedWorkspaceId);
      if (localStorage.getItem("aarohi_workspace_id") !== importedWorkspaceId) {
        throw new Error("Workspace identity restore could not be verified.");
      }
    }
    if (JSON.stringify(readLocalWorkspace()) !== JSON.stringify(importedWorkspace)) {
      throw new Error("Workspace restore could not be verified.");
    }
    const serializedSessions = JSON.stringify(nextSessions);
    localStorage.setItem(CHAT_STORE_KEY, serializedSessions);
    if (localStorage.getItem(CHAT_STORE_KEY) !== serializedSessions) {
      throw new Error("Chat history restore could not be verified.");
    }
    if (hasImportedMemory) {
      if (nextMemory) localStorage.setItem("aarohi_saved_memory", nextMemory);
      else localStorage.removeItem("aarohi_saved_memory");
      if (localStorage.getItem("aarohi_saved_memory") !== (nextMemory || null)) {
        throw new Error("Saved memory restore could not be verified.");
      }
    }
  } catch (error) {
    for (const [key, previous] of [
      [WORKSPACE_STORE_KEY, previousStorage.workspace],
      [CHAT_STORE_KEY, previousStorage.chats],
      ["aarohi_saved_memory", previousStorage.memory],
      ["aarohi_workspace_id", previousStorage.workspaceId]
    ]) {
      try {
        if (previous === null) localStorage.removeItem(key);
        else localStorage.setItem(key, previous);
      } catch {}
    }
    throw new Error(error.message || "Backup restore failed. Check browser storage.");
  }
  sessions = nextSessions;
  if (importedWorkspaceId) workspaceId = importedWorkspaceId;
  if (hasImportedMemory) {
    savedMemory = nextMemory;
    refreshMemoryStatus();
  }
  activeSessionId = sessions[0]?.id || "";
  if (activeSessionId) openSession(activeSessionId); else newChat();
  renderChatList();

  // A restored backup must sync its profile and workspace immediately, not
  // wait for the user to send another chat message or open Workspace.
  if (cloudProfileEnabled) await syncCloudProfile();
  if (Object.keys(importedWorkspace).length) {
    try {
      await runWorkspaceCommand({ method: "GET", requireCloud: true });
    } catch (error) {
      cloudSyncError = "Backup restored locally; cloud workspace sync is pending: " +
        (error.message || "cloud storage unavailable") + ".";
      refreshMemoryStatus();
    }
  }
  return cloudSyncError
    ? "Aarohi backup restored on this device. " + cloudSyncError
    : (cloudProfileEnabled
      ? "Aarohi backup restored and cloud profile sync verified."
      : "Aarohi backup restored on this device. Cloud profile sync is not connected.");
}
function makeTitle(text) {
  const clean = String(text || "New chat").replace(/\s+/g, " ").trim();
  return clean.length > 34 ? clean.slice(0, 34) + "…" : (clean || "New chat");
}
function ensureSession() {
  if (currentSession()) return currentSession();
  const session = { id: String(Date.now()) + Math.random().toString(36).slice(2, 7), title: "New chat", messages: [], apiHistory: [], updatedAt: Date.now() };
  sessions.unshift(session);
  activeSessionId = session.id;
  saveSessions();
  renderChatList();
  return session;
}
function renderChatList() {
  if (!chatHistory) return;
  chatHistory.replaceChildren();
  const query = (document.querySelector("#chat-search")?.value || "").trim().toLowerCase();
  const visible = sessions.filter(session => !query || String(session.title || "").toLowerCase().includes(query));
  visible.forEach(session => {
    const row = document.createElement("div");
    row.className = "chat-history-row";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "chat-history-item" + (session.id === activeSessionId ? " active" : "");
    button.textContent = session.title || "New chat";
    button.addEventListener("click", () => openSession(session.id));
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "chat-delete";
    remove.textContent = "×";
    remove.title = "Delete this chat";
    remove.setAttribute("aria-label", "Delete " + (session.title || "chat"));
    remove.addEventListener("click", event => {
      event.stopPropagation();
      if (!window.confirm("Delete this chat from this device?")) return;
      sessions = sessions.filter(item => item.id !== session.id);
      if (activeSessionId === session.id) {
        activeSessionId = "";
        newChat();
      } else {
        saveSessions();
        renderChatList();
      }
    });
    row.append(button, remove);
    chatHistory.appendChild(row);
  });
  if (!visible.length) {
    const empty = document.createElement("p");
    empty.className = "chat-empty";
    empty.textContent = "No matching chats";
    chatHistory.appendChild(empty);
  }
}
function renderTranscript(session) {
  conversation.querySelectorAll(".message,.typing").forEach(el => el.remove());
  welcome?.classList.toggle("hidden", session.messages.length > 0);
  session.messages.forEach(item => renderMessage(item.role, item.content, item.isError, false));
  history = Array.isArray(session.apiHistory) ? session.apiHistory.slice(-20) : [];
}
function openSession(id) {
  const session = sessions.find(s => s.id === id);
  if (!session) return;
  activeSessionId = id;
  renderTranscript(session);
  renderChatList();
  closeSidebar();
}
function newChat() {
  const session = { id: String(Date.now()) + Math.random().toString(36).slice(2, 7), title: "New chat", messages: [], apiHistory: [], updatedAt: Date.now() };
  sessions.unshift(session);
  sessions = sessions.slice(0, 30);
  activeSessionId = session.id;
  history = [];
  renderTranscript(session);
  renderChatList();
  input.value = "";
  input.style.height = "auto";
  input.focus();
  closeSidebar();
  saveSessions();
}
function renderMessage(role, content, isError = false, persist = true) {
  welcome?.classList.add("hidden");
  const wrapper = document.createElement("div");
  wrapper.className = "message " + (role === "user" ? "user" : "assistant") + (isError ? " error" : "");
  const label = document.createElement("span");
  label.className = "role";
  label.textContent = role === "user" ? "YOU" : (isError ? "NOTICE" : "AAROHI");
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = content;
  wrapper.append(label, bubble);
  conversation.appendChild(wrapper);
  wrapper.scrollIntoView({ behavior: "smooth", block: "nearest" });
  if (persist) {
    const session = ensureSession();
    session.messages.push({ role, content: String(content), isError: Boolean(isError) });
    if (role === "user" && session.messages.length === 1) session.title = makeTitle(content);
    session.updatedAt = Date.now();
    sessions.sort((a, b) => b.updatedAt - a.updatedAt);
    sessions = sessions.slice(0, 30);
    saveSessions();
    renderChatList();
  }
  return wrapper;
}
function addMessage(role, content, isError = false) {
  return renderMessage(role, content, isError, true);
}
function closeSidebar() { sidebar?.classList.remove("open"); }
let cloudSyncError = "";
function refreshMemoryStatus() {
  if (!memoryButton) return;
  memoryButton.querySelector("span").textContent = savedMemory
    ? (cloudProfileEnabled ? "Cloud memory saved ✓" : "Memory saved ✓")
    : (cloudProfileEnabled ? "Cloud memory settings" : "Memory settings");
  memoryButton.title = cloudProfileEnabled
    ? (cloudSyncError || "Memory and chat history sync through your connected cloud database.")
    : "Memory is currently saved on this browser/device. Cloud sync is not connected.";
}
refreshMemoryStatus();
memoryButton?.addEventListener("click", () => {
  const next = window.prompt("Aarohi memory (up to 4,000 characters). Do not save passwords or private secrets. Leave blank to clear:", savedMemory);
  if (next === null) return;
  savedMemory = next.trim().slice(0, 4000);
  if (savedMemory) localStorage.setItem("aarohi_saved_memory", savedMemory);
  else localStorage.removeItem("aarohi_saved_memory");
  refreshMemoryStatus();
  syncCloudProfile();
  closeSidebar();
});

async function loadProviders() {
  try {
    const response = await fetch(API_BASE + "/api/providers", { headers: { "X-Aarohi-Workspace-ID": workspaceId } });
    if (!response.ok) throw new Error("providers unavailable");
    const data = await response.json();
    providers = Array.isArray(data.providers) ? data.providers : [];
    providerSelect.replaceChildren();
    if (!providers.length) {
      providerSelect.append(new Option("No models configured", ""));
      providerSelect.disabled = true;
      send.disabled = true;
      providerNote.textContent = "AI model setup is needed on the server.";
      return;
    }
    providers.forEach(provider => providerSelect.append(new Option(provider.label + " · " + provider.model, provider.id)));
    const preferred = providers.find(provider => provider.default);
    if (preferred) providerSelect.value = preferred.id;
    providerSelect.disabled = false;
    send.disabled = false;
    providerNote.textContent = "One message · automatic tool selection · keys stay server-side";
  } catch {
    providerSelect.replaceChildren(new Option("Server unavailable", ""));
    providerSelect.disabled = true;
    send.disabled = true;
    providerNote.textContent = "Could not connect to Aarohi. Check the server.";
  }
}
async function checkHealth() {
  try {
    const response = await fetch(API_BASE + "/api/health");
    if (!response.ok) throw new Error("offline");
    const data = await response.json();
    const count = Number(data.configured_provider_count || 0);
    const pythonMode = data.python_mode || (data.python_runner_configured ? "isolated_cloud" : "restricted_zero_cost");
    const pythonLabel = pythonMode === "isolated_cloud" ? "Cloud Python ready" : "Restricted Python";
    statusLabel.textContent = (count ? "Online · " + count + " model(s)" : "Online · model setup needed") +
      " · " + pythonLabel;
    statusDot.classList.add("ok");
  } catch {
    statusLabel.textContent = "Server status unavailable";
    statusDot.classList.remove("ok");
  }
}
function extractPython(message) {
  let code = message.trim();
  code = code.replace(/^\s*(?:please\s+)?(?:run|execute)\s+(?:the\s+)?(?:python|phyton)\s*(?:code)?\s*[:\-]?\s*/i, "");
  code = code.replace(/^\s*(?:python|phyton)\s*(?:code)?\s*[:\-]\s*/i, "");
  const fenced = code.match(/```(?:python)?\s*([\s\S]*?)```/i);
  if (fenced) code = fenced[1];
  return code.trim();
}
function handleLocalCommand(message) {
  const text = message.trim();
  let match = text.match(/^(?:please\s+)?remember(?:\s+(?:that|this preference(?:\s+for\s+this\s+test)?))?\s*:?\s+(.+)$/i);
  if (match) {
    const value = match[1].trim().slice(0, 4000);
    if (!value || /password|passcode|api[ _-]?key|secret|token/i.test(value)) {
      return "I can't save passwords, access codes, API keys, or other secrets. Please save only a non-sensitive preference.";
    }
    savedMemory = value;
    localStorage.setItem("aarohi_saved_memory", savedMemory);
    refreshMemoryStatus();
    return cloudProfileEnabled
      ? "Saved to Aarohi memory on this device. Cloud sync is being verified in the background."
      : "Saved to Aarohi memory on this device. I'll use it in future chats in this browser.";
  }
  if (/^(?:what do you remember|show my memory|what is my saved memory|what language do i prefer)\??$/i.test(text)) {
    return savedMemory ? "Your saved memory: " + savedMemory : "No saved memory yet. You can say: Remember that I prefer simple Hinglish.";
  }
  if (/^(?:new chat|start a new chat)\.?$/i.test(text)) {
    newChat();
    return "__LOCAL_NEW_CHAT__";
  }
  if (/^(?:show|open) (?:my )?(?:chat )?history\.?$/i.test(text)) {
    sidebar?.classList.add("open");
    return "Your chat history is open in the sidebar.";
  }
  match = text.match(/^search chats? for (.+)$/i);
  if (match) {
    const search = document.querySelector("#chat-search");
    sidebar?.classList.add("open");
    if (search) search.value = match[1].trim().slice(0, 100);
    renderChatList();
    const count = sessions.filter(item => String(item.title || "").toLowerCase().includes((match[1] || "").trim().toLowerCase())).length;
    return count ? "Found " + count + " matching chat(s) in the sidebar." : "No chats matched that search.";
  }
  if (/^(?:clear|reset) chat search\.?$/i.test(text)) {
    const search = document.querySelector("#chat-search");
    if (search) search.value = "";
    renderChatList();
    return "Chat search cleared.";
  }
  match = text.match(/^delete chat (?:named )?(.+)$/i);
  if (match) {
    const target = match[1].trim().toLowerCase();
    const found = sessions.find(item => String(item.title || "").trim().toLowerCase() === target);
    if (!found) return "I couldn't find a chat with that exact title. Open the sidebar to choose a chat and use its × delete button.";
    if (!window.confirm("Delete chat '" + found.title + "' from this device?")) return "Chat deletion cancelled.";
    sessions = sessions.filter(item => item.id !== found.id);
    if (activeSessionId === found.id) {
      activeSessionId = "";
      newChat();
    } else {
      saveSessions();
      renderChatList();
    }
    return "Deleted chat '" + found.title + "' from this device.";
  }
  if (/^(?:check|test) (?:the )?(?:mobile )?(?:ui|sidebar|message box)\.?$/i.test(text)) {
    sidebar?.classList.add("open");
    input.focus();
    return "The sidebar is open and the message box is focused. On mobile, use ☰ to open the sidebar; use Search chats to filter history, × beside a chat to delete it, and the bottom message box to send a message.";
  }
  if (/^(?:(?:please\s+)?(?:create|make|generate)\s+(?:an?\s+)?(?:exportable\s+)?|(?:export|download)\s+(?:my\s+)?)(?:aarohi\s+)?backup\b/i.test(text)) {
    exportAarohiBackup();
    return "Your Aarohi backup export has started. It contains saved memory, chat history and workspace files. To restore it later, open Aarohi and choose Import backup, then select aarohi-backup.html from Downloads.";
  }
  if (/^(?:please\s+)?(?:save|store)\s+this\s+conversation\s+(?:in|to)\s+(?:my\s+)?chat history\.?$/i.test(text)) {
    saveSessions();
    return cloudProfileEnabled
      ? "Chat history is saved on this device and cloud sync is being verified in the background. Keep an exported backup before changing devices."
      : "Chat history is automatically saved in this browser. It is device-local, not cloud-synced. Export a backup before changing devices.";
  }
  if (/^(?:import|restore) (?:my )?(?:aarohi )?backup\.?$/i.test(text)) {
    document.querySelector("#backup-file")?.click();
    return "Choose your Aarohi backup HTML or JSON file to restore chats, memory and workspace files.";
  }
  return null;
}

function chooseRoute(message) {
  const text = message.trim();
  const hasUrl = /https?:\/\/|www\./i.test(text);
  const explicitPython = /^\s*(?:please\s+)?(?:run|execute)\s+(?:the\s+)?(?:python|phyton)\b|^\s*(?:\x60){3}python/i.test(text);
  const codeLike = /(^|\n)\s*(print\s*\(|def\s+\w+|class\s+\w+|for\s+\w+\s+in\s|while\s|import\s+\w+|from\s+\w+\s+import|[A-Za-z_]\w*\s*=)/m.test(text);
  // Conceptual questions about search engines/web search are ordinary chat, not
  // requests to browse. Do not treat isolated words such as "web" or "research"
  // as an instruction to invoke the research agent.
  const searchConceptQuestion =
    /^(?:what\s+(?:is|are)|define|explain|how\s+(?:does|do)|meaning\s+of)\b.{0,80}\bsearch[\s-]+engines?\b/i.test(text) ||
    /^\s*search[\s-]+engines?\s+(?:kya|kaise|are|is|work|works|mean|means|index|optimization)\b/i.test(text);
  const explicitResearchIntent = !searchConceptQuestion && (
    /^\s*(?:please\s+)?(?:search(?:\s+(?:for|the web|the internet|online))?|browse(?:\s+(?:the web|the internet|online))?|look\s*up|find\s+(?:out|information|info|details|facts|sources?)|research|investigate|compare\s+online)\b/i.test(text) ||
    /\b(?:can|could|would)\s+you\s+(?:please\s+)?(?:search|browse|look\s*up|find\s+(?:out|information|info|details|facts|sources?)|research|investigate)\b/i.test(text) ||
    /\b(?:do|conduct|perform)\s+(?:some\s+)?research\s+(?:on|about|into)\b/i.test(text) ||
    /\bfind\b.{0,60}\b(?:news|articles?|stories|sources?)\b/i.test(text) ||
    /(?:^|\s)(?:खोजो|खोजें|ढूंढो|ढूँढो|पता करो|जानकारी खोजो)/i.test(text)
  );
  const timeSensitiveInfo =
    /\b(?:latest|today(?:'s)?|current(?:ly)?|recent|this week|last week|right now|last \d+ days?|past \d+ days?)\b/i.test(text) &&
    /\b(?:news|weather|price|prices|status|updates?|version|release|model|models|president|prime minister|election|events?|exchange rates?|forecast|schedule|scores?|results?|time|date|ceo|leader|papers?|studies|publications?)\b/i.test(text);
  const contextualNewsIntent =
    /\bnews\s+(?:about|in|from|around)\b/i.test(text) ||
    /\b(?:show|give|tell)\s+me\s+(?:the\s+)?(?:latest\s+)?news\b/i.test(text);
  const webIntent =
    explicitResearchIntent ||
    timeSensitiveInfo ||
    contextualNewsIntent ||
    /(?:आज की खबर|ताज़ा खबर|आज का मौसम)/i.test(text);
  const mathIntent = /\b(calculate|compute|calculator|solve|multiply|divide|add|subtract)\b|[×÷]/i.test(text);
  const actionVerb = "(?:build|create|make|design|plan|develop|analyze|analyse|investigate|execute|automate|fix|debug|deploy|write code|generate)";
  const actionIntent =
    new RegExp("^\\s*(?:please\\s+)?" + actionVerb + "\\b", "i").test(text) ||
    new RegExp("\\b(?:can|could|would)\\s+you\\s+(?:please\\s+)?" + actionVerb + "\\b", "i").test(text) ||
    new RegExp("^\\s*help\\s+me\\s+" + actionVerb + "\\b", "i").test(text);
  if (explicitPython || codeLike) return "code";
  if (hasUrl || webIntent || mathIntent || actionIntent) return "agent";
  return "chat";
}
async function postJson(path, body) {
  const response = await fetch(API_BASE + path, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Aarohi-Workspace-ID": workspaceId },
    body: JSON.stringify(body)
  });
  const data = await response.json().catch(() => ({}));
  if (response.status === 401) {
    throw new Error("Aarohi workspace identity was rejected. Restore the original Aarohi backup to reconnect this workspace.");
  }
  if (!response.ok) throw new Error(data.detail || "Request failed. Please try again.");
  return data;
}
async function sendMessage(text) {
  const message = text.trim();
  if (!message || send.disabled || !providerSelect.value) return;
  const localReply = handleLocalCommand(message);
  if (localReply !== null) {
    if (localReply !== "__LOCAL_NEW_CHAT__") {
      addMessage("user", message);
      addMessage("assistant", localReply);
    }
    input.value = "";
    input.style.height = "auto";
    return;
  }
  const session = ensureSession();
  addMessage("user", message);
  input.value = "";
  input.style.height = "auto";
  send.disabled = true;
  providerSelect.disabled = true;
  const pending = document.createElement("div");
  pending.className = "typing";
  const route = chooseRoute(message);
  pending.textContent = route === "agent" ? "Aarohi is selecting tools and researching…" : route === "code" ? "Aarohi is opening a secure cloud sandbox…" : "Aarohi is thinking…";
  conversation.appendChild(pending);
  try {
    let reply = "";
    const workspaceCommand = parseWorkspaceCommand(message);
    if (workspaceCommand) {
      reply = await runWorkspaceCommand(workspaceCommand);
    } else if (route === "agent") {
      const data = await postJson("/api/agent", { task: message, provider: providerSelect.value, memory: savedMemory });
      reply = String(data.reply || "").trim();
      if (data.provider_used) {
        reply += data.fallback_used
          ? "\n\nAI provider fallback used: " + data.provider_used
          : "\n\nAI provider: " + data.provider_used;
      }
      if (Array.isArray(data.tools_used) && data.tools_used.length) reply += "\n\nTools used: " + data.tools_used.join(", ");
    } else if (route === "code") {
      const code = extractPython(message);
      const data = await postJson("/api/code/run", { code });
      reply = "Code output:\n" + String(data.output || "") +
        (data.error ? "\n\nError:\n" + String(data.error) : "") +
        (data.execution ? "\n\nExecution: " + String(data.execution) : "") +
        (data.limitations ? "\n\nLimitations: " + String(data.limitations) : "");
    } else {
      const context = history.concat({ role: "user", content: message }).slice(-19);
      const data = await postJson("/api/chat", { messages: context, provider: providerSelect.value, memory: savedMemory });
      reply = String(data.reply || "").trim();
      if (data.provider_used) {
        reply += data.fallback_used
          ? "\n\nAI provider fallback used: " + data.provider_used
          : "\n\nAI provider: " + data.provider_used;
      }
    }
    const finalReply = reply || "No result returned. Please try again.";
    history = history.concat(
      { role: "user", content: message },
      { role: "assistant", content: finalReply }
    ).slice(-20);
    session.apiHistory = history;
    saveSessions();
    pending.remove();
    addMessage("assistant", finalReply);
  } catch (error) {
    pending.remove();
    addMessage("assistant", error.message || "Aarohi could not complete that request.", true);
  } finally {
    send.disabled = providers.length === 0;
    providerSelect.disabled = providers.length === 0;
    input.focus();
    checkHealth();
  }
}
form.addEventListener("submit", event => { event.preventDefault(); sendMessage(input.value); });
input.addEventListener("input", () => { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 180) + "px"; });
input.addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); form.requestSubmit(); }
});
document.querySelectorAll("[data-prompt]").forEach(button => button.addEventListener("click", () => sendMessage(button.dataset.prompt || "")));
document.querySelector("#new-chat").addEventListener("click", newChat);
document.querySelector("#mobile-menu").addEventListener("click", () => sidebar?.classList.toggle("open"));
document.querySelector("#close-sidebar")?.addEventListener("click", closeSidebar);
document.querySelector(".main").addEventListener("click", event => {
  if (event.target.closest("a,button") && !event.target.closest("#mobile-menu")) closeSidebar();
});
if (activeSessionId) openSession(activeSessionId);
else newChat();
renderChatList();
loadCloudProfile();
loadProviders();
checkHealth();

document.querySelector("#chat-search")?.addEventListener("input", renderChatList);
document.querySelector("#export-backup")?.addEventListener("click", exportAarohiBackup);
document.querySelector("#import-backup")?.addEventListener("click", () => document.querySelector("#backup-file")?.click());
document.querySelector("#backup-file")?.addEventListener("change", async event => {
  try {
    const result = await importAarohiBackup(event.target.files?.[0]);
    window.alert(result || "Aarohi backup restored on this device.");
  } catch (error) {
    window.alert(error.message || "Could not restore backup.");
  }
  event.target.value = "";
});
