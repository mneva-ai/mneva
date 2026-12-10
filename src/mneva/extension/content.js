// Puts the mneva profile into the empty composer of a new conversation.
// Selectors verified on 2026-10-16 (Grok on 2026-10-17, Kimi logged out on 2026-11-29,
// Doubao logged in on 2026-12-10). DeepSeek is unverified (sign-in wall) and
// falls back to the largest visible text field.
(() => {
  const SITES = {
    "chatgpt.com": {
      // Signed out, the chat box is a plain textarea (checked 2026-12-01).
      composer: 'form .ProseMirror[contenteditable="true"], form textarea',
      // "/" and a GPT's or project's start page; "/c/<id>" is an existing chat.
      isNewChat: (url) => url.pathname === "/" || /^\/g\/[^/]+(\/project)?\/?$/.test(url.pathname),
    },
    "claude.ai": {
      composer: '[data-testid="chat-input"]',
      isNewChat: (url) => url.pathname === "/new",
    },
    "gemini.google.com": {
      composer: 'rich-textarea .ql-editor[contenteditable="true"]',
      isNewChat: (url) => /^\/app\/?$/.test(url.pathname),
    },
    "grok.com": {
      // A plain textarea first, swapped for a ProseMirror editor once the
      // app loads; the recheck after inserting covers the swap.
      composer: 'form .ProseMirror[contenteditable="true"], form textarea',
      isNewChat: (url) => url.pathname === "/",
    },
    "chat.deepseek.com": {
      composer: null,
      // "/" starts a chat; an existing one is "/a/chat/s/<id>".
      isNewChat: (url) => url.pathname === "/",
    },
    "www.doubao.com": {
      // A tiptap editor. Logged out, outside mainland China, the page is a
      // region-ban notice with no composer.
      composer: '[data-testid="chat_input_input"] [contenteditable="true"]',
      isNewChat: (url) => /^\/chat\/?$/.test(url.pathname),
    },
  };
  // Kimi's editor (Lexical) drops "\n" from inserted text, and turns a paste
  // over roughly 2000 characters into a file upload, so it gets the profile
  // line by line with a line break event in between (checked 2026-11-29 on
  // a 3500 character text). www.kimi.ai serves the same app as www.kimi.com
  // and does not redirect to it, so both are listed.
  const KIMI = {
    composer: '.chat-input-editor[contenteditable="true"]',
    // "/" starts a chat; an existing one is "/chat/<id>".
    isNewChat: (url) => url.pathname === "/",
    lineBreakEvents: true,
  };
  SITES["www.kimi.com"] = KIMI;
  SITES["www.kimi.ai"] = KIMI;
  // Counted from the end of the page load, not from the start: from outside
  // mainland China kimi.com took 27 s to show its chat box and 40 s to finish
  // loading (2026-11-29). Polling stops as soon as the box appears.
  const WAIT_FOR_COMPOSER_MS = 20000;
  const POLL_MS = 500;
  const RECHECK_MS = 1500;

  const site = SITES[location.hostname];
  if (!site) return;

  function visible(el) {
    const box = el.getBoundingClientRect();
    return box.width > 0 && box.height > 0;
  }

  function largestTextField() {
    const fields = [...document.querySelectorAll('textarea, [contenteditable="true"]')].filter(visible);
    fields.sort((a, b) => b.clientWidth * b.clientHeight - a.clientWidth * a.clientHeight);
    return fields[0] || null;
  }

  function findComposer() {
    if (!site.composer) return largestTextField();
    // ChatGPT keeps a hidden zero-size copy of the composer in the page after
    // "New chat", ahead of the visible one, so take the first visible match.
    return [...document.querySelectorAll(site.composer)].find(visible) || null;
  }

  function isEmpty(el) {
    const text = el.tagName === "TEXTAREA" ? el.value : el.innerText;
    return text.trim() === "";
  }

  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  async function waitForComposer() {
    let deadline = Date.now() + WAIT_FOR_COMPOSER_MS;
    for (;;) {
      const el = findComposer();
      if (el) return el;
      if (document.readyState !== "complete") deadline = Date.now() + WAIT_FOR_COMPOSER_MS;
      else if (Date.now() >= deadline) return null;
      await sleep(POLL_MS);
    }
  }

  function insert(composer, text) {
    composer.focus();
    if (!site.lineBreakEvents) {
      document.execCommand("insertText", false, `${text}\n\n`);
      return;
    }
    `${text}\n\n`.split("\n").forEach((line, i) => {
      if (i > 0) {
        composer.dispatchEvent(
          new InputEvent("beforeinput", { inputType: "insertLineBreak", bubbles: true, cancelable: true }),
        );
      }
      if (line) document.execCommand("insertText", false, line);
    });
  }

  // The popup shows this per site: the only sign, without any network
  // request, that a site changed its page and the profile stopped arriving.
  function recordResult(result) {
    chrome.storage.local.set({ [`status:${location.hostname}`]: { result, at: Date.now() } });
  }

  async function siteDisabled() {
    const { disabled = {} } = await chrome.storage.sync.get("disabled");
    return Boolean(disabled[location.hostname]);
  }

  let handledHref = null;

  async function maybeInsert() {
    const href = location.href;
    if (handledHref === href || !site.isNewChat(new URL(href))) return;
    handledHref = href; // claim it first: two polls must not both insert
    if (await siteDisabled()) return;
    const composer = await waitForComposer();
    if (!composer) {
      recordResult("no_composer");
      return;
    }
    if (!isEmpty(composer)) return;
    const reply = await chrome.runtime.sendMessage({ type: "get_brief" });
    // The user may have started typing or left while we waited.
    if (!reply || !reply.ok || location.href !== href || !isEmpty(composer)) return;
    insert(composer, reply.text);
    recordResult("inserted");
    // An app can swap the composer element right after navigating; check
    // once that the text is in the composer the user actually sees.
    await sleep(RECHECK_MS);
    const current = findComposer();
    if (current && current !== composer && location.href === href && isEmpty(current)) {
      insert(current, reply.text);
    }
  }

  // These sites are single-page apps: "New chat" changes the URL without a
  // page load, so watch the URL instead of relying on the initial run.
  let lastHref = null;
  const timer = setInterval(() => {
    // After the extension reloads, this copy is cut off from it for good.
    if (!chrome.runtime?.id) {
      clearInterval(timer);
      return;
    }
    if (location.href !== lastHref) {
      lastHref = location.href;
      handledHref = null;
      maybeInsert();
    }
  }, POLL_MS);
})();
