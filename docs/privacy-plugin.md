# mneva plugin for Claude: privacy policy

Last updated: 2026-12-28. Applies to the mneva plugin for Claude Code and Cowork. The browser extension has its own policy: [privacy.md](privacy.md).

## What the plugin does

The plugin gives Claude your own memory and profile, kept as Markdown files on your computer. Claude reads your profile at the start of a conversation, searches older notes when it needs them, and saves a note only when you ask it to remember something.

## What it runs

One program: the mneva MCP server, started on your computer by `uvx --from mneva==<version> mneva-mcp` while Claude Code or Cowork is open. The plugin adds no hooks and starts no other programs, apart from the learning run described below.

## What it reads and writes

- Files under `~/.mneva` (or the folder set in `MNEVA_HOME`). Your memories and profile are Markdown files in `~/.mneva/store`; the search index next to them can be deleted at any time and is rebuilt from those files.
- For learning: the prompts you typed in Claude Code and Codex on this computer, read from those tools' own history files.

## Learning

About once a day the server starts `mneva learn` in the background. It sends the prompts you typed to your own `claude` command, which picks out lasting facts about you, and updates your profile. That request goes to Anthropic under your own Claude login, the same as any Claude Code session, and falls under Anthropic's privacy policy. Every change is written to `~/.mneva/learn.log` and `mneva learn --undo` reverses it. Set the environment variable `MNEVA_LEARN_AUTO=0` to turn learning off.

## What leaves your computer

- **The package download.** uv downloads the pinned mneva version from PyPI (https://pypi.org/project/mneva/) on first start and caches it.
- **The learning request** above, through your own `claude` command.
- **What Claude reads.** Profile and memory text that the server returns to Claude becomes part of your conversation with Claude, under Anthropic's privacy policy.

Nothing is sent to mneva. There is no mneva server, no mneva account, no analytics and no telemetry. mneva does not collect, sell or share any data.

## Removing your data

`claude plugin uninstall mneva@mneva` removes the plugin. Your files stay in `~/.mneva`; delete that folder to remove them.

## Changes

If a future version reads or sends more than described here, this page will be updated before that version is released.

## Contact

Open an issue at https://github.com/mneva-ai/mneva/issues.
