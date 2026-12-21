const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const appSource = fs.readFileSync(path.join(__dirname, "..", "static", "app.js"), "utf8");
const start = appSource.indexOf("function readLocalWorkspace()");
const end = appSource.indexOf("function makeTitle(", start);
assert.ok(start >= 0 && end > start, "backup helper section must remain available in app.js");
const helperSource = appSource.slice(start, end) + `
globalThis.__aarohiBackupTestApi = {
  readLocalWorkspace,
  parseWorkspaceCommand,
  validateLocalFilename,
  runWorkspaceCommand,
  exportAarohiBackup,
  importAarohiBackup
};
`;

function createHarness(options = {}) {
  const values = new Map(Object.entries(options.storage || {}));
  let lastBlob = null;
  const localStorage = {
    getItem(key) { return values.has(key) ? values.get(key) : null; },
    setItem(key, value) {
      const text = String(value);
      if (options.failSet && options.failSet(key, text)) throw new Error("simulated storage quota failure");
      values.set(key, text);
    },
    removeItem(key) { values.delete(key); }
  };
  const sandbox = {
    localStorage,
    CHAT_STORE_KEY: "aarohi_chat_sessions_v1",
    WORKSPACE_STORE_KEY: "aarohi_workspace_files_v1",
    WORKSPACE_MAX_FILES: 10,
    WORKSPACE_MAX_FILE_BYTES: 16_384,
    WORKSPACE_MAX_TOTAL_BYTES: 65_536,
    TextEncoder,
    Blob,
    URL: {
      createObjectURL(blob) { lastBlob = blob; return "blob:aarohi-test"; },
      revokeObjectURL() {}
    },
    document: {
      body: { appendChild() {} },
      createElement() { return { click() {}, remove() {}, href: "", download: "" }; }
    },
    DOMParser: class {
      parseFromString(raw) {
        const match = raw.match(/<script type="application\/json" id="aarohi-backup-data">([\s\S]*?)<\/script>/);
        return {
          getElementById(id) {
            return id === "aarohi-backup-data" && match ? { textContent: match[1] } : null;
          }
        };
      }
    },
    setTimeout() {},
    sessions: options.sessions || [],
    savedMemory: options.memory || "",
    cloudProfileEnabled: false,
    cloudSyncError: "",
    cloudSyncQueue: Promise.resolve(),
    activeSessionId: "",
    workspaceId: options.workspaceId || "ws_0123456789abcdef0123456789abcdef",
    makeTitle(value) { return String(value || "New chat").slice(0, 34); },
    refreshMemoryStatus() {},
    openSession() {},
    newChat() {},
    renderChatList() {}
  };
  vm.runInNewContext(helperSource, sandbox, { filename: "static/app.js#backup-helpers" });
  return {
    api: sandbox.__aarohiBackupTestApi,
    sandbox,
    values,
    getLastBlob: () => lastBlob
  };
}

function backupPayload(overrides = {}) {
  return {
    app: "Aarohi AI",
    version: 2,
    exportedAt: "2026-12-01T00:00:00.000Z",
    memory: "restored memory",
    sessions: [{
      id: "backup-session",
      title: "Backup chat",
      updatedAt: 10,
      messages: [{ role: "user", content: "Hello from backup" }]
    }],
    workspace: { "notes.txt": "Restored workspace content" },
    ...overrides
  };
}

test("backup carries the cloud workspace identity across devices", async () => {
  const source = createHarness({ workspaceId: "ws_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" });
  source.api.exportAarohiBackup();
  const blob = source.getLastBlob();
  const html = await blob.text();
  assert.match(html, /"workspaceId":"ws_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"/);

  const target = createHarness({ workspaceId: "ws_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb" });
  await target.api.importAarohiBackup(blob);
  assert.equal(target.sandbox.workspaceId, "ws_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa");
  assert.equal(target.values.get("aarohi_workspace_id"), "ws_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa");
});

test("HTML export round-trips chats, memory and workspace", async () => {
  const source = createHarness({
    storage: { aarohi_workspace_files_v1: JSON.stringify({ "notes.txt": "line one <tag> & line two" }) },
    sessions: [{
      id: "session-1",
      title: "My chat",
      updatedAt: 5,
      messages: [{ role: "user", content: "Hello <script>alert(1)</script>" }]
    }],
    memory: "Remember this"
  });
  source.api.exportAarohiBackup();
  const htmlBlob = source.getLastBlob();
  assert.ok(htmlBlob, "export should create a downloadable HTML blob");
  const html = await htmlBlob.text();
  assert.match(html, /&lt;script&gt;/, "readable chat content must be HTML-escaped");

  const target = createHarness();
  await target.api.importAarohiBackup(htmlBlob);
  assert.equal(target.sandbox.savedMemory, "Remember this");
  assert.equal(target.sandbox.sessions[0].id, "session-1");
  assert.deepEqual(JSON.parse(target.values.get("aarohi_workspace_files_v1")), {
    "notes.txt": "line one <tag> & line two"
  });
});

test("legacy JSON backup without workspace preserves existing workspace", async () => {
  const existing = { "keep.txt": "do not erase" };
  const harness = createHarness({
    storage: { aarohi_workspace_files_v1: JSON.stringify(existing) }
  });
  const legacy = backupPayload({ version: 1, workspace: undefined });
  delete legacy.workspace;
  await harness.api.importAarohiBackup(new Blob([JSON.stringify(legacy)]));
  assert.deepEqual(JSON.parse(harness.values.get("aarohi_workspace_files_v1")), existing);
});

test("invalid workspace data is rejected before chats or memory change", async () => {
  const originalSessions = [{ id: "existing", messages: [] }];
  const originalWorkspace = { "keep.txt": "existing file" };
  const harness = createHarness({
    storage: {
      aarohi_chat_sessions_v1: JSON.stringify(originalSessions),
      aarohi_saved_memory: "old memory",
      aarohi_workspace_files_v1: JSON.stringify(originalWorkspace)
    },
    sessions: originalSessions,
    memory: "old memory"
  });
  const invalid = backupPayload({ workspace: { "../outside.txt": "not allowed" } });
  await assert.rejects(
    harness.api.importAarohiBackup(new Blob([JSON.stringify(invalid)])),
    /simple filename/
  );
  assert.deepEqual(JSON.parse(harness.values.get("aarohi_chat_sessions_v1")), originalSessions);
  assert.equal(harness.values.get("aarohi_saved_memory"), "old memory");
  assert.deepEqual(JSON.parse(harness.values.get("aarohi_workspace_files_v1")), originalWorkspace);
  assert.equal(harness.sandbox.savedMemory, "old memory");
  assert.equal(harness.sandbox.sessions[0].id, "existing");
});

test("storage failure rolls back backup sections and keeps UI state unchanged", async () => {
  const originalSessions = [{ id: "existing", messages: [] }];
  const originalWorkspace = { "keep.txt": "existing file" };
  const harness = createHarness({
    storage: {
      aarohi_chat_sessions_v1: JSON.stringify(originalSessions),
      aarohi_saved_memory: "old memory",
      aarohi_workspace_files_v1: JSON.stringify(originalWorkspace)
    },
    sessions: originalSessions,
    memory: "old memory",
    failSet: (key, value) => key === "aarohi_workspace_files_v1" && value.includes("new.txt")
  });
  const incoming = backupPayload({ workspace: { "new.txt": "new file" } });
  await assert.rejects(
    harness.api.importAarohiBackup(new Blob([JSON.stringify(incoming)])),
    /simulated storage quota failure/
  );
  assert.deepEqual(JSON.parse(harness.values.get("aarohi_chat_sessions_v1")), originalSessions);
  assert.equal(harness.values.get("aarohi_saved_memory"), "old memory");
  assert.deepEqual(JSON.parse(harness.values.get("aarohi_workspace_files_v1")), originalWorkspace);
  assert.equal(harness.sandbox.savedMemory, "old memory");
  assert.equal(harness.sandbox.sessions[0].id, "existing");
});

test("workspace parser accepts natural read download and delete phrasing", () => {
  const harness = createHarness();
  assert.equal(JSON.stringify(harness.api.parseWorkspaceCommand("Read the file notes.txt")),
    JSON.stringify({ method: "READ", name: "notes.txt" }));
  assert.equal(JSON.stringify(harness.api.parseWorkspaceCommand("Download the file notes.txt")),
    JSON.stringify({ method: "DOWNLOAD", name: "notes.txt" }));
  assert.equal(JSON.stringify(harness.api.parseWorkspaceCommand("Delete the file notes.txt")),
    JSON.stringify({ method: "DELETE", name: "notes.txt" }));
});

test("browser-local workspace CRUD validates and verifies saved content", async () => {
  const harness = createHarness();
  const command = harness.api.parseWorkspaceCommand("Create file notes.txt: Aarohi workspace test");
  assert.equal(command.method, "PUT");
  assert.match(await harness.api.runWorkspaceCommand(command), /Saved and verified notes.txt/);
  assert.match(await harness.api.runWorkspaceCommand({ method: "READ", name: "notes.txt" }), /Aarohi workspace test/);
  assert.match(await harness.api.runWorkspaceCommand({ method: "GET" }), /notes.txt/);
  assert.match(await harness.api.runWorkspaceCommand({ method: "DELETE", name: "notes.txt" }), /Deleted notes.txt/);
  await assert.rejects(
    harness.api.runWorkspaceCommand({ method: "PUT", body: { name: "large.txt", content: "x".repeat(16_385) } }),
    /Maximum size is 16 KB/
  );
});


const routeStart = appSource.indexOf("function chooseRoute(message)");
const routeEnd = appSource.indexOf("\nasync function postJson", routeStart);
assert.ok(routeStart >= 0 && routeEnd > routeStart, "message routing function must remain available");
const routeContext = {};
vm.runInNewContext(appSource.slice(routeStart, routeEnd) + "\nglobalThis.chooseRoute = chooseRoute;", routeContext);

test("ordinary explanatory and how-to questions stay in chat", () => {
  for (const prompt of [
    "What is a search engine?",
    "How do I build a website?",
    "Explain how to create a database.",
    "What does a project manager plan?"
  ]) {
    assert.equal(routeContext.chooseRoute(prompt), "chat", prompt);
  }
});

test("explicit research and action requests use the agent", () => {
  for (const prompt of [
    "Search for recent AI chip news.",
    "Find information about the Philippines typhoon.",
    "Build a portfolio website for me.",
    "Can you create a study planner?"
  ]) {
    assert.equal(routeContext.chooseRoute(prompt), "agent", prompt);
  }
});
