// mneva.org page behaviour: OS tabs, copy buttons, and the demo chat.
// The page is complete without this file (every command is visible and the
// demo shows its final text); this only adds the interactive layer.
"use strict";

const TYPE_STEP_MS = 18; // with 2 characters per step, the sample profile fills in about 1.5 s
const STATUS_CLEAR_MS = 2000;

function detectOs() {
  const platform = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
  const ua = navigator.userAgent;
  if (/mac/i.test(platform) || /Macintosh/.test(ua)) return "mac";
  if (/linux/i.test(platform) && !/Android/.test(ua)) return "linux";
  return "win"; // Windows, and the default when the OS is unknown (DESIGN.md: OS tabs)
}

function setupTabs() {
  const tabs = [...document.querySelectorAll(".tab")];
  if (!tabs.length) return;
  const select = (tab, focus) => {
    for (const t of tabs) {
      const on = t === tab;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
    }
    if (focus) tab.focus();
  };
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => select(tab, false));
    tab.addEventListener("keydown", (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!step) return;
      e.preventDefault();
      select(tabs[(i + step + tabs.length) % tabs.length], true);
    });
  });
  select(tabs.find((t) => t.dataset.os === detectOs()) || tabs[0], false);
}

function setupCopy() {
  for (const button of document.querySelectorAll(".copy")) {
    const box = button.closest(".install, .phone");
    const status = box.querySelector(".status");
    const code = button.closest(".cmd") && button.closest(".cmd").querySelector("code");
    let timer;
    button.addEventListener("click", async () => {
      const text = button.dataset.copy || code.textContent;
      try {
        await navigator.clipboard.writeText(text);
        status.textContent = status.dataset.copied;
      } catch {
        // Clipboard blocked (http, old browser, permissions): select the text instead.
        if (code) getSelection().selectAllChildren(code);
        status.textContent = status.dataset.fallback;
      }
      clearTimeout(timer);
      timer = setTimeout(() => { status.textContent = ""; }, STATUS_CLEAR_MS);
    });
  }
}

function setupDemo() {
  const form = document.getElementById("you");
  const profile = document.getElementById("profile");
  const file = document.getElementById("file");
  if (!form || !profile || !file) return;

  const values = () => {
    const out = {};
    for (const input of form.elements) {
      if (input.name) out[input.name] = input.value.trim() || input.placeholder;
    }
    return out;
  };
  const fill = (template, v) => template.replace(/\{(\w+)\}/g, (_, key) => v[key] || "");

  const renderFile = (v) => {
    const line = (text, heading) => {
      const node = heading ? document.createElement("span") : document.createTextNode(text);
      if (heading) { node.className = "h"; node.textContent = text; }
      return node;
    };
    const like = fill(file.dataset.like, v);
    file.replaceChildren(
      line("---\nscope: profile\nlifespan: permanent\n---", true), line("\n"),
      line(file.dataset.about, true), line("\n" + fill(file.dataset.me, v) + "\n\n"),
      line(file.dataset.answers, true), line("\n" + like.charAt(0).toUpperCase() + like.slice(1)),
    );
  };

  let typing;
  const renderProfile = (animate) => {
    const text = fill(profile.dataset.template, values());
    clearInterval(typing);
    if (!animate) { profile.textContent = text; return; }
    // The one authored motion moment (DESIGN.md: Motion): the box fills once, like the extension does.
    const caret = document.createElement("span");
    caret.className = "caret";
    let shown = 0;
    typing = setInterval(() => {
      shown += 2;
      profile.replaceChildren(text.slice(0, shown));
      if (shown < text.length) profile.append(caret);
      else clearInterval(typing);
    }, TYPE_STEP_MS);
  };

  form.addEventListener("submit", (e) => e.preventDefault());
  form.addEventListener("input", () => { renderProfile(false); renderFile(values()); });
  renderProfile(!matchMedia("(prefers-reduced-motion: reduce)").matches);
}

setupTabs();
setupCopy();
setupDemo();
