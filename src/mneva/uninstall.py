"""uninstall.py — `mneva uninstall`, the reverse of `mneva setup`.

Removes what setup put outside the data (the agent registrations, the Claude
desktop entry, the browser bridge, the extension copy) and keeps the memories
in ~/.mneva/store. `--purge` deletes the whole data root as well, after the
user types a word, because that part cannot be undone.

Two things stay, on purpose, and the closing notes say how to remove them:
- the mneva program itself: Windows will not delete the mneva.exe that is
  running this command;
- the PATH entry: `uv tool update-shell` added uv's shared bin folder, which
  also holds uv and every other uv tool.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import click

from mneva import claude_desktop, native_host
from mneva.paths import mneva_home
from mneva.setup import CLAUDE_CODE, CLIENTS, SERVER_NAME, AgentClient, _run, claude_plugin_id
from mneva.upgrade import PIPX, UV_TOOL, UVX, detect_install_method

PURGE_WORD = "delete"


def remove_argv(client: AgentClient, exe_path: str) -> list[str]:
    # Claude Code: the user scope is the one setup wrote; a project's
    # .mcp.json belongs to that repository and is not mneva's to edit.
    scope = ["--scope", "user"] if client == CLAUDE_CODE else []
    return [exe_path, "mcp", "remove", *scope, SERVER_NAME]


def _unregister(client: AgentClient, *, dry_run: bool) -> bool:
    """Remove mneva from one agent CLI. Returns False only on a failure."""
    exe_path = shutil.which(client.exe)
    if exe_path is None:
        click.echo(f"{client.label}: not found on PATH, skipped")
        return True
    get = [exe_path, "mcp", "get", SERVER_NAME]
    argv = remove_argv(client, exe_path)
    try:
        if _run(get).returncode != 0:
            click.echo(f"{client.label}: not registered, nothing to remove")
            return True
        if dry_run:
            click.echo(f"{client.label}: would run {subprocess.list2cmdline(argv)}")
            return True
        result = _run(argv)
        # Check, not trust: an entry in a second scope survives the remove.
        still_there = _run(get).returncode == 0
    except (OSError, subprocess.SubprocessError) as e:
        click.echo(f"{client.label}: failed ({e})")
        return False
    if result.returncode != 0 or still_there:
        # No --scope on purpose: what survives is usually an entry in another
        # scope, and without the flag Claude Code removes it wherever it is.
        manual = subprocess.list2cmdline([client.exe, "mcp", "remove", SERVER_NAME])
        detail = (result.stderr or result.stdout).strip()
        reason = "still registered" if result.returncode == 0 else f"failed ({detail})"
        click.echo(f"{client.label}: {reason}; remove it yourself: {manual}")
        return False
    click.echo(f"{client.label}: removed")
    return True


def _unregister_claude_desktop(*, dry_run: bool) -> bool:
    ok, message = claude_desktop.unregister(dry_run=dry_run, folder=claude_desktop.config_dir())
    click.echo(message)
    return ok


def _unregister_browser_bridge(*, dry_run: bool) -> bool:
    try:
        click.echo(native_host.unregister(dry_run=dry_run))
    except OSError as e:
        click.echo(f"Browser bridge: failed ({e})")
        return False
    return True


def _remove_extension(*, dry_run: bool) -> bool:
    folder = mneva_home() / "extension"
    if not folder.exists():
        click.echo("Browser extension copy: nothing to remove")
        return True
    if dry_run:
        click.echo(f"Browser extension copy: would delete {folder}")
        return True
    try:
        shutil.rmtree(folder)
    except OSError as e:
        click.echo(f"Browser extension copy: failed to delete {folder} ({e})")
        return False
    click.echo(f"Browser extension copy: deleted {folder}")
    return True


def _purge(home: Path, *, dry_run: bool) -> bool:
    if not home.exists():
        click.echo(f"Data: {home} does not exist, nothing to delete")
        return True
    if dry_run:
        click.echo(f"Data: would delete {home}")
        return True
    try:
        shutil.rmtree(home)
    except OSError as e:
        # On Windows a running MCP server holds the index open.
        click.echo(
            f"Data: could not delete {home} ({e}). Close Claude Code, Codex and the "
            "Claude desktop app, then run: mneva uninstall --purge"
        )
        return False
    click.echo(f"Data: deleted {home}")
    return True


def _package_command() -> str:
    method = detect_install_method()
    if method == UV_TOOL:
        return "uv tool uninstall mneva"
    if method == PIPX:
        return "pipx uninstall mneva"
    if method == UVX:
        return "uv cache clean mneva"
    return subprocess.list2cmdline([sys.executable, "-m", "pip", "uninstall", "mneva"])


def _installed_plugin() -> str | None:
    exe_path = shutil.which(CLAUDE_CODE.exe)
    return claude_plugin_id(exe_path) if exe_path else None


def _closing_notes(home: Path, *, purge: bool, plugin_id: str | None) -> str:
    notes = f"""
Still to do by hand:
  1. Remove the mneva extension from your browser: open chrome://extensions
     (Edge: edge://extensions), find mneva and click Remove.
  2. If you put your profile into ChatGPT's or Claude's personalization
     settings, delete it there.
  3. Restart Claude Code, Codex and the Claude desktop app so they stop
     starting mneva.
  4. Remove the mneva program: {_package_command()}
     Your PATH is left as it is: its folder also holds uv and other tools.
"""
    if plugin_id:
        # Left to the user: the plugin is part of their Claude Code setup,
        # installed there by them, like the browser extension above.
        notes += f"  5. Remove the mneva Claude plugin: claude plugin uninstall {plugin_id}\n"
    if not purge:
        notes += (
            f"\nYour memories are still in {home / 'store'}. "
            "To delete them as well: mneva uninstall --purge\n"
        )
    return notes


@click.command("uninstall")
@click.option(
    "--purge", is_flag=True, help="Also delete all mneva data, memories included. Asks first."
)
@click.option(
    "--dry-run", is_flag=True, help="Show what uninstall would do without changing anything."
)
def uninstall_command(purge: bool, dry_run: bool) -> None:
    """Disconnect mneva from your AI tools and browser. Keeps your memories."""
    home = mneva_home()
    if purge and not dry_run:
        click.echo(
            f"--purge also deletes {home.resolve()} and everything in it: your "
            "memories, profile, settings and logs. This cannot be undone."
        )
        answer = click.prompt(f'Type "{PURGE_WORD}" to confirm', default="", show_default=False)
        if answer.strip() != PURGE_WORD:
            raise click.ClickException("not confirmed; nothing was changed")
    # Every step runs even after a failure, so the output shows the whole
    # state; the data goes last, once nothing points at it any more.
    results = [_unregister(client, dry_run=dry_run) for client in CLIENTS]
    results.append(_unregister_claude_desktop(dry_run=dry_run))
    results.append(_unregister_browser_bridge(dry_run=dry_run))
    results.append(_remove_extension(dry_run=dry_run))
    if purge:
        results.append(_purge(home, dry_run=dry_run))
    click.echo(_closing_notes(home, purge=purge, plugin_id=_installed_plugin()))
    if not all(results):
        raise click.ClickException("some steps did not finish; see above")
