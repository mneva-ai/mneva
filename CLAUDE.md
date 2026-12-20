# CLAUDE.md — mneva

## Quick Orient

- **What**: local-first memory substrate. Markdown files are the source of truth; SQLite is a rebuildable index.
- **Stack**: Python ≥3.11, hatchling build, `click` CLI, `fastapi`+`uvicorn` HTTP API, official `mcp` SDK (FastMCP), `rank-bm25` + `sqlite-vec` retrieval, `python-frontmatter` storage.
- **Main branch**: `main`. Ship via PR (see `## Shipping`).
- **Version**: single source is `src/mneva/__init__.py` (`[tool.hatch.version]` reads it). **Never** put a version in `pyproject.toml` — that drift caused the 0.2.1 bug.
- **Entry points**: `mneva` → `mneva.cli:app`, `mneva-mcp` → `mneva.mcp_server:main`.

## Directory Map

| Path | Role |
|---|---|
| `src/mneva/cli.py` | All 14 CLI commands. Largest file — check here first for user-facing behavior. |
| `src/mneva/store.py` | `Record` dataclass + Markdown read/write. The storage contract. |
| `src/mneva/indexer.py` | BM25 + sqlite-vec index. **Rebuildable** — never the source of truth. |
| `src/mneva/mcp_server.py` | MCP server, 6 tools. Second-largest surface. |
| `src/mneva/api.py` | FastAPI HTTP layer (`mneva serve`). |
| `src/mneva/providers/` | 4 LLM backends (anthropic, openai, google, openrouter) behind `base.py`. |
| `src/mneva/vault.py` | Obsidian vault two-way sync. |
| `src/mneva/{synth,distill,replay}.py` | synthesize / distill / replay features. |
| `docs/*.json`, `docs/*.md` | **User research + the 2026-05-25 strategy decision.** Read before any product-direction work. |

## Session Startup Procedure

Read these three, in order, then start. **Do not pre-explore the codebase.**

1. This file (`CLAUDE.md`)
2. `.claude/feature_list.json` — the prioritized queue
3. Last 30 lines of `.claude/claude-progress.txt`

## Current Strategy — READ BEFORE PROPOSING PRODUCT WORK

**Decided 2026-07-31.** History: 5/25 chose a non-technical beachhead → **7/31 reversed** after the `MemTensor/memmy-agent` competitive analysis. Full reasoning in `.claude/claude-progress.txt`. Do not re-propose the non-technical line without reading that entry first.

**Amended 2026-10-15 (extends 7/31, does not reverse it).** Same Markdown-owned memory, wider reach: one personal profile carried across every AI tool a heavy AI user runs. Claude Code / Codex are the hub, mneva's MCP supplies the profile, video and image tools are reached through their own MCPs (mneva integrates none of them). Target widens from developers to anyone who works through CLI agents daily, coder or not. The founder is the target user, so validation is dogfooding (`p0-dogfood-profile`), not outreach. Consumer-app work (desktop app, landing page, Reddit outreach) stays out. 2026-10-16: goal is all memory switchable to any mainstream tool; Claude web and ChatGPT need a public HTTPS MCP URL, so the plan is a user-run tunnel plus token (`p1-remote-connector`). Say "no mneva cloud, no account", not "zero cloud". Research, memmy teardown and plan: `docs/market-research-2026-10-15/` (local notes, deliberately kept out of the public repo; summary in the progress log).

**Amended 2026-10-16, evening (founder approved).** Goal restated by the founder: the easiest possible path for users. Paste-only delivery to web tools is too manual, and the founder rejected even a `--for <tool>` flag as extra work: features must work after `mneva setup` with zero extra input. So a **browser extension is now the main line for web tools** (ChatGPT, Claude, Doubao, Gemini web): installed once, it puts the current profile into a new conversation by itself, reading it through Chrome native messaging that `mneva setup` registers (no server to run, no token, nothing leaves the machine). The remote connector drops to later, kept only for the Claude phone app. Phone apps of Doubao and Gemini stay paste-only. This lifts the old README entry condition for an extension (10 users, 3 asks). Desktop app, landing page and Reddit outreach stay out. Spec: `.claude/specs/p1-browser-extension.spec.md`.

**Amended 2026-10-20 (founder decided, after three grilling rounds).** Other people will install mneva: ordinary workers who mostly use AI through web, desktop and phone apps, some in mainland China. The target now includes them, and their profile must keep itself current with only an occasional accept click. Plan in three releases: one-line install plus Chrome and Edge store listings; opt-in recording of web chats plus Claude Code, Codex or DeepSeek-key learning plus review in the extension; writing the accepted profile into each site's account settings so phone apps get it. Desktop app, landing page and Reddit outreach still stay out (the README is the install entry point). Validation adds one real ordinary user per release on top of dogfooding. This widens 7/31 rather than reviving 5/25: the Markdown-owned, no-account differentiators stay. Spec: `.claude/specs/p1-web-users.spec.md`.

**Amended 2026-11-28 (founder decided in grilling, gated by gstack /autoplan which returned go).** Direct public beta, no invite gate. A website at mneva.org (Cloudflare Pages, bilingual, mneva's own design system, not the Claude brand) becomes the install entry for ordinary users, and the install scripts are served from it so mainland users never need GitHub. GitHub stays linked but is not the primary button. Public opening waits for the Edge Add-ons listing (if review passes 3 weeks, open with unpacked loading and add the store link later), verified Doubao plus new DeepSeek and Kimi adapters, and 0.8.0 on the mainland mirrors. Week 1 on all channels at once: the founder's X, Jike, Xiaohongshu, V2EX, Show HN and Product Hunt (mainland checks gate only the Chinese posts). The site's audience is AI users worldwide, English first. Site analytics only, cookieless; the product stays telemetry-free. Reddit outreach and a desktop app stay out. Spec and full review: `.claude/specs/p1-public-beta.spec.md`.

**Amended 2026-12-08 (founder approved, extends 11/28).** OpenAI, Microsoft, NVIDIA and Notion formed the Interoperable Context group: instructions, skills, plugins and documents should move between agents through MCP, AGENTS.md and Agent Skills, while platform memories and personalization may stay inside each platform. Delivery is turning into shared infrastructure, so mneva's job is the profile itself: learned from the user's work, reviewed by the user, owned as Markdown, rendered to fit each host's place and size limit. Order: the beta gates stay first, and ordinary-user ease (`mneva profile`, `mneva uninstall`, store listing, site) comes before anything new, because on 12/08 a web user still needed PowerShell, capture flags and a developer-mode extension. Then `p1-profile-renderers`, then `p1-format-interop` and the Skill export. New site adapters lean to Chinese tools, which the group does not cover. The remote connector stops at the founder's own setup. Never build an own protocol or wait for the group's format. The founder emailed the group on 12/08.

**Amended 2026-12-09 (founder approved, changes moat item 2).** Ordinary users will not review proposals, so their profile would stop updating. Learning moves from "nothing changes until accepted" to **auto-apply with undo**: an edit applies by itself only if it touches a section mneva learned (never one the user wrote, e.g. through `mneva profile`), every fact in it has a verbatim user quote seen on at least two different days, and it passes the never-list; anything else stays a proposal. Each auto-apply keeps a snapshot; `mneva learn --undo` and the extension popup roll it back, and the popup shows what changed (no chat notices). Writing to a site's account settings still waits for the user's own Save click. Default is auto for everyone, with a switch back to review-first. Scheduled with Release 2 of `p1-web-users` (web learning and its popup), after the 12/08 ease items; personal project notes (`p1-project-memory`) follow the same rule, repo writes stay opt-in. Spec: `.claude/specs/p1-web-users.spec.md`.

**Amended 2026-12-13 (founder left the choice to Claude after a dogfood check; widens 12/09).** The founder's profile is all hand-written, and `mneva setup` tells every user to write theirs, so "never a section the user wrote" meant auto-apply changed nothing. Edits are now passages, not whole sections. In sections the user wrote, learning may by itself add lines and replace one short passage of progress (current phase, next step, this month's priorities); rules, identity and everything else they wrote, long passages and deletions still ask first. Two-day quotes, never-list, snapshot and undo stay. Same spec section.

**Amended 2026-12-20 (founder decided, Rule A question on how to make mneva easiest for every user).** A web-only user may start with the browser extension alone: the profile is written in the extension, kept as Markdown text in `chrome.storage.local` (never `storage.sync`, which would copy it to the user's Google or Microsoft account), and inserted into new chats without the mneva program. This narrows the 10/16 line "reading it through Chrome native messaging": the extension asks the native host first and uses its own copy only when no host is installed or the program's profile is still empty. For these users the profile is one click from a Markdown file (export), and once the program is installed the Markdown files win, after a one-click import into an empty store; the two copies are never merged. What extension-only users do not get: learning, account-settings fill, Claude Code and Codex. Spec: `.claude/specs/p1-extension-only.spec.md`.

**Positioning:**

> Your AI memory is your own Markdown files. It follows the repo, goes into git, opens in Obsidian, gets reviewed in a PR. No account, no cloud.

- **Target user**: people who work through more than one AI tool every day via CLI agents (Claude Code, Codex), developers or not; Obsidian users; privacy-sensitive users. Since 2026-10-20 also ordinary workers who mainly use web and phone AI apps (see the amendment above).
- **The five differentiators** (everything we build should sharpen at least one): Markdown is the source of truth; zero account / zero cloud; Obsidian two-way sync; deliberately scoped to the memory layer only; usable as a Python library.
- **Moat** (decided 2026-10-22): not data lock-in. Locking or hiding the user's files would break the first differentiator, and one person's memory has no network effect, so more data never becomes an advantage. The moat is four things, and every feature should deepen at least one: (1) breadth of integrations kept working, Chinese AI tools included, because site adapters break and fixing them is ongoing work others avoid; (2) a profile that keeps itself current (`mneva learn`: distil, exclude private details, quote the user, apply only well-evidenced edits, in text the user wrote only added lines and progress, and the human can always see, edit and undo; since 2026-12-09, was "human accepts"); (3) an open file format other tools adopt, documented in `docs/format.md`; (4) trust: open source, local, auditable. Never: a proprietary or encrypted format, an account for core features, collecting more than the feature needs.
- **Main line** (order since 2026-10-15; browser extension added first on 2026-10-16): browser extension, dogfood profile, draft/review/promote, history import from Claude Code and Codex, profile records, task-sized brief (`get_profile(task)` / `mneva brief`), managed block in CLAUDE.md/AGENTS.md. Stale/supersede is now P2. Order lives in `.claude/feature_list.json`.
- **In user-facing copy, lead with**: Markdown, git-native, no account, reviewable, Obsidian, local. These were on the old avoid-list; that list is void.

**Why the reversal** (so it is not re-litigated): `memmy-agent` (created 2026-07-16, 355 stars in 15 days, MemTensor team) already shipped a better version of the non-technical plan — desktop app, free trial credits, one-click install, automatic history import from 6 agents, a four-layer memory engine. mneva's feature surface is a strict subset except Obsidian. All five differentiators above matter **only** to engineers, which is exactly who the 5/25 decision demoted. The reversal is not "non-technical demand was falsified" — that question still has zero evidence — it is that the competitive landscape made that line unwinnable while making this one defensible. memmy structurally cannot copy Markdown-as-truth: its four-layer engine requires a structured DB.

## Architecture Rules

1. **Markdown is the source of truth. SQLite is disposable.** Any change that makes the index authoritative, or that loses data when the index is deleted, is wrong. `iter_records()` reads from `~/.mneva/store/*.md`, never from SQLite. The one other copy is the extension-only profile in browser storage (2026-12-20): it is used only when no native host answers or the store's profile is empty, exports as Markdown, and gives way to the store once imported.
2. **Always resolve paths through `paths.py`.** Use `mneva_home()` / `ensure_home()`; both honor `$MNEVA_HOME`. Never hardcode `~/.mneva` — the whole test suite depends on the override.
3. **`Record.to_dict()` is the single serialization point.** MCP tools and the HTTP API both go through it. Add a field there, not in each caller.
4. **Providers stay behind `providers/base.py`.** A provider only implements `complete(prompt, *, max_tokens) -> str`. No provider-specific logic leaks into `synth.py` / `distill.py`.
5. **MCP tools return a dict with a human-readable `summary` key**, so the AI client can say "I remembered that" rather than echoing an opaque id.
6. **No telemetry without an explicit user action.** `diagnose --share` is opt-in and user-initiated. Keep it that way.

## Design System

Read `site/DESIGN.md` before visual or UI work on the mneva.org site (and the extension popup): it defines the fonts, colors, spacing and direction. Ask the founder before departing from it; flag code that doesn't match it in review or QA. It overrides the workspace-level Claude brand protocol in `D:\AI\CLAUDE.md` for this repo, because mneva is not an Anthropic product (founder decision, 2026-11-28).

## Health Stack

Used by gstack `/health`. Dead-code / shell / gbrain dimensions do not apply to this repo and correctly report SKIPPED.

- typecheck: `mypy src`
- lint: `ruff check .`
- test: `pytest`

## Adding a Feature

1. Confirm it is not excluded by `## Current Strategy` above.
2. Add an entry to `.claude/feature_list.json` with context + acceptance criteria.
3. Write the failing test first (`tests/unit/` for logic, `tests/integration/` for CLI/HTTP/MCP).
4. Implement.
5. `pytest` + `ruff check .` + `mypy src` all green.
6. Update `CHANGELOG.md` under `## [Unreleased]`.
7. Append to `.claude/claude-progress.txt`.

## Shipping

Bump `src/mneva/__init__.py` and the three copies in the Claude plugin (`plugins/mneva/.claude-plugin/plugin.json` version, the `mneva==X.Y.Z` pin in `plugins/mneva/.mcp.json` and in `plugins/mneva/README.md`; `tests/unit/test_claude_plugin.py` fails on a missed one), update `CHANGELOG.md`, PR into `main`. Push the tag right after merge: until PyPI has the new version, the plugin's pin points at nothing. CI (`.github/workflows/ci.yml`) plus `install-verify.yml` must be green. After merge, push tag `vX.Y.Z` from `main`: `.github/workflows/release.yml` checks the tag against `__version__`, builds, and publishes to PyPI by trusted publishing (no token). Then `gh release create` with notes. Manual fallback: `uvx --from "twine>=7" twine upload` (twine 6 rejects metadata 2.5).

## Common Mistakes to Avoid

1. **Duplicating the version into `pyproject.toml`.** Shipped a wrong `--version` for three releases. One source only: `src/mneva/__init__.py`.
2. **Documenting `uvx mneva-mcp`.** That fails — `uvx` resolves its argument as a *package*. The correct form is `uvx --from mneva mneva-mcp`. This shipped broken in the README once already.
3. **Truncating pytest output.** `pytest.ini` sets `-ra -q`, so the `N passed` line is the **last** line. Piping through `tail`/`grep` silently swallows it and makes a green run look empty.
4. **Treating the SQLite index as durable.** It is rebuilt from Markdown. Never write data that exists only in the index.
5. **Using `google.generativeai`.** EOL upstream; removed in `## [Unreleased]` (post-0.2.2). The provider now uses `google-genai` (`genai.Client(...)` → `client.models.generate_content(model=…, contents=…, config=types.GenerateContentConfig(…))`).
6. **Re-proposing the non-technical beachhead** (desktop app, Reddit outreach) as if 5/25 were still in force. It was reversed on 7/31 — see `## Current Strategy` and the progress log. Web and phone users are in scope since 2026-10-20, and since 2026-11-28 the mneva.org website is too (it is the install entry), but those two items still are not.
7. **Adding a column to `Indexer` and assuming it lands.** `_init_schema()` uses `CREATE TABLE IF NOT EXISTS`, so on an existing database a new column is a **silent no-op**. There is no `ALTER TABLE` and, as of this writing, no rebuild path. Any new indexed field needs a schema version + `rebuild()` from `store.iter_records()`.
8. **Post-filtering search results.** `Indexer.search()` filters in SQL *before* BM25 ranking. Filtering after retrieval breaks `top_k` — you ask for k and get fewer.
9. **Trusting a local green run on stale dependencies.** CI installs the newest versions `pyproject.toml` allows; local site-packages lag. On 2026-10-16 click 8.5 broke mypy in CI while local click 8.3.3 passed. Before pushing, run mypy + the CI pytest command in a fresh venv outside the repo (`python -m venv <scratch>/venv && <scratch>/venv/Scripts/pip install -e ".[dev]"`). Also: `gh pr checks --watch` exits 0 at once if no checks are registered yet, so wait for them to appear first.

## Token Efficiency

- Read: this file, `.claude/feature_list.json`, tail of `.claude/claude-progress.txt`. That is enough to start.
- Do **not** read: `dist/`, `.mypy_cache/`, `.ruff_cache/`, `.pytest_cache/`, `.omc/`, the full `CHANGELOG.md` (18KB), or either README (30KB / 19KB) unless the task is specifically about release notes or docs.
- The `docs/*.json` research files are large (22–40KB). Query specific keys with a script; do not read them whole.
