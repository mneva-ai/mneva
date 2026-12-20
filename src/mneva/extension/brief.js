// The profile kept in this browser, for people who have not installed the
// mneva program. Loaded by the service worker (importScripts) and by the
// extension pages. Everything here copies src/mneva/brief.py and
// src/mneva/profile.py so the brief reads the same either way;
// tests/unit/test_extension_brief.py keeps the copies equal.

// The same sentence brief.py puts on top.
const BRIEF_HEADER = "About me (from my mneva profile). Use this background when relevant; no need to repeat it back.";
const BRIEF_CHARS = 4000;
// The host refuses requests over 64 KB; Chinese text is 3 bytes a character.
const PROFILE_MAX_CHARS = 16000;
const PROFILE_KEY = "profile";

// PROFILE_TEMPLATE and PROFILE_TEMPLATE_ZH in src/mneva/setup.py.
const PROFILE_TEMPLATES = {
  en: "## Who I am\nRole, field, the languages you want answers in.\n\n## What I'm working on\nCurrent projects, one line each.\n\n## Tools I use\nWhich AI tools you use, and what you use each one for.\n\n## How I want AI to work with me\nTone, how much to explain, what it should never do.\n\n## Style for video and image tools\nLook, pacing, references, brand rules.\n\n## Current priorities\nWhat matters this month.\n",
  zh: "## 我是谁\n职业、所在行业、希望 AI 用什么语言回答。\n\n## 我在忙什么\n手头的项目，每个一行。\n\n## 我用的工具\n用哪些 AI 工具，各自用来做什么。\n\n## 希望 AI 怎么配合我\n语气、解释到什么程度、哪些事绝对不要做。\n\n## 视频和图片工具的风格\n画面风格、节奏、参考、品牌要求。\n\n## 这个月的重点\n现在最要紧的事。\n",
};

function profileTemplate(uiLanguage) {
  return String(uiLanguage || "").startsWith("zh") ? PROFILE_TEMPLATES.zh : PROFILE_TEMPLATES.en;
}

// profile.parse_sections: "## " starts a section; text above the first is
// dropped. Python's strip() and JS trim() agree on the whitespace that
// matters here.
function parseSections(markdown) {
  const sections = [];
  for (const line of String(markdown).replace(/\r\n?/g, "\n").split("\n")) {
    if (line.startsWith("## ")) sections.push({ heading: line.slice(3).trim(), lines: [] });
    else if (sections.length) sections[sections.length - 1].lines.push(line);
  }
  return sections.map(({ heading, lines }) => ({ heading, text: lines.join("\n").trim() }));
}

// A section still holding only its template hint counts as empty.
const PROFILE_HINTS = Object.fromEntries(
  Object.values(PROFILE_TEMPLATES).flatMap((t) => parseSections(t).map((s) => [s.heading, s.text])),
);

// profile.filled_sections, repeated headings numbered the same way.
function filledSections(markdown) {
  const seen = {};
  const filled = [];
  for (const section of parseSections(markdown)) {
    if (!section.heading || !section.text || section.text === PROFILE_HINTS[section.heading]) continue;
    seen[section.heading] = (seen[section.heading] || 0) + 1;
    const heading = seen[section.heading] > 1 ? `${section.heading} (${seen[section.heading]})` : section.heading;
    filled.push({ heading, text: section.text });
  }
  return filled;
}

// Python counts characters, JS strings count UTF-16 units; count like Python.
const charCount = (text) => [...text].length;

// brief.render_brief: whole sections only. One that does not fit is skipped,
// never cut, because a cut preference can say the opposite of the whole one.
function renderBrief(markdown, maxChars = BRIEF_CHARS) {
  const parts = [BRIEF_HEADER];
  let used = charCount(BRIEF_HEADER);
  for (const { heading, text } of filledSections(markdown)) {
    const body = `## ${heading}\n${text}`;
    const cost = 2 + charCount(body);
    if (used + cost > maxChars) continue;
    parts.push(body);
    used += cost;
  }
  return parts.length > 1 ? parts.join("\n\n") : "";
}

// Pages only (needs a document). A Blob link needs no download permission.
function downloadProfile(markdown) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([markdown], { type: "text/markdown;charset=utf-8" }));
  link.download = "mneva-profile.md";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}
