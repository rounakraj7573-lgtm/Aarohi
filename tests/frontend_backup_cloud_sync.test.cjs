const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const source = fs.readFileSync(path.join(__dirname, "..", "static", "app.js"), "utf8");
const importStart = source.indexOf("async function importAarohiBackup(file)");
const importEnd = source.indexOf("\nfunction makeTitle", importStart);
const workspaceStart = source.indexOf("async function runWorkspaceCommand(command)");
const workspaceEnd = source.indexOf("\nfunction ", workspaceStart + 10);
const syncStart = source.indexOf("function syncCloudProfile()");
const syncEnd = source.indexOf("\nasync function loadCloudProfile()", syncStart);

assert.ok(importStart >= 0 && importEnd > importStart, "backup import function must exist");
assert.ok(workspaceStart >= 0 && workspaceEnd > workspaceStart, "workspace command function must exist");
assert.ok(syncStart >= 0 && syncEnd > syncStart, "cloud profile sync function must exist");

const backupImport = source.slice(importStart, importEnd);
const workspace = source.slice(workspaceStart, workspaceEnd);
const profileSync = source.slice(syncStart, syncEnd);
const backupHandlerStart = source.indexOf('document.querySelector("#backup-file")?.addEventListener("change"');
const backupHandler = source.slice(backupHandlerStart, source.indexOf("\n});", backupHandlerStart) + 4);

test("backup restore immediately queues durable profile sync", () => {
  assert.match(backupImport, /if \(cloudProfileEnabled\) await syncCloudProfile\(\)/);
  assert.match(profileSync, /return cloudSyncQueue/);
});

test("backup restore immediately migrates workspace files and verifies each read-back", () => {
  assert.match(backupImport, /runWorkspaceCommand\(\{ method: "GET", requireCloud: true \}\)/);
  assert.match(workspace, /cloudIndex\.temporary !== false/);
  assert.match(workspace, /cloudIndex\.storage/);
  assert.match(workspace, /const verified = await cloudRequest\("GET", "\/api\/workspace\/files\/" \+ encodeURIComponent\(localName\)\)/);
  assert.match(workspace, /verified\.content !== localContent/);
});

test("backup restore cannot report cloud sync success when storage is unavailable", () => {
  assert.match(workspace, /command\.requireCloud === true/);
  assert.match(workspace, /Cloud storage is not currently reachable/);
  assert.match(backupImport, /Backup restored locally; cloud workspace sync is pending/);
  assert.match(backupHandler, /window\.alert\(result/);
});
