# p1-claude-plugin: mneva as a Claude plugin

Status: spec written 2026-12-18 after the founder agreed ("同意") to the recommendation below. Same day the founder decided Open decision 1 (option A, "1 按建议") and decision 2 (build now, "2 现在做"); built on branch feat/claude-plugin. Decisions 3 and 4 still open. Nothing submitted.

## Build findings (2026-12-18)

- Real `claude` CLI 2.1.352 in a throwaway `CLAUDE_CONFIG_DIR`: `claude plugin marketplace add <repo>` and `claude plugin install mneva@mneva` work; `claude plugin list --json` reports `{"id": "mneva@mneva", "scope": "user", "enabled": true, ...}`; `claude mcp get mneva` sees only the user-scope entry, never the plugin's server. Setup's dedupe uses exactly these.
- `claude plugin validate --strict` passes; it asked for a one-step install line in the README, added.
- End to end through `claude -p --plugin-dir` with the real pinned command: server connected, `get_status` answered with client `claude-plugin`.
- **First start may time out (observed once, not yet measured).** uvx installs 56 packages on the first start: 29.5 s when run by hand, 3.7 s once cached. The first `claude -p --max-turns 1` session reported the server as failed and Claude Code then skipped it for 15 minutes; that short session may itself have cut the download off. To measure: a cold start in the sandbox with a session that stays open. README and skill already tell the user to restart or reconnect in `/mcp`. If a normal cold start fails, that breaks the zero-config rule and reopens decision 1 (A against C).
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

## Open decisions (founder)

1. **Launch command.** A (recommended): `uvx --from mneva==X.Y.Z mneva-mcp`, real one-click for anyone with uv. Risk: the checklist says "If your organization has Verified status, a plugin can run packages from npm or PyPI", so without Verified status the portal may block or hold it; only the portal's Validate step can tell, local validation runs fewer checks. B: vendor a tiny `server.py` plus `pyproject.toml` and `uv.lock` pinning mneva, run with `uv run --frozen` (the checklist's own Python example); held for a reviewer, same uv requirement. C (fallback): run the user's installed `mneva-mcp`, so the plugin is a listing plus skill and the user installs mneva from mneva.org first; adds nothing over `mneva setup` except discovery. Recommendation: build A, and if the portal blocks it, switch to B, then C.
2. **Queue placement.** 12/08 says ease items first; the extension profile editor is an ease item still waiting for a go. The plugin is small (about a day plus a sandbox check) and reaches the main-line users (Claude Code). Recommendation: build right after 0.12.0 ships, before the profile editor spec.
3. **Directory or own marketplace first.** Recommendation: own marketplace first (works the day it merges, no review), a week of dogfooding, then the founder submits at claude.ai/directory/manage (needs the founder's login and paid plan; nothing is submitted without the founder's yes).
4. **Chat wording.** The module 2 text tells Chat users to use the browser extension. Confirm that is the message, since the directory page will show mneva to Chat users who cannot use its memory. It is in the skill, so merging the build ships it unless changed.
5. **Which copy wins when versions differ** (added 2026-12-18). Today the plugin wins in Claude Code and the installed CLI serves Codex, Claude desktop and the browser, all on one `~/.mneva`. A user who upgrades the CLI but not the plugin (or the reverse) runs two versions on the same files, including two daily learn runs with different rules. Options: keep it (the pin moves with each release, so skew is short), or let the plugin step back when a newer local mneva is installed. Recommendation: keep it for now and measure, since both versions read the same Markdown and the index rebuilds.

## Out of scope

- ChatGPT and OpenAI plugins directory: needs a public MCP server (same cloud question). Follow-up: check whether OpenAI accepts a local-server plugin for Codex.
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
