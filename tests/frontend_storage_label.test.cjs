const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const appSource = fs.readFileSync(path.join(__dirname, "..", "static", "app.js"), "utf8");
const start = appSource.indexOf("function cloudWorkspaceStorageDescription()");
const end = appSource.indexOf("function readLocalWorkspace()", start);
assert.ok(start >= 0 && end > start, "cloud storage description helper must exist");

const sandbox = {};
vm.runInNewContext(
  appSource.slice(start, end) + "\nglobalThis.__description = cloudWorkspaceStorageDescription;",
  sandbox,
  { filename: "static/app.js#cloudWorkspaceStorageDescription" }
);

test("cloud workspace confirmation uses provider-neutral wording", () => {
  assert.equal(sandbox.__description(), "connected cloud storage");
  assert.doesNotMatch(appSource, /in cloud PostgreSQL storage/);
});
