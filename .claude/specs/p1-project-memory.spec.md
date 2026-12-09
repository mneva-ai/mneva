# p1-project-memory: coding-session memory, borrowed from claude-mem

Status: approved by the founder through /plan-ceo-review (SELECTIVE EXPANSION), 2026-12-09. Queue: after the 12/08 ease items, built together with `p1-profile-renderers` (D11). Implementation not started.

## Problem

A new Claude Code or Codex session does not know what was decided in this repo last week, which approach was abandoned and why, or which traps were already hit. The founder re-explains it. `mneva learn` reads only the user's own prompts (`history.py`), so it learns who the user is, never what happened in a repo.

Evidence on the founder's machine (2026-12-09):
- `~/.claude/projects/*/*.jsonl`: 42 Claude Code session transcripts, 913.5 MB, mostly tool output. Claude Code prunes them after about 30 days.
- `~/.claude/projects/*/memory/*.md`: 397 Claude Code memory notes in 7 projects, already distilled Markdown with frontmatter (name, description, type).
- `~/.codex/sessions/**/*.jsonl`: 2 Codex sessions, 0.2 MB.

## Decisions this plan rests on

- 10/18: profile over transcript archive. This plan reopens transcripts for coding sessions only, by founder decision 2026-12-09. The deliverable stays reviewed notes, not an archive or a search over raw transcripts.
- 11/11 C2: no hooks for capture; copy on read. Kept. Nothing here edits Claude Code's settings.json.
- 12/08 amendment: ease first. Placement in the queue is an open question for the founder (see Open questions).
- claude-mem teardown (2026-12-09, v17.3.1): hooks on every tool call, one Haiku call per event plus one per session, SQLite plus Chroma, no Markdown source, telemetry on by default, paid cloud team memory. Reported costs up to $90 in 3 hours. mneva copies its ideas, not its architecture.

## Solution (approach B plus accepted expansions)

```
 Claude Code memory notes ─┐
 Claude Code transcripts ──┼─► ledger (copy on read, daily) ─► filter + redact ─► learn: per-repo notes
 Codex sessions ───────────┘      ~/.mneva/ledger/                 drop tool output    (existing two-model pipeline)
                                                                   <private> spans     │ cost estimate + daily cap
                                                                                       ▼
                                                                  proposal (pending) ─► user accepts
                                                                                       │
                     ┌─────────────────────────────┬──────────────────────────────────┤
                     ▼                             ▼                                  ▼
          store: scope=project, repo,   repo notes block (opt-in per repo,  profile: user-level files only,
          files[] (Markdown, ~/.mneva)  CLAUDE.md/AGENTS.md, via git/PR)    via p1-profile-renderers
                     │
                     ▼
     replay_context (index first, expand on demand), notes_for(path) MCP tool, search_memory
```

### Modules

1. **Ledger** (`ledger.py`, new). Daily, from the existing `learn_auto` trigger: copy new or grown Claude Code transcripts and Codex session files into `~/.mneva/ledger/<tool>/<repo-key>/<session-id>.jsonl` (path through `paths.py`), before Claude Code prunes them. A file already copied is re-read only from its last copied line. Copy is reduced at copy time (shape below). Redact secrets (`history._SECRETS`) and `<private>...</private>` spans at copy time, so the ledger never holds them. Retention (D9): a ledger file is deleted 90 days after it last changed. A source file that shrinks or is rewritten is copied again from the start and duplicates are dropped by message `uuid`; a last line without a newline is left for the next run.

   **Transcript record shape** (measured 2026-12-09 on a Claude Code transcript of this repo; the format is undocumented and has about 20 internal record types, so the reader keeps an allow-list and ignores everything else):
   - Keep records with `type` `user` or `assistant`, skipping `isMeta: true`. Each carries `cwd`, `gitBranch`, `sessionId`, `timestamp`, `isSidechain` and `message.content` (a list of blocks).
   - From `message.content` keep blocks with `type: "text"`. From `type: "tool_use"` blocks keep only the path arguments (`input.file_path`, `input.path`, `input.notebook_path`) and the tool name. Drop `tool_result`, `thinking`, `image`, `server_tool_use` and `advisor_tool_result` blocks.
   - Keep `ai-title` (session title) and `pr-link` (`prUrl`, `prNumber`) records as session metadata. Drop all other types (`api-request*`, `attachment`, `file-history-*`, `data-flow-records`, `system`, and the rest).
   - Repo key: `gitctx` repo of the record's `cwd`; a session whose `cwd` is not in a git repo is skipped.
   - A test fixture holds one real-shaped line per kept and dropped type, so a format change shows up as a failing test, not as silent empty notes.
   - Codex: `history.py` already reads Codex session files for user turns; the ledger adds assistant text with the same keep/drop rule, measured on a Codex file before building.
2. **Claude Code memory notes as a learn source** (E1 from 11/10). Read `~/.claude/projects/<folder>/memory/*.md`, skipping the `MEMORY.md` index. Repo: the `cwd` found in any transcript or ledger copy of the same `<folder>`. When no transcript or ledger copy exists for that folder, the notes are skipped and the learn summary says which folder and why; the folder name is never decoded into a path (it is lossy). New or changed notes (by file mtime and hash) go to the per-repo extraction.
3. **Per-repo extraction** (`learn.py`). Same two-model architecture, proposal flow and backends as today (default `claude-code`, no API key), with **new prompts**: today's extract and merge prompts ask for facts about a person and cannot be reused. The project extract prompt asks for decisions, abandoned approaches with the reason, and traps, each with the files it touches and the transcript line or memory note it came from; the project merge prompt edits existing project notes of that repo. Each repo is extracted in its own model calls; no prompt ever holds two repos' text, so a private repo cannot leak into another repo's notes. The user still reviews one proposal per learn run covering all repos. Prompt design is its own task with fixture transcripts and expected notes.
4. **Cost guard.** Config keys in `~/.mneva/config.json`: `learn_daily_cap_usd` (default 1.00) and `learn_daily_cap_chars` (default 2,000,000, used for `claude-code`). Before a run: API backends estimate input tokens from characters (chars / 4) times the model price; `claude-code` cannot count tokens before a call, so it is capped by input characters; after each call it reports Claude Code's own cost estimate (`ClaudeCliProvider.cost_usd`). Because `claude-code` falls back to `ANTHROPIC_API_KEY` when the CLI fails, both caps apply to it. When the next chunk would pass the cap, stop, keep the ledger position, and say so in `pending_notice`. After a run: `mneva learn` prints input characters and, for API backends, the token counts the provider returned and the cost. `mneva learn --cost` prints today's and the last 7 days' totals from a small log in `~/.mneva/learn-cost.jsonl`. Applies to profile learning too.
5. **Store.** New scope `project`, lifespan `permanent`, `repo` set, new field `files`: a list of repo-relative POSIX paths. Frontmatter: a YAML list. `Record` stores it as a tuple (the dataclass is frozen). `Record.to_dict()` emits it as a list. Index: schema version 2 to 3 with `rebuild()` from Markdown (Common Mistake 7); a new TEXT column holding a JSON array, queried with `json_each`.
6. **Injection.**
   - `replay_context` returns an index first: one line per record with its id, scope and first line. A new MCP tool `get_memory(id)` returns the full record. Project notes are filtered by the current repo. The profile stays in full (it is short and always relevant); only project notes are indexed.
   - Profile into the user-level instruction files (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`), never into a repo (D8). That rendering belongs to `p1-profile-renderers`, built in the same batch; this plan does not write the profile anywhere itself.
   - Project notes into the repo: see module 7.
   - New MCP tool `notes_for(path)`: project notes of the current repo whose `files` contain the path exactly (repo-relative, POSIX separators). No prefix or directory matching.
7. **Repo notes block** (team memory without a cloud; D3.1, D6, D8, D10). Per repo, opt-in: `mneva notes on` in a repo turns it on, `mneva notes off` removes the block. Accepted project notes of that repo, newest first up to a size limit, go into a managed block between markers in the repo's existing `CLAUDE.md` and `AGENTS.md` (absorbs p1-emit-agent-instructions for project notes). If neither file exists, `mneva notes on` creates `AGENTS.md`, because the user asked for it in that repo. Same marker rules as `settings_block.py`: user text untouched, broken markers refused. Before every write the block text is scanned with `history._SECRETS`; a match blocks the write and names the note (D10). The block never holds the profile.
8. **Setup detects AI tools.** `mneva setup` finds installed agents (Claude Code, Codex, Claude Desktop today; add Cursor, Gemini CLI and others whose MCP config format is verified) and registers mneva's MCP in each, then lists what it connected.
9. **`<private>` tag.** Text between `<private>` and `</private>` in prompts, transcripts and memory notes never reaches the ledger, the model or a proposal.

## User stories

- As the founder, I open Codex in a repo where Claude Code abandoned approach A last week, and Codex already knows A was abandoned and why.
- As the founder, I review one proposal a day that covers all repos, accept or discard each note, and nothing reaches my AI tools before I accept it.
- As a teammate, I pull the repo and my AI reads the project notes block the founder turned on, with no mneva account, and never the founder's profile.
- As a user, I see what a learn run will cost before it runs and it never passes my daily cap.

## Acceptance criteria (draft)

1. Ledger copy holds no tool result text, no secret matched by `_SECRETS`, no `<private>` span (fixture tests).
2. A transcript deleted by Claude Code after its copy is still learnable from the ledger.
3. A memory note under `~/.claude/projects/<p>/memory/` becomes a proposed project note for the right repo.
4. No project note reaches the store, a repo file or a managed block before the user accepts it.
5. `replay_context` in repo X returns only repo X's project notes, as index lines with ids; `get_memory(id)` returns the full note.
6. `notes_for("src/a.py")` returns notes whose `files` contain exactly `src/a.py`, and not notes that only contain `src/a.py.bak` or `src/`.
6a. A transcript line of an unknown `type` is ignored; a kept line missing `cwd` is skipped and counted in the learn summary.
6b. Memory notes in a folder with no transcript or ledger copy are skipped and named in the learn summary.
6c. `mneva learn --cost` prints today's and the last 7 days' input characters and, for API backends, tokens and cost.
7. The repo notes block keeps all user text outside the markers; broken markers are refused, not guessed.
8. The repo notes block is written only for repos where the user ran `mneva notes on`, and never contains profile text.
8a. A note matching `_SECRETS` blocks the repo write and is named in the output.
8b. A ledger file unchanged for 90 days is deleted; a rewritten transcript is recopied without duplicate messages; a partial last line is not copied.
8c. A prompt sent to the model never contains text from two repos.
9. A run whose estimate exceeds the daily cap does not start and says why.
10. `mneva setup` registers mneva in each detected tool and prints the list; an unknown or unreadable config is skipped with a message, never overwritten.
11. Deleting the SQLite index loses nothing: project notes rebuild from Markdown.

## Out of scope

- Hooks into Claude Code's settings.json for capture (C2).
- Per-tool-call model calls, a vector database, a sidecar process.
- Searching raw transcripts; the ledger is input to learning, not a user-facing archive.
- Any cloud sync or account.

## Amendment (2026-12-09, founder approved after the review)

Learning moved to auto-apply with undo (CLAUDE.md strategy, `.claude/specs/p1-web-users.spec.md`). For this plan: notes stored only in `~/.mneva` may apply by themselves under the same kind of gates (evidence seen in at least two sessions on different days, never-list and secret scan passed, no deletes, snapshot plus `mneva learn --undo`); the exact evidence rule for notes drawn partly from assistant text is settled when this plan is built. Writes into a repo file or a managed block stay opt-in per repo (D6) and are never automatic. Acceptance criterion 4 and the founder story above read "before it is accepted or auto-applied under these gates".

## Decisions (2026-12-09, founder, in /plan-ceo-review)

- D1 approach B; D3.1 to D3.5 and D4 accepted (see the CEO plan).
- D6 the repo notes block is opt-in per repo.
- D7 cost caps `learn_daily_cap_usd` 1.00 and `learn_daily_cap_chars` 2,000,000, checked after a week of `mneva learn --cost`.
- D8 the profile goes to user-level instruction files through `p1-profile-renderers`; repos get project notes only.
- D9 ledger files are deleted 90 days after their last change.
- D10 secret scan before every repo write.
- D11 built after the 12/08 ease items, in the same batch as `p1-profile-renderers`.
- Spec review: project folder to repo mapping uses the `cwd` in that folder's transcripts, never the folder name.

## Observability

- `mneva learn` summary: sessions copied, sessions and memory folders skipped with the reason, characters sent, cost.
- `mneva learn --cost`: today and last 7 days.
- `mneva diagnose`: ledger size, oldest and newest copy, last learn result.

## Risks

- The Claude Code transcript format is undocumented (measured 2026-12-09 on this repo). Mitigation: allow-list parsing, format fixture test. When it changes, copies come out empty and the learn summary shows zero kept turns, not silent success.
- Rollback: an older mneva reading a v3 index rebuilds from Markdown; the implementation must prove an older `record_from_frontmatter` ignores the `files` key instead of failing.
