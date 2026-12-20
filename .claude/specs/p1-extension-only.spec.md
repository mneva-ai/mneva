# p1-extension-only: web users start with the extension alone

Status: spec, founder approved the plan on 2026-12-20. Code starts after this spec is merged.

## Problem

A web-only user today needs five steps, three of them in a terminal: paste the install command into PowerShell, open a new terminal, run `mneva profile` and write in Notepad, install the extension from the store, pin its icon. The browser extension cannot work alone, because it reads the profile only through the native host that `mneva setup` registers.

Evidence, from the 2026-12-16 web-user run in Windows Sandbox (memory `web-user-test-2026-12-14`):

- Install took 84 to 101 s and printed English only, with a PATH warning that first says the folder is missing and then that it is present.
- The sandbox has no Notepad, so `mneva profile` stopped at "Could not open an editor". A web user is stuck there.
- After the store install the icon was not pinned, while the site tells the user to click it.
- The store link replaced the mneva.org tab.

The founder asked on 2026-12-20 how mneva is used today and how to make it easiest for every user, and chose (in the Rule A question): web users may start with the extension alone, with the profile kept in the extension until the mneva program is installed.

## Solution

1. **Write the profile in the extension.** A new extension page shows the same six sections as `mneva profile` (`PROFILE_TEMPLATE` / `PROFILE_TEMPLATE_ZH` in `src/mneva/setup.py`), in the browser's UI language. It is saved as one Markdown text with the same `## ` headings in `chrome.storage.local`.
2. **One way to get the brief.** `background.js` asks the native host first. Only when the host is `not_installed`, or answers `no_profile` (the program was just installed and its profile is empty), does it build the brief from the extension's own profile. Without the second case, installing the program would blank every chat until the user found the import button (found in review, 2026-12-20). New-chat insertion, Alt+Shift+M and the popup all use this one function. A user who has the program, the founder included, sees no change.
3. **The brief is built the same way in JS.** Same `HEADER` sentence as `brief.py`, whole sections only, a section that does not fit is skipped and never cut, 4,000 characters. A section that still holds only the template's hint line counts as empty, as in `profile.filled_sections`.
4. **Onboarding without a terminal.** On install, when the host is `not_installed`, the extension opens the profile page instead of `start.html`. The install command moves to a section at the bottom: "Use Claude Code or Codex, or want the profile to keep itself current".
5. **Pin hint.** After the first save, the page shows how to pin the icon (the puzzle icon in the toolbar). Chrome has no API to pin an extension.
6. **Popup.** With no program but a saved profile: a neutral status "Using the profile saved in this browser", no red text and no "!" badge. Two buttons: "Edit profile" and "Export as Markdown" (a Blob download of `mneva-profile.md`, no new permission).
7. **Handoff (mneva 0.13.0).** A new host message `import_profile`, listed in `SUPPORTED_TYPES` so the extension knows whether the host understands it. When the program is installed and the user's Markdown profile is empty, the popup offers "Save this profile as Markdown files"; the import happens only on that click and reuses `profile.filled_sections` and `import_sections`. From then on the Markdown files win. The two copies are never merged automatically.
8. **Site, README, store text.** The web user's first step becomes "install the extension". The one-line install moves under "Use Claude Code or Codex, or want automatic updates". Store links open in a new tab.

### Why not the alternatives

- **Keep the terminal and smooth it** (Chinese output, editor in the extension, pin hint). Still asks a web user to open PowerShell first, the step they fear most. Rejected by the founder on 2026-12-20.
- **`chrome.storage.sync`.** It copies the profile to the user's Google or Microsoft account, which breaks "no mneva cloud, no account", and its per-item limit is about 8 KB.
- **The extension writes Markdown files itself.** A store extension cannot write to a chosen folder without the File System Access picker on every session; export plus the handoff covers the same need.
- **Automatic merge at handoff.** Two hand-written copies cannot be merged safely; the user would lose text without seeing it.

## User stories

- As a web-only user, I want to install one extension and write my profile in it, so that my next ChatGPT, Claude, Gemini, Grok, DeepSeek, Doubao or Kimi chat starts with it, without opening a terminal.
- As a web-only user, I want to export my profile as a Markdown file, so that it is mine and survives removing the extension.
- As a web-only user who later installs mneva for Claude Code, I want one click to turn the browser profile into my Markdown profile, so that I do not write it twice.
- As someone who already has the mneva program, I want nothing to change.

## Module breakdown

| Part | Responsibility |
|---|---|
| `extension/profile.html`, `profile.js` | Edit, save, export the browser profile; first-run welcome and pin hint; install command for later. |
| `extension/brief.js` (shared by background and pages) | Parse `## ` sections, drop empty ones, render the brief. Pure functions, no Chrome APIs. |
| `extension/background.js` | `getBrief()`: host first, browser profile on `not_installed`; badge; onInstalled opens the profile page. |
| `extension/popup.html`, `popup.js` | Status for the three states (connected, browser profile, nothing yet); edit, export, import buttons. |
| `native_host.py` | `import_profile` message (0.13.0). |
| `site/`, `README*.md` | Extension-first order for web users. |

## Interface design

- Storage: `chrome.storage.local` key `profile` = `{ "markdown": string, "savedAt": number }`. Quota for local is 10 MB; the profile is a few KB.
- Brief source in replies to content scripts: the reply gains `source: "host" | "browser"` so the popup can show which one is in use. Existing fields (`ok`, `text`, `error`, `message`) are unchanged.
- Host message, mneva 0.13.0: `{"type": "import_profile", "markdown": string}` returns `{"ok": true, "added": n}` or `{"ok": false, "error": "not_empty" | "bad_request"}`. The host refuses when the store already has profile records, so a click can never overwrite.
- The hint lines for "empty section" detection come from the same templates; a unit test keeps the JS copy and `setup.py` identical (headings, hints, `HEADER`).

## Acceptance criteria

1. With no native host registered, installing the extension opens the profile page in the browser's language (English or Chinese).
2. After saving at least one filled section, a new chat on a listed site gets the brief: `HEADER`, then the filled sections in page order, never a cut section, at most 4,000 characters.
3. Sections left at the hint line are not in the brief.
4. With no host and a saved profile, the popup shows the neutral status and no "!" badge; with no host and no profile it shows a "Write your profile" button.
5. Export downloads a `.md` file whose text equals the saved Markdown.
6. With a host that answers, the brief comes from the host even if a browser profile exists (unit and browser test).
7. The JS `HEADER`, headings and hint lines equal `brief.HEADER`, `PROFILE_TEMPLATE` and `PROFILE_TEMPLATE_ZH` (unit test).
8. mneva 0.13.0: `import_profile` on an empty store adds one record per filled section, and `mneva brief` then prints the same text the extension built; on a non-empty store it returns `not_empty` and changes nothing.
9. Existing browser tests keep passing; the test that expected `start.html` on install now expects the profile page.
10. Sandbox run with the unpacked extension and no program: write the profile, open logged-out ChatGPT, the chat starts with it.

## Out of scope

- ChatGPT and Claude account-settings fill without the program (`settings_text` is Python). Open decision 1.
- Learning from web chats (Release 2 of `p1-web-users`); it needs the program and an engine.
- Phone apps without the program.
- Any server, account or sync.

## Open decisions (founder)

1. Port `settings_text` to JS so extension-only users get the ChatGPT settings fill? Recommendation: not in this release; next extension version.
2. Chinese install output and the contradictory PATH warning (web-user finding 3): recommendation: yes, as its own small PR, independent of the extension.
3. Extension 0.6.0 goes to Chrome and Edge store review; Claude asks the founder before each upload.

## Risks

- Removing the extension deletes the browser profile. Mitigation: export button on the page and in the popup, and a line saying so.
- Two copies after the program is installed. Mitigation: host wins; import only into an empty store, only on a click.
- Store review time (Edge took weeks in November). Until approval, verification uses the unpacked extension.
- Differentiator 1 ("Markdown is the source of truth") is weaker for extension-only users: their profile is Markdown text in browser storage, exportable, but not a file until export or handoff. Recorded in the CLAUDE.md amendment of 2026-12-20.
