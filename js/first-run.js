/**
 * Song Shape M1 — first-run "What gets installed" screen.
 * Shown once until the user continues. Writes nothing to storage until then.
 * Does not fetch or download anything; the model fetch is a local script.
 * Hidden automatically for ?demo=1 so existing checks keep working.
 */
(function (global) {
  "use strict";
  var STORAGE_KEY = "songshape-what-gets-installed-v1";
  var TITLE = "What gets installed";

  function hasDemoQuery() {
    try {
      return /(?:^|[?&])demo=1(?:&|$)/.test(String(global.location && global.location.search || ""));
    } catch (e) {
      return false;
    }
  }

  function hasSeen(storage) {
    try {
      return !!(storage || global.localStorage).getItem(STORAGE_KEY);
    } catch (e) {
      return false;
    }
  }

  function markSeen(storage) {
    (storage || global.localStorage).setItem(STORAGE_KEY, "1");
  }

  function shouldShow(opts) {
    opts = opts || {};
    if (opts.demo || hasDemoQuery()) return false;
    if (hasSeen(opts.storage)) return false;
    return true;
  }

  function bind(root, opts) {
    if (!root) return;
    var btn = root.querySelector("#btn-first-run-continue");
    var reopen = (opts && opts.reopen) || global.document.getElementById("btn-what-gets-installed");
    function hide() {
      root.hidden = true;
    }
    function show() {
      root.hidden = false;
      if (btn) btn.focus();
    }
    if (shouldShow(opts)) show();
    else hide();
    if (btn) {
      btn.addEventListener("click", function () {
        try { markSeen(opts && opts.storage); } catch (e) { /* private mode: just close */ }
        hide();
      });
    }
    if (reopen) {
      reopen.addEventListener("click", function (ev) {
        if (ev && ev.preventDefault) ev.preventDefault();
        show();
      });
    }
  }

  function init() {
    if (!global.document || typeof global.document.getElementById !== "function") return;
    bind(global.document.getElementById("first-run-install"));
  }

  var api = {
    STORAGE_KEY: STORAGE_KEY,
    TITLE: TITLE,
    shouldShow: shouldShow,
    hasSeen: hasSeen,
    markSeen: markSeen,
    bind: bind,
    init: init
  };
  global.SS = global.SS || {};
  global.SS.firstRun = api;
  if (global.document && global.document.readyState === "loading") {
    global.document.addEventListener("DOMContentLoaded", init);
  } else if (global.document) {
    init();
  }
})(typeof window !== "undefined" ? window : globalThis);
