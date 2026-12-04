#!/usr/bin/env node
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const assert = require("assert");
const ROOT = path.join(__dirname, "..");

const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
const js = fs.readFileSync(path.join(ROOT, "js/first-run.js"), "utf8");
const css = fs.readFileSync(path.join(ROOT, "css/app.css"), "utf8");

assert.match(html, /id="first-run-title">What gets installed</);
assert.match(html, /Kim Vocal 2/);
assert.match(html, /Kimberley Jensen/);
assert.match(html, /MIT/);
assert.match(html, /ac9b0614ab3cd7f77219e18ba494dfd93956c348/);
assert.match(html, /Hugging Face/);
assert.match(html, /Python 3\.10/);
assert.match(html, /NVIDIA/);
assert.match(html, /ffmpeg/);
assert.match(html, /LGPL/);
assert.match(html, /Slow on CPU/);
assert.match(html, /Continue to the CPU app/);
assert.match(html, /js\/first-run\.js/);
assert.doesNotMatch(html, /\b(tip|donation|buy[- ]?me[- ]?a[- ]?coffee)\b/i);
assert.doesNotMatch(html, /id=["'][^"']*(tip|donate|coffee)/i);
assert.match(html, /id="btn-what-gets-installed"/);
assert.match(css, /\.first-run-warn/);

function loadApi(search) {
  const store = {};
  const storage = {
    getItem: (k) => (Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null),
    setItem: (k, v) => { store[k] = String(v); },
    get keys() { return Object.keys(store); }
  };
  const sandbox = {
    window: { location: { search: search || "" }, document: { readyState: "complete" } },
    document: { readyState: "complete" },
    localStorage: storage,
    globalThis: {}
  };
  sandbox.window.document = sandbox.document;
  sandbox.globalThis = sandbox.window;
  vm.runInNewContext(js, sandbox);
  return { api: sandbox.window.SS.firstRun, storage };
}

const a = loadApi("");
assert.strictEqual(a.api.TITLE, "What gets installed");
assert.strictEqual(a.api.shouldShow({ storage: a.storage }), true);
assert.strictEqual(a.api.shouldShow({ demo: true, storage: a.storage }), false);
assert.strictEqual(a.api.shouldShow({ storage: a.storage, demo: false }), true);
const b = loadApi("?demo=1");
assert.strictEqual(b.api.shouldShow({ storage: b.storage }), false);
a.api.markSeen(a.storage);
assert.strictEqual(a.api.hasSeen(a.storage), true);
assert.strictEqual(a.api.shouldShow({ storage: a.storage }), false);
assert.deepStrictEqual(a.storage.keys, [a.api.STORAGE_KEY]);

console.log("ok  test_m1_firstrun");
