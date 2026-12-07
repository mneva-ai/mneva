const SITES = {
  "chatgpt.com": "ChatGPT",
  "claude.ai": "Claude",
  "gemini.google.com": "Gemini",
  "grok.com": "Grok",
  "chat.deepseek.com": "DeepSeek",
  "www.doubao.com": chrome.i18n.getMessage("siteDoubao"),
  "www.kimi.com": "Kimi (kimi.com)",
  "www.kimi.ai": "Kimi (kimi.ai)",
};
const t = (key, ...subs) => chrome.i18n.getMessage(key, subs);

for (const el of document.querySelectorAll("[data-i18n]")) el.textContent = t(el.dataset.i18n);

async function showStatus() {
  const status = document.getElementById("status");
  const reply = await chrome.runtime.sendMessage({ type: "ping" });
  if (reply && reply.ok) {
    status.textContent = t("statusConnected", reply.version);
    status.className = "ok";
    // An older mneva program cannot render the settings text; the rest of
    // the popup still works with it.
    if ((reply.supports || []).includes("settings_text")) document.getElementById("settings").hidden = false;
    return;
  }
  status.textContent = (reply && reply.message) || t("statusNoReply");
  status.className = "bad";
  if (reply && reply.error === "not_installed") {
    const link = document.createElement("a");
    link.href = chrome.runtime.getURL("start.html");
    link.target = "_blank";
    link.textContent = t("statusHowTo");
    status.append(link);
  }
}

function ago(at) {
  const minutes = Math.round((at - Date.now()) / 60000);
  const format = new Intl.RelativeTimeFormat(chrome.i18n.getUILanguage(), { numeric: "auto" });
  if (minutes > -60) return format.format(minutes, "minute");
  if (minutes > -60 * 24) return format.format(Math.round(minutes / 60), "hour");
  return format.format(Math.round(minutes / (60 * 24)), "day");
}

async function showSites() {
  const { disabled = {} } = await chrome.storage.sync.get("disabled");
  const results = await chrome.storage.local.get(Object.keys(SITES).map((host) => `status:${host}`));
  const container = document.getElementById("sites");
  for (const [host, name] of Object.entries(SITES)) {
    const row = document.createElement("div");
    row.className = "site";
    const label = document.createElement("label");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = !disabled[host];
    box.addEventListener("change", async () => {
      const current = (await chrome.storage.sync.get("disabled")).disabled || {};
      current[host] = !box.checked;
      await chrome.storage.sync.set({ disabled: current });
    });
    label.append(box, ` ${name}`);
    row.append(label);
    const last = results[`status:${host}`];
    if (last) {
      const note = document.createElement("small");
      const found = last.result === "inserted";
      note.textContent = t(found ? "siteInserted" : "siteNoComposer", ago(last.at));
      if (!found) note.className = "bad";
      row.append(note);
    }
    container.append(row);
  }
}

const SETTINGS_MESSAGES = { no_room: "settingsNoRoom", broken_markers: "settingsBroken" };

async function fillSettings(button) {
  const result = document.getElementById("settings-result");
  result.className = "";
  result.textContent = t("settingsWorking");
  const reply = await chrome.runtime.sendMessage({ type: "fill_settings", site: button.dataset.site });
  if (reply && reply.ok) {
    // Showing the tab closes this popup; the page itself shows the text.
    await chrome.tabs.update(reply.tabId, { active: true });
    return;
  }
  if (reply && reply.copy) {
    try {
      await navigator.clipboard.writeText(reply.copy);
      result.textContent = t("settingsCopied");
    } catch {
      // Show the text to copy by hand rather than lose it.
      const box = document.createElement("textarea");
      box.readOnly = true;
      box.value = reply.copy;
      result.textContent = t("settingsCopyByHand");
      result.append(box);
      box.select();
      return;
    }
    setTimeout(async () => {
      if (reply.tabId !== undefined) await chrome.tabs.update(reply.tabId, { active: true });
      else await chrome.tabs.create({ url: reply.url });
    }, 2500);
    return;
  }
  result.className = "bad";
  const key = reply && SETTINGS_MESSAGES[reply.reason];
  result.textContent = key ? t(key) : (reply && reply.message) || t("statusNoReply");
  // A full field or broken markers are fixed on the page itself, so show the
  // tab that was opened in the background instead of leaving it hidden.
  if (reply && reply.tabId !== undefined) {
    setTimeout(() => chrome.tabs.update(reply.tabId, { active: true }), 4000);
  }
}

for (const button of document.querySelectorAll("#settings button")) {
  button.addEventListener("click", () => fillSettings(button));
}

showStatus();
showSites();
