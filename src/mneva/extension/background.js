// Talks to the mneva native host that `mneva setup` registers. The host only
// renders the profile brief; nothing here touches the network. Without the
// program, the profile saved in this browser stands in (brief.js).
importScripts("brief.js");
const HOST = "org.mneva.brief";
// Lets the reply that carried the new version reach the page first.
const RELOAD_DELAY_MS = 1000;

// Message types this extension sends. A store install can be newer than the
// mneva program on the computer; `ping` lists what the program understands.
const NEEDS = ["ping", "get_brief"];
const MESSAGES = { not_installed: "statusNotInstalled", too_old: "statusTooOld", no_reply: "statusNoReply" };

function failure(error, detail) {
  return { ok: false, error, message: chrome.i18n.getMessage(MESSAGES[error]), detail };
}

// Chrome says "Specified native messaging host not found." when mneva was
// never set up, and "Access to the specified native messaging host is
// forbidden." when the registered host predates this extension's ID, which
// is what an older mneva looks like to a store install.
function hostFailure(error) {
  const detail = String((error && error.message) || error);
  if (/not found/i.test(detail)) return failure("not_installed", detail);
  if (/forbidden/i.test(detail)) return failure("too_old", detail);
  return failure("no_reply", detail);
}

async function askHost(message) {
  try {
    const reply = await chrome.runtime.sendNativeMessage(HOST, message);
    if (message.type === "ping" && reply && reply.ok) {
      const supports = reply.supports || [];
      if (!NEEDS.every((type) => supports.includes(type))) return failure("too_old", "supports");
    }
    return reply;
  } catch (error) {
    return hostFailure(error);
  }
}

// The program's profile wins whenever it has one. The copy saved in this
// browser counts when the program was never set up, and when it was just
// installed with an empty profile: chats keep their profile until the user
// saves the browser copy as Markdown files from the popup.
const USE_BROWSER_PROFILE = ["not_installed", "no_profile"];

async function getBrief() {
  const reply = await askHost({ type: "get_brief", max_chars: BRIEF_CHARS });
  if (reply.ok) return { ...reply, source: "host" };
  if (!USE_BROWSER_PROFILE.includes(reply.error)) return reply;
  const { [PROFILE_KEY]: saved } = await chrome.storage.local.get(PROFILE_KEY);
  const text = saved ? renderBrief(saved.markdown) : "";
  // hostError tells the popup the program is there with an empty profile.
  return text ? { ok: true, text, source: "browser", hostError: reply.error } : reply;
}

async function showStatus(reply) {
  await chrome.action.setBadgeText({ text: reply.ok ? "" : "!" });
  await chrome.action.setTitle({ title: reply.ok ? "mneva" : `mneva: ${reply.message}` });
}

// `mneva setup` refreshes the folder this extension was loaded from, but
// Chrome keeps running the files it loaded. The host reports the version in
// that folder; when it differs from ours, reload to pick up the new files.
async function reloadIfUpdated(reply) {
  const manifest = chrome.runtime.getManifest();
  const onDisk = reply && reply.extension_version;
  // A store install has no such folder and updates itself.
  if (manifest.update_url || !onDisk || onDisk === manifest.version) return;
  // Loaded from some other folder, the versions never match. Try once per
  // version: Chrome disables an extension that keeps reloading itself.
  const { reloadedFor } = await chrome.storage.local.get("reloadedFor");
  if (reloadedFor === onDisk) return;
  await chrome.storage.local.set({ reloadedFor: onDisk });
  setTimeout(() => chrome.runtime.reload(), RELOAD_DELAY_MS);
}

// Account settings reach every chat on the account, the phone apps included.
// The extension fills the field and the user's own Save click on the site is
// the acceptance; it never saves for them. ChatGPT checked on 2026-12-06:
// "More about you" on this page, empty by default, 1500 characters on free
// accounts (5000 on paid ones, per OpenAI's help page). Claude's settings
// page could not be inspected, so it gets copy and open instead of a fill.
const SETTINGS = {
  chatgpt: {
    url: "https://chatgpt.com/settings/personalization?instructions=chatgpt",
    field: "#chatgpt-personalization-more-about-you",
    maxChars: 1500,
  },
  claude: { url: "https://claude.ai/settings/general", field: null, maxChars: BRIEF_CHARS },
};
const FIELD_WAIT_MS = 20000;

// A closed tab or a page that never finishes loading must not leave the
// popup waiting; the caller falls back to copy and open.
const LOAD_WAIT_MS = 30000;

function waitForLoad(tabId) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      chrome.tabs.onUpdated.removeListener(done);
      reject(new Error("load timeout"));
    }, LOAD_WAIT_MS);
    function done(id, info) {
      if (id !== tabId || info.status !== "complete") return;
      clearTimeout(timer);
      chrome.tabs.onUpdated.removeListener(done);
      resolve();
    }
    chrome.tabs.onUpdated.addListener(done);
    // The load may have finished before the listener was added.
    chrome.tabs.get(tabId).then((tab) => tab.status === "complete" && done(tabId, tab), reject);
  });
}

// Runs in the page. These are single-page apps: the field appears some time
// after the load event.
async function readField(selector, waitMs) {
  const deadline = Date.now() + waitMs;
  for (;;) {
    const el = document.querySelector(selector);
    if (el && el.tagName === "TEXTAREA") return el.value;
    if (Date.now() >= deadline) return null;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
}

// Runs in the page. insertText keeps the site's own undo and change
// tracking; a tab in the background may refuse it, so fall back to the
// value setter plus an input event, which React-style pages also accept.
function fillField(selector, text) {
  const el = document.querySelector(selector);
  if (!el) return false;
  el.focus();
  el.select();
  document.execCommand("insertText", false, text);
  if (el.value !== text) {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value").set.call(el, text);
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }
  return el.value === text;
}

async function inPage(tabId, func, args) {
  const [{ result }] = await chrome.scripting.executeScript({ target: { tabId }, func, args });
  return result;
}

// The popup stays open while this runs in a background tab, so it can copy
// the fallback text: a service worker has no clipboard.
async function fillSettings(name) {
  const site = SETTINGS[name];
  if (!site) return { ok: false, reason: "bad_request" };
  const copyInstead = async (reason, tabId) => {
    const reply = await askHost({ type: "settings_text", current: "", max_chars: site.maxChars });
    if (!reply.ok) return { ok: false, reason: reply.error, message: reply.message, tabId, url: site.url };
    return { ok: false, reason, copy: reply.text, tabId, url: site.url };
  };
  if (!site.field) return copyInstead("no_adapter");
  const tab = await chrome.tabs.create({ url: site.url, active: false });
  try {
    await waitForLoad(tab.id);
    return (await fillTab(site, tab.id)) || copyInstead("no_field", tab.id);
  } catch (error) {
    // Not signed in, a closed tab, a changed page: the user can still paste.
    return copyInstead("error", tab.id);
  }
}

// Separate from opening the tab so the browser test can run it on a page it
// serves itself. Returns null when the field never showed up.
async function fillTab(site, tabId) {
  const current = await inPage(tabId, readField, [site.field, FIELD_WAIT_MS]);
  if (current === null) return null;
  const reply = await askHost({ type: "settings_text", current, max_chars: site.maxChars });
  if (!reply.ok) return { ok: false, reason: reply.error, message: reply.message, tabId };
  if (!(await inPage(tabId, fillField, [site.field, reply.text]))) return null;
  return { ok: true, tabId, records: reply.records, skipped: reply.skipped };
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message && message.type === "fill_settings") {
    fillSettings(message.site).then(sendResponse);
    return true;
  }
  if (message && message.type === "get_brief") {
    getBrief().then(async (reply) => {
      await showStatus(reply);
      sendResponse(reply);
      await reloadIfUpdated(reply);
    });
    return true; // keeps sendResponse alive for the async reply
  }
  if (message && message.type === "ping") {
    askHost({ type: "ping" }).then(sendResponse);
    return true;
  }
  // From the popup, once the program is installed and its profile is empty.
  if (message && message.type === "import_profile") {
    askHost({ type: "import_profile", markdown: message.markdown }).then(sendResponse);
    return true;
  }
  return false;
});

// Runs in the page: insert into whatever text field has focus.
function insertIntoFocused(text) {
  const el = document.activeElement;
  if (!el) return false;
  const editable =
    el.isContentEditable || el.tagName === "TEXTAREA" || (el.tagName === "INPUT" && el.type === "text");
  if (!editable) return false;
  el.focus();
  return document.execCommand("insertText", false, `${text}\n\n`);
}

chrome.commands.onCommand.addListener(async (command, tab) => {
  if (command !== "insert-profile" || !tab || tab.id === undefined) return;
  const reply = await getBrief();
  await showStatus(reply);
  if (reply.ok) {
    await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: insertIntoFocused,
      args: [reply.text],
    });
  }
  await reloadIfUpdated(reply);
});

// Chrome puts content scripts only into pages loaded after an install or a
// reload. AI tabs already open would stay without one until refreshed.
chrome.runtime.onInstalled.addListener(async ({ reason }) => {
  if (reason !== "install" && reason !== "update") return;
  for (const { matches, js } of chrome.runtime.getManifest().content_scripts) {
    for (const tab of await chrome.tabs.query({ url: matches })) {
      // A tab can close or navigate away meanwhile; nothing to do then.
      chrome.scripting.executeScript({ target: { tabId: tab.id }, files: js }).catch(() => {});
    }
  }
  // Someone who found the extension in a store first has no mneva program,
  // and needs none to start: the profile page lets them write it here. The
  // page is part of the extension, so this opens nothing on the network.
  if (reason === "install") {
    const reply = await askHost({ type: "ping" });
    if (!reply.ok && reply.error === "not_installed") {
      await chrome.tabs.create({ url: chrome.runtime.getURL("profile.html") });
    }
  }
});

chrome.runtime.onStartup.addListener(async () => {
  await reloadIfUpdated(await askHost({ type: "ping" }));
});
