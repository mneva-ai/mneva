# p1-claude-plugin: mneva as a Claude plugin

Status: spec written 2026-12-18 after the founder agreed ("同意") to the recommendation below. Same day the founder decided Open decision 1 (option A, "1 按建议") and decision 2 (build now, "2 现在做"); built and merged as PR #68 (0108933). Decision 6 = (a) the same day. On 2026-12-18 the founder said to follow the recommendations ("继续仔细规划然后按照你的建议来"), which settles 3, 4 and 5 as recommended. The pin moves to 0.12.0 with the release. Nothing submitted to any directory.

## Build findings (2026-12-18)

- Real `claude` CLI 2.1.352 in a throwaway `CLAUDE_CONFIG_DIR`: `claude plugin marketplace add <repo>` and `claude plugin install mneva@mneva` work; `claude plugin list --json` reports `{"id": "mneva@mneva", "scope": "user", "enabled": true, ...}`; `claude mcp get mneva` sees only the user-scope entry, never the plugin's server. Setup's dedupe uses exactly these.
- `claude plugin validate --strict` passes; it asked for a one-step install line in the README, added.
- End to end through `claude -p --plugin-dir` with the real pinned command: server connected, `get_status` answered with client `claude-plugin`.
- **First start times out (measured in Windows Sandbox, 2026-12-18).** Clean sandbox, uv 0.14.0 and Claude Code 2.1.352 only, empty uv cache, folder trusted, `claude mcp list`: cold run failed after 31.0 s with "connection timed out after 30000ms"; second run connected in 17.3 s (the first run's downloads stayed cached); third run 2.5 s. uvx installs 56 packages. So every new user's first session has no mneva until they reconnect in `/mcp` or restart. This breaks the zero-config rule and reopens decision 1 (see decision 6).
- Sandbox, same day: `mneva setup` from the branch registered Claude Code without the plugin, removed that entry once the plugin was installed (`claude mcp get mneva` then lists only `plugin:mneva:mneva`), said "nothing to add" on a third run; `mneva uninstall --dry-run` listed `claude plugin uninstall mneva@mneva`. Criterion 4 and 5 pass. In the sandbox the installed plugin reported version "unknown" (folder source read-only); setup does not use the version.
- Until 0.12.0 ships, the pin is 0.11.1, which still has the Windows auto-learn crash fixed by PR #65 and no passage edits. With the plugin present, `mneva setup` hands Claude Code to that copy and removes the local entry, on the same `~/.mneva`. Do not announce the plugin, and the founder should not install or upload it on their own PC, before 0.12.0.
- claude.ai installs and uploads reach Claude Code with scope `synced` (seen in the founder's real `claude plugin list --json`); setup counts `user` and `synced`.

## Problem

The founder asked (2026-12-17) whether mneva can be listed in the Claude and ChatGPT plugin directories, for two goals at once: people discover and trust mneva there, and web and phone users get their profile without installing anything on their computer.

The two goals conflict under the current strategy:

- Both directories register one fixed public HTTPS address per listing (Claude connectors directory, OpenAI plugins directory). A per-user tunnel cannot be listed, so a zero-install listing means a mneva-run server.
- A phone reading the profile while the computer is off means a cloud copy of the profile.
- A mneva-run server needs accounts and OAuth, a privacy policy and liability for user data. That reverses "no account, no cloud" (differentiator 2) and the trust part of the moat, and for a user who installs nothing the Markdown, git and Obsidian differentiators do not exist. The 7/31 reversal already judged that line unwinnable against built-in memories and memmy.

Recommended and agreed: take the part of the exposure goal that fits the strategy, a Claude plugin with mneva's local MCP server. Leave zero-install for web and phone as a separate strategy question; this spec does not decide it.

## What a Claude plugin reaches (checked 2026-12-18)

From https://claude.com/docs/plugins/platform-support:

| Surface | Local MCP server (a command the app starts) | Skills |
|---|---|---|
| Chat: claude.ai web, the desktop app's chat, mobile | **Ignored** | Loads |
| Cowork (desktop app) | Loads when the Cowork session runs on the user's computer | Loads |
| Claude Code (terminal, IDE, desktop Code tab) | Loads | Loads |

So the plugin gives memory to Claude Code and local Cowork only. The founder's screenshot shows the Chat plugins page: a Chat user who installs mneva there gets the skill and no memory. (Correction: on 12/17 I told the founder the plugin reaches "Claude Code and the desktop app". That was wrong for the desktop app's chat.)

## Verified on the founder's PC (2026-12-18)

A throwaway plugin with an `.mcp.json` server named `mneva` (pointing at a scratch `MNEVA_HOME`), loaded with `claude --plugin-dir` in Claude Code 2.1.352, next to the founder's user-scope `mneva` from `mneva setup`. The session's init event listed both servers: `plugin:mneva:mneva` (source plugin) and `mneva` (source user). Plugin tools are named `mcp__plugin_mneva_mneva__<tool>`. Claude Code does not merge them, so a user with both gets two sets of six tools and two copies of the server instructions, which ask for `replay_context` once per conversation. Deduplication is mneva's job (module 3).

## Solution

### Files (in this repo)

```
.claude-plugin/marketplace.json      # marketplace "mneva", one plugin, source ./plugins/mneva
plugins/mneva/
  .claude-plugin/plugin.json         # name, displayName, version, description, author, homepage,
                                     # repository, license, keywords
  .mcp.json                          # {"mcpServers": {"mneva": {...}}}
  skills/mneva/SKILL.md              # what mneva is, how to use its tools, what to say when they are absent
  README.md                          # >= 40 words outside code; everything the plugin runs, sends, fetches
  LICENSE                            # copy of the repo license
```

The repo meets the directory's size rules (179 tracked files, about 7 MiB; binaries are PNG and WOFF2 only, which are allowed), so the plugin lives in a subfolder and is submitted with "Plugin path" `plugins/mneva`. No separate repo.

Users install with `claude plugin marketplace add mneva-ai/mneva` then `claude plugin install mneva@mneva`, or from the directory once listed.

### Module 1: the MCP server entry

Depends on Open decision 1. Recommended (option A):

```json
{"mcpServers": {"mneva": {
  "command": "uvx",
  "args": ["--from", "mneva==X.Y.Z", "mneva-mcp"],
  "env": {"MNEVA_MCP_CLIENT": "claude-plugin"}
}}}
```

- The pre-submission checklist requires launchers such as `uvx` to pin an exact version (`@latest` or no version blocks). `--from` is required (Common Mistake 2).
- `MNEVA_MCP_CLIENT=claude-plugin` so captured memories record where they came from (Claude Code and Cowork both run it, so `claude-code` would be wrong for Cowork).
- The store is the normal `~/.mneva`; no `MNEVA_HOME` override. A plugin user and a CLI user share one store.
- Requires `uv` on the user's computer. Without it the server fails to start; the README says so, and the skill covers the case (module 2).

### Module 2: the skill

`skills/mneva/SKILL.md`, loaded on every surface including Chat. Content:

- When mneva tools are present: call `replay_context(scope="profile")` once at the start (same as the server instructions), `search_memory` for specifics, `capture_memory` only when the user asks to remember something.
- When they are absent (Chat, or uv missing): say plainly that mneva's memory runs on the user's computer, works in Claude Code and Cowork there, and that on claude.ai web the mneva browser extension puts the profile into new chats; point to mneva.org. Never claim to remember anything.

No hooks. The server's own instructions already trigger `replay_context`, and hooks that run packages are held for review.

### Module 3: setup and uninstall stop the duplicate

- `mneva setup`: if the mneva plugin is installed and enabled in Claude Code, do not register the user-scope Claude Code server, and remove one that `mneva setup` registered earlier (same entry `mneva uninstall` already removes). Print one line saying Claude Code gets mneva from the plugin. Codex, Claude desktop and the browser host are unaffected.
- `mneva uninstall` (and `--dry-run`): list the plugin and print `claude plugin uninstall mneva@mneva`; do not run it (the user's Claude config is theirs).
- How to detect the plugin is to be checked at build time against the real CLI (candidates: `claude plugin list` output, the installed-plugins file under `~/.claude/plugins/`). Test with fake CLIs like the existing setup tests.

### Module 4: version sync

`plugin.json` `version` and the `mneva==X.Y.Z` pin are copies of `__version__`. The single source stays `src/mneva/__init__.py` (Common Mistake 1): a unit test fails when either copy differs, like `test_extension_version`, and the release PR bumps all three. The submission uses the GitHub push webhook so each release is re-validated; until a new version passes, the listing keeps the previous pin, which still exists on PyPI.

## Acceptance criteria

1. `claude plugin validate --strict plugins/mneva` and `claude plugin validate .` pass.
2. Unit tests: pin and plugin version equal `__version__`; `.mcp.json` pins an exact version; README has at least 40 words outside code blocks; LICENSE present; no `.DS_Store`, `Thumbs.db`, `desktop.ini`, symlinks or files over 256 KiB in `plugins/mneva`.
3. Clean Windows Sandbox with only uv and Claude Code: after `marketplace add` and `install`, a new Claude Code session's init event shows `plugin:mneva:mneva` connected; `replay_context` returns the empty-profile summary; a capture writes a Markdown file under `~/.mneva/store/`.
4. Same sandbox after also running the one-line install and `mneva setup`: the init event shows exactly one mneva server.
5. `mneva uninstall --dry-run` lists the plugin and the command to remove it.
6. Chat: the plugin zip uploaded to the founder's own claude.ai account (Add > Upload plugin); asking "what do you remember about me" gets the module 2 answer, no invented memory.
7. The developer portal's Validate step (run by the founder, logged in) shows no Block finding before anything is submitted.
8. pytest, ruff and mypy green in a fresh venv outside the repo (Common Mistake 9); CHANGELOG under Unreleased.

## Directory check (2026-12-26)

The founder uploaded the plugin zip (0.13.0) to claude.ai and ran Validate in the developer portal (claude.ai/directory/manage, repository path `plugins/mneva`, main @ 0256186). Nothing was submitted.

- Chat (criterion 6), partial: Claude used the skill, said the mneva tools were not available here and invented no mneva memory. It then answered from claude.ai's own account memory and left out the extension and mneva.org line. Fixed in the skill: the mneva points are given whenever the user asks what Claude remembers, and an answer from the platform's memory is labelled as such. Reaches users with the next release, since the plugin version moves with it.
- Validate (criterion 7), failed: 6 of 7 checks passed. Two Block findings: local (stdio) MCP servers are accepted only from Verified organizations, and a pinned uvx package is refused because the directory cannot confirm which Python code runs. One warning: no icon (`.claude-plugin/icon.png`, square, 512 to 2048 px). Notes: the local server does not run on claude.ai; the server environment sets a variable outside the directory's list.
- Verified status needs a paid plan and a proven domain, and an Anthropic person decides. Option B (vendored `uv run --frozen`) would still be held for review.
- **Decided 2026-12-26: pause the directory, stay on the own marketplace** (founder: "先按照你的建议吧"). Chat users are reached by the browser extension. Revisit only together: Verified status, a launch command the directory accepts, and an icon. A skill-only listing for exposure was considered and set aside (little use to users, and review may treat it as an ad).

## Open decisions (founder)

1. **Launch command.** A (recommended): `uvx --from mneva==X.Y.Z mneva-mcp`, real one-click for anyone with uv. Risk: the checklist says "If your organization has Verified status, a plugin can run packages from npm or PyPI", so without Verified status the portal may block or hold it; only the portal's Validate step can tell, local validation runs fewer checks. B: vendor a tiny `server.py` plus `pyproject.toml` and `uv.lock` pinning mneva, run with `uv run --frozen` (the checklist's own Python example); held for a reviewer, same uv requirement. C (fallback): run the user's installed `mneva-mcp`, so the plugin is a listing plus skill and the user installs mneva from mneva.org first; adds nothing over `mneva setup` except discovery. Recommendation: build A, and if the portal blocks it, switch to B, then C.
2. **Queue placement.** 12/08 says ease items first; the extension profile editor is an ease item still waiting for a go. The plugin is small (about a day plus a sandbox check) and reaches the main-line users (Claude Code). Recommendation: build right after 0.12.0 ships, before the profile editor spec.
3. **Directory or own marketplace first.** **Decided 2026-12-18: own marketplace first, a week of dogfooding after 0.12.0, then the founder submits** (founder: follow the recommendations). **Superseded 2026-12-26: Validate blocked the listing, directory paused (see Directory check).** Recommendation was: own marketplace first (works the day it merges, no review), a week of dogfooding, then the founder submits at claude.ai/directory/manage (needs the founder's login and paid plan; nothing is submitted without the founder's yes).
4. **Chat wording.** **Decided 2026-12-18: keep the module 2 text** (founder: follow the recommendations). The module 2 text tells Chat users to use the browser extension. Confirm that is the message, since the directory page will show mneva to Chat users who cannot use its memory. It is in the skill, so merging the build ships it unless changed.
5. **Which copy wins when versions differ** (added 2026-12-18). **Decided 2026-12-18: keep it and measure** (founder: follow the recommendations). Today the plugin wins in Claude Code and the installed CLI serves Codex, Claude desktop and the browser, all on one `~/.mneva`. A user who upgrades the CLI but not the plugin (or the reverse) runs two versions on the same files, including two daily learn runs with different rules. Options: keep it (the pin moves with each release, so skew is short), or let the plugin step back when a newer local mneva is installed. Recommendation: keep it for now and measure, since both versions read the same Markdown and the index rebuilds.
6. **The first-start timeout** (added 2026-12-18 after the sandbox run). **Decided 2026-12-18: (a)** ("6 按建议，照现在的方式发布"): ship as is, with the reconnect note in README and skill; (d) only if dogfooding shows people stuck. Options: (a) ship as is, README and skill tell the user to reconnect once; (b) make the server's first install small enough to finish well inside 30 s, by moving what the MCP server does not need (the model providers, the HTTP API) into optional extras, a packaging change that affects every install method; (c) switch to option C, the plugin runs an already installed mneva, so nothing downloads at start but the user installs mneva from mneva.org first. Each needs a measurement before it is chosen.
   Measured on the founder's PC the same day, empty uv cache and uv-managed Python downloaded too (as on a PC without Python): full `mneva==0.11.1` 48.5 s (56 packages); only what the MCP server imports (mcp, click, python-frontmatter, rank-bm25, sqlite-vec, httpx) 36.3 s (35 packages); Python alone 11.4 s. So (b) does not get under 30 s and is dropped. Docs (code.claude.com/docs/en/mcp, read 2026-12-18): no per-server startup timeout a plugin can set (`MCP_TIMEOUT` is the user's environment), and a stdio server's failed first connection is not retried; the user reconnects in `/mcp`, and for a plugin server new runs skip it for 15 minutes. A further option, not built: (d) a zero-dependency launcher that answers MCP at once and starts the real server when uv has finished, so the first session connects and tools work a minute later. More code to maintain; consider only if dogfooding shows people stuck on (a).

## Out of scope

- ChatGPT and the OpenAI plugin directory (checked 2026-12-18 in OpenAI's docs, after the founder showed chatgpt.com/plugins with Create plugin, Upload plugin archive and Add custom MCP server). mneva cannot be listed there today, for three reasons. (1) A public plugin's MCP server must be a stable public HTTPS URL, which means a mneva cloud. (2) A local (stdio) server is possible only as a Desktop only plugin, and "Local MCP submissions are limited to approved partners", reached through an OpenAI representative. (3) "Public submission of plugins that contain only skills is limited to selected publishers." What does work without a listing: a user can upload a plugin archive to their own account. One with a local server runs only in the ChatGPT desktop app, in threads that run locally; one with only skills also reaches ChatGPT on the web. Not built. Follow-ups: try a private upload of an Agent Plugins archive (root `plugin.json`, `mcp.json` with `"type": "stdio"`) in the ChatGPT desktop app on the founder's PC; and note for `p2-skill-export` that a profile skill uploaded to the user's own ChatGPT account would reach ChatGPT web without the extension, but goes stale until uploaded again.
- Any mneva-hosted server, account or OAuth; zero-install for web and phone. Separate strategy question if the founder wants it.
- Hooks, `bin/` (a plugin with `bin/` cannot be installed in Chat or Cowork at all).
- Follow-up note for `p2-skill-export`: skills load in Chat and Upload plugin is per account, so a profile skill could reach Chat without a server. Not built here.

## Sources

- https://claude.com/docs/plugins/platform-support
- https://claude.com/docs/plugins/pre-submission-checklist
- https://claude.com/docs/plugins/submit
- https://claude.com/docs/directory/publish
- https://code.claude.com/docs/en/plugins/publish
- https://code.claude.com/docs/en/plugins-reference
- https://code.claude.com/docs/en/plugin-marketplaces
- https://developers.openai.com/plugins/deploy/submission
- https://developers.openai.com/plugins/deploy/desktop-only
- https://developers.openai.com/plugins/build/plugins
- https://help.openai.com/en/articles/20001256-plugins-in-chatgpt
