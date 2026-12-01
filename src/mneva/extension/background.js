// Talks to the mneva native host that `mneva setup` registers. The host only
// renders the profile brief; nothing here touches the network.
const HOST = "org.mneva.brief";
const BRIEF_CHARS = 4000;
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

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message && message.type === "get_brief") {
    askHost({ type: "get_brief", max_chars: BRIEF_CHARS }).then(async (reply) => {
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
  const reply = await askHost({ type: "get_brief", max_chars: BRIEF_CHARS });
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
  // Someone who found the extension in a store first has no mneva program
  // yet. The start page is part of the extension, so this opens nothing on
  // the network.
  if (reason === "install") {
    const reply = await askHost({ type: "ping" });
    if (!reply.ok && reply.error === "not_installed") {
      await chrome.tabs.create({ url: chrome.runtime.getURL("start.html") });
    }
  }
});

chrome.runtime.onStartup.addListener(async () => {
  await reloadIfUpdated(await askHost({ type: "ping" }));
});
