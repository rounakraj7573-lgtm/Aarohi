const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const appSource = fs.readFileSync(path.join(__dirname, "..", "static", "app.js"), "utf8");
const start = appSource.indexOf("function chooseRoute(message)");
const end = appSource.indexOf("async function postJson(path, body)", start);
assert.ok(start >= 0 && end > start, "chooseRoute must remain available in app.js");

const sandbox = {};
vm.runInNewContext(
  appSource.slice(start, end) + "\nglobalThis.__chooseRoute = chooseRoute;",
  sandbox,
  { filename: "static/app.js#chooseRoute" }
);
const chooseRoute = sandbox.__chooseRoute;

test("explicit research commands route to the agent", () => {
  const prompts = [
    "Search for AI news in Japan",
    "Search Japan",
    "Find information about black holes",
    "Look up the latest model release",
    "Research climate policy in Brazil",
    "Could you browse the web for recent news?",
    "Find 10 world news articles published in the last 7 days",
    "आज की खबर बताओ"
  ];
  for (const prompt of prompts) assert.equal(chooseRoute(prompt), "agent", prompt);
});

test("conceptual questions about search stay in ordinary chat", () => {
  const prompts = [
    "What is a search engine?",
    "Search engine kya hota hai?",
    "Explain how web search works",
    "How does internet browsing work?",
    "What does research mean?",
    "What is current electricity?",
    "Tell me about recent history of India",
    "Don't search the web; explain search engines from your knowledge",
    "Web search is not needed for this question"
  ];
  for (const prompt of prompts) assert.equal(chooseRoute(prompt), "chat", prompt);
});

test("time-sensitive facts and news route to the agent", () => {
  const prompts = [
    "Who is the current president of India?",
    "What is the latest AI model?",
    "What is today's weather in Delhi?",
    "Show me the latest news from Brazil",
    "What is the current USD to INR exchange rate?",
    "What is the current time in Tokyo?"
  ];
  for (const prompt of prompts) assert.equal(chooseRoute(prompt), "agent", prompt);
});

test("ordinary chat, math, Python and action routes remain intact", () => {
  assert.equal(chooseRoute("What is a black hole?"), "chat");
  assert.equal(chooseRoute("87543 × 2947 + 68392"), "agent");
  assert.equal(chooseRoute("Run Python: print(2 + 2)"), "code");
  assert.equal(chooseRoute("Create a simple HTML page"), "agent");
});
