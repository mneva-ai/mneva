# mneva for Claude

mneva keeps your memory and profile as Markdown files on your own computer, in `~/.mneva`. With this plugin, Claude reads your profile at the start of each conversation, finds older notes when it needs them, and saves something only when you ask it to remember. There is no mneva account and no mneva cloud. You can open, edit, back up or delete the files yourself.

## Install

In Claude Code:

```
/plugin install mneva --marketplace mneva-ai/mneva
```

From a terminal: `claude plugin install mneva --marketplace mneva-ai/mneva`. On Claude Code older than 2.1.275, run `claude plugin marketplace add mneva-ai/mneva` and then `claude plugin install mneva@mneva`. Restart Claude Code afterwards.

## Where it works

- **Claude Code**: yes.
- **Cowork**: yes, when the task runs on your computer.
- **Claude on the web, the desktop app's chat, the phone**: the memory does not run there, because it lives on your computer. For AI sites in the browser, use the mneva browser extension instead: see https://mneva.org.

## What you need

[uv](https://docs.astral.sh/uv/), the Python tool runner. The plugin starts the mneva server with:

```
uvx --from mneva==0.13.0 mneva-mcp
```

The first start downloads that exact version of mneva from PyPI (https://pypi.org/project/mneva/) and caches it. That can take longer than Claude Code waits, so the first session may show mneva as failed. Restart Claude Code, or run `/mcp` and reconnect mneva; later starts take a few seconds.

## What it runs, reads, writes and sends

- **Runs**: the mneva MCP server above, on your computer, while Claude Code or Cowork is open. No hooks, no other programs.
- **Reads and writes**: only files under `~/.mneva` (or the folder in `MNEVA_HOME`). Your memories are Markdown files in `~/.mneva/store`; the search index next to them can be deleted at any time and is rebuilt from the files.
- **Learning**: about once a day the server starts `mneva learn` in the background. It reads the prompts you typed in Claude Code and Codex on this computer, asks your own `claude` command to pick out lasting facts about you, and updates your profile. Every change is logged in `~/.mneva/learn.log`, and `mneva learn --undo` reverses it. This uses your own Claude login, the same as any Claude Code session; mneva has no server of its own. To turn it off, set the environment variable `MNEVA_LEARN_AUTO=0`.
- **Sends**: nothing to mneva. The only network traffic is uv downloading the package from PyPI, and the learning run's request through your own `claude` command.

## If you also ran `mneva setup`

`mneva setup` sees this plugin and does not register a second mneva server in Claude Code, so Claude does not get every tool twice. If you remove the plugin later, run `mneva setup` again.

## Remove it

```
claude plugin uninstall mneva@mneva
```

Your memories stay in `~/.mneva`. Delete that folder if you want them gone.

## More

Source, issues and the file format: https://github.com/mneva-ai/mneva. License: AGPL-3.0-only.
