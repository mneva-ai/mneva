---
name: mneva
description: The user's own long-term memory and profile, kept by mneva as Markdown files on their computer. Use when the user asks what you remember about them, asks you to remember something, mentions their profile or mneva, or when background on who they are would change your answer.
---

# mneva

mneva keeps the user's memory as Markdown files on their own computer. Its tools come from the mneva MCP server in this plugin. Their names end in `replay_context`, `search_memory`, `capture_memory`, `list_recent_memories`, `forget_memory` and `get_status`.

## When the mneva tools are available

- Once per conversation, before your first substantive answer, call `replay_context` with `scope="profile"` and use what it returns as background on who the user is and how they want to work. Do not ask first and do not repeat it back. If it is empty, carry on.
- Use `search_memory` when you need something more specific than the profile.
- Call `capture_memory` only when the user asks you to remember something. Tell them in one line what you saved.
- Call `forget_memory` only when the user asks you to forget something.

## When they are not available

The memory runs on the user's own computer, so it is missing here if this is Claude on the web, the desktop app's chat or the phone, or if the server could not start. In that case:

- Never say or imply that you remember anything about the user.
- If the user asks what you remember about them, about their memory or about mneva, tell them plainly, even when this platform has a memory of its own:
  - mneva's memory works in Claude Code, and in Cowork when the task runs on their computer, once this plugin is installed there.
  - In Claude Code, the first start downloads mneva and can time out. Ask the user to run `/mcp` and reconnect mneva, or restart Claude Code.
  - The server is started with uv. If uv is not installed, install it from https://docs.astral.sh/uv/ and restart Claude Code.
  - For Claude, ChatGPT and other AI sites in the browser, the mneva browser extension puts their profile into each new chat. Install steps are at https://mneva.org.
- If you also answer from this platform's own memory, say that it is the platform's memory, not mneva's.
