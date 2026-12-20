// Writes the profile kept in this browser (brief.js has the format). One
// field per "## " section, so nobody has to type Markdown headings.
const t = (key, ...subs) => chrome.i18n.getMessage(key, subs);
const language = chrome.i18n.getUILanguage();

for (const el of document.querySelectorAll("[data-i18n]")) el.textContent = t(el.dataset.i18n);
document.documentElement.lang = language;
if (language.startsWith("zh")) document.getElementById("help").href = "https://mneva.org/zh/#help";

const form = document.getElementById("sections");
const result = document.getElementById("result");

function showResult(text, bad = false) {
  result.textContent = text;
  result.className = bad ? "notice bad" : "notice";
  result.hidden = false;
}

function showSections(markdown) {
  parseSections(markdown).forEach(({ heading, text }, i) => {
    const hint = PROFILE_HINTS[heading] || "";
    const label = document.createElement("label");
    label.htmlFor = `section-${i}`;
    label.textContent = heading;
    const box = document.createElement("textarea");
    box.id = `section-${i}`;
    box.dataset.heading = heading;
    box.placeholder = hint;
    box.value = text === hint ? "" : text;
    form.append(label, box);
  });
}

function currentMarkdown() {
  const sections = [...form.querySelectorAll("textarea")].map(
    (box) => `## ${box.dataset.heading}\n${box.value.trim()}`.trim(),
  );
  return `${sections.join("\n\n")}\n`;
}

async function save() {
  const markdown = currentMarkdown();
  if (charCount(markdown) > PROFILE_MAX_CHARS) {
    showResult(t("profileTooLong", String(PROFILE_MAX_CHARS)), true);
    return;
  }
  await chrome.storage.local.set({ [PROFILE_KEY]: { markdown, savedAt: Date.now() } });
  showResult(t(filledSections(markdown).length ? "profileSaved" : "profileSavedEmpty"));
  // A "!" from a chat opened before the first save would otherwise stay
  // until the next new chat.
  await chrome.action.setBadgeText({ text: "" });
  document.getElementById("pin").hidden = false;
}

document.getElementById("save").addEventListener("click", save);
document.getElementById("export").addEventListener("click", () => downloadProfile(currentMarkdown()));
form.addEventListener("submit", (event) => event.preventDefault());

(async () => {
  const { [PROFILE_KEY]: saved } = await chrome.storage.local.get(PROFILE_KEY);
  showSections(saved ? saved.markdown : profileTemplate(language));
  // Once the program has a profile, its Markdown files are what chats get.
  const reply = await chrome.runtime.sendMessage({ type: "get_brief" });
  document.getElementById("host-note").hidden = !(reply && reply.source === "host");
})();
