const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const html = fs.readFileSync(path.join(__dirname, "..", "static", "index.html"), "utf8");

test("workspace copy accurately describes local-first cloud sync", () => {
  assert.match(
    html,
    /Chats and memory are saved locally and synced to cloud storage when connected\./
  );
  assert.doesNotMatch(
    html,
    /Chats and memory are stored on this device\./
  );
});
