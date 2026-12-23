const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "..", "static", "app.js"), "utf8");
const start = source.indexOf("function cloudProfileMatchesSnapshot(");
const end = source.indexOf("\nfunction syncCloudProfile()", start);
assert.ok(start >= 0 && end > start, "cloud profile verification helper must exist");

const sandbox = {};
vm.runInNewContext(
  source.slice(start, end) + "\nglobalThis.__verify = cloudProfileMatchesSnapshot;",
  sandbox,
  { filename: "static/app.js#cloudProfileMatchesSnapshot" }
);

test("cloud profile read-back accepts an exact durable round trip", () => {
  const snapshot = {
    memory: "Remember this",
    sessions: [{
      id: "chat-1",
      title: "Test chat",
      updatedAt: 123,
      messages: [{ role: "user", content: "Hello" }],
      apiHistory: [{ role: "assistant", content: "Hi" }],
    }],
  };
  const stored = { ...snapshot, storage: "turso", temporary: false };
  assert.equal(sandbox.__verify(snapshot, stored), true);
});

test("cloud profile read-back rejects missing, temporary, or changed data", () => {
  const snapshot = { memory: "Remember this", sessions: [] };
  assert.equal(sandbox.__verify(snapshot, { ...snapshot, storage: "turso", temporary: false, sessions: [{ id: "missing" }] }), false);
  assert.equal(sandbox.__verify(snapshot, { ...snapshot, storage: "memory", temporary: true }), false);
  assert.equal(sandbox.__verify(snapshot, { ...snapshot, storage: "turso", temporary: false, memory: "wrong" }), false);
});

test("cloud profile sync writes and then reads the profile back", () => {
  const syncStart = source.indexOf("function syncCloudProfile()");
  const loadStart = source.indexOf("\nasync function loadCloudProfile()", syncStart);
  const sync = source.slice(syncStart, loadStart);
  assert.match(sync, /method: "PUT"/);
  assert.match(sync, /method: "GET"/);
  assert.match(sync, /cloudProfileMatchesSnapshot\(snapshot, verified\)/);
});

test("remember and save-history commands distinguish local saves from cloud verification", () => {
  const rememberStart = source.indexOf('match = text.match(/^(?:please\\s+)?remember');
  const historyStart = source.indexOf('if (/^(?:please\\s+)?(?:save|store)\\s+this\\s+conversation');
  assert.ok(rememberStart >= 0 && historyStart > rememberStart);
  const rememberBranch = source.slice(rememberStart, source.indexOf('if (/^(?:what do you remember', rememberStart));
  const historyBranch = source.slice(historyStart, source.indexOf('if (/^(?:import|restore)', historyStart));
  assert.match(rememberBranch, /cloudProfileEnabled/);
  assert.match(rememberBranch, /Cloud sync is being verified in the background/);
  assert.match(historyBranch, /cloudProfileEnabled/);
  assert.match(historyBranch, /cloud sync is being verified in the background/i);
});
