"""setup.py — the one command to run after `pip install mneva`.

Registers mneva's MCP server with every agent CLI it finds (Claude Code,
Codex) and with the Claude desktop app, registers the native messaging host
the browser extension reads the profile through, and writes a profile
template. Each agent CLI is registered through its own `mcp add` command
rather than by editing its config file, so mneva never has to track those
file formats; Claude desktop has no such command, so `claude_desktop` merges
its config file instead.

Safe to re-run: a client that already has an `mneva` server is left alone,
and an existing template is never overwritten.
"""
from __future__ import annotations

import ctypes
import json
import locale
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import click

from mneva import claude_desktop, native_host
from mneva.paths import ensure_home, mneva_home
from mneva.upgrade import UVX, detect_install_method

SERVER_NAME = "mneva"
# The Claude plugin's name, in plugins/mneva/.claude-plugin/plugin.json.
PLUGIN_NAME = "mneva"
# `claude plugin list --json` scopes of a plugin that is on in every project.
_EVERY_PROJECT_SCOPES = ("user", "synced")
PROFILE_TEMPLATE_NAME = "profile-template.md"
_CLI_TIMEOUT_SECONDS = 60
CHROME_STORE_URL = "https://chromewebstore.google.com/detail/eiefdapdimogaeanebgddbjmppjncfoe"
EDGE_STORE_URL = "https://microsoftedge.microsoft.com/addons/detail/ongmedlfmhealgekdpdnjdmbkclkmmdd"

PROFILE_TEMPLATE = """\
## Who I am
Role, field, the languages you want answers in.

## What I'm working on
Current projects, one line each.

## Tools I use
Which AI tools you use, and what you use each one for.

## How I want AI to work with me
Tone, how much to explain, what it should never do.

## Style for video and image tools
Look, pacing, references, brand rules.

## Current priorities
What matters this month.
"""

# Same six sections, same order, so profiles in either language line up.
PROFILE_TEMPLATE_ZH = """\
## 我是谁
职业、所在行业、希望 AI 用什么语言回答。

## 我在忙什么
手头的项目，每个一行。

## 我用的工具
用哪些 AI 工具，各自用来做什么。

## 希望 AI 怎么配合我
语气、解释到什么程度、哪些事绝对不要做。

## 视频和图片工具的风格
画面风格、节奏、参考、品牌要求。

## 这个月的重点
现在最要紧的事。
"""  # noqa: RUF001 (Chinese full-width commas are intended)

# POSIX order of precedence for the language of messages.
_LOCALE_VARS = ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")


def _system_language() -> str:
    """The user's display language as a locale name such as "zh_CN", or ""."""
    if sys.platform == "win32":
        # The display language, not the region or the console code page: a
        # Chinese Windows with an English region still wants Chinese.
        try:
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        except (AttributeError, OSError):
            return ""
        return locale.windows_locale.get(lang_id, "")
    return next((v for name in _LOCALE_VARS if (v := os.environ.get(name, ""))), "")


def profile_template() -> str:
    """The profile template in the system's language: Chinese or English."""
    # Any Chinese locale (zh_CN, zh_TW, zh-Hans...) gets the one Chinese template.
    if _system_language().lower().startswith("zh"):
        return PROFILE_TEMPLATE_ZH
    return PROFILE_TEMPLATE


@dataclass(frozen=True)
class AgentClient:
    label: str
    exe: str
    # Value of MNEVA_MCP_CLIENT, so memories record which agent wrote them.
    client_id: str
    # Arguments between the executable and the server name.
    add_prefix: tuple[str, ...]
    env_flag: str


# Claude Code defaults to "local" scope (one project); "user" makes mneva
# available in every project. Its -e flag is variadic, so it must come after
# the server name or it swallows the name.
CLAUDE_CODE = AgentClient(
    "Claude Code", "claude", "claude-code", ("mcp", "add", "--scope", "user"), "-e"
)
CODEX = AgentClient("Codex", "codex", "codex", ("mcp", "add"), "--env")
CLIENTS = (CLAUDE_CODE, CODEX)


def _launch_argv(module: str, script: str, method: str | None) -> list[str]:
    if (method or detect_install_method()) == UVX:
        # uvx runs from a disposable cache dir, so sys.executable is not a
        # stable path. `--from` is required: bare `uvx <script>` fails.
        return ["uvx", "--from", "mneva", script]
    # The running interpreter works even when the script is not on the
    # caller's PATH (editable installs, Windows user-site installs).
    return [sys.executable, "-m", module]


def server_argv(method: str | None = None) -> list[str]:
    """The command an agent should run to start mneva's MCP server."""
    return _launch_argv("mneva.mcp_server", "mneva-mcp", method)


def native_host_argv(method: str | None = None) -> list[str]:
    """The command a browser should run to start the extension's host."""
    return _launch_argv("mneva.native_host", "mneva-native-host", method)


def add_argv(client: AgentClient, exe_path: str, server: list[str]) -> list[str]:
    return [
        exe_path, *client.add_prefix, SERVER_NAME,
        client.env_flag, f"MNEVA_MCP_CLIENT={client.client_id}",
        "--", *server,
    ]


def _run(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        argv,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=_CLI_TIMEOUT_SECONDS,
        check=False,
    )


def claude_plugin_id(exe_path: str) -> str | None:
    """The id of the mneva Claude plugin when it is on for every project, else None.

    The plugin (plugins/mneva in the repo) starts its own server, which Claude
    Code names plugin:mneva:mneva and does not merge with the user-scope entry
    setup writes, so with both every mneva tool is listed twice (tested
    2026-12-18). Counted: scope "user" (installed from a marketplace) and
    "synced" (installed or uploaded on claude.ai, which Claude Code lists that
    way). A plugin enabled for one project only does not count: the other
    projects still need setup's entry.
    """
    try:
        result = _run([exe_path, "plugin", "list", "--json"])
        plugins = json.loads(result.stdout) if result.returncode == 0 else []
    except (OSError, subprocess.SubprocessError, ValueError):
        # Older Claude Code has no plugin commands; register as before.
        return None
    for plugin in plugins if isinstance(plugins, list) else []:
        if not isinstance(plugin, dict):
            continue
        plugin_id = str(plugin.get("id", ""))
        if (
            plugin_id.split("@")[0] == PLUGIN_NAME
            and plugin.get("enabled") is True
            and plugin.get("scope") in _EVERY_PROJECT_SCOPES
        ):
            return plugin_id
    return None


def _defer_to_plugin(exe_path: str, plugin_id: str, *, dry_run: bool) -> bool:
    """Leave Claude Code to the plugin, removing setup's own earlier entry."""
    label = f"Claude Code: uses the mneva plugin ({plugin_id})"
    remove = [exe_path, "mcp", "remove", "--scope", "user", SERVER_NAME]
    try:
        if _run([exe_path, "mcp", "get", SERVER_NAME]).returncode != 0:
            click.echo(f"{label}, nothing to add")
            return True
        if dry_run:
            click.echo(f"{label}; would run {subprocess.list2cmdline(remove)}")
            return True
        result = _run(remove)
    except (OSError, subprocess.SubprocessError) as e:
        click.echo(f"{label}; failed to check for a second mneva entry ({e})")
        return False
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip() or f"exit status {result.returncode}"
        click.echo(
            f"{label}, but a second mneva entry is still there ({detail}). Claude would "
            "list every mneva tool twice; remove it yourself: claude mcp remove mneva"
        )
        return False
    click.echo(
        f"{label}; removed the separate mneva entry so its tools are not listed twice. "
        "If you remove the plugin, run mneva setup again."
    )
    return True


def _register(client: AgentClient, server: list[str], *, dry_run: bool) -> bool:
    """Register mneva with one client. Returns False only on a failure."""
    # The full path matters on Windows: CreateProcess does not find .cmd
    # shims such as claude.CMD by bare name.
    exe_path = shutil.which(client.exe)
    if exe_path is None:
        click.echo(f"{client.label}: not found on PATH, skipped")
        return True
    if client == CLAUDE_CODE and (plugin_id := claude_plugin_id(exe_path)):
        return _defer_to_plugin(exe_path, plugin_id, dry_run=dry_run)
    argv = add_argv(client, exe_path, server)
    try:
        # Exit codes, not output text: the CLIs' wording changes by version.
        if _run([exe_path, "mcp", "get", SERVER_NAME]).returncode == 0:
            click.echo(f"{client.label}: already registered, left unchanged")
            return True
        if dry_run:
            click.echo(f"{client.label}: would run {subprocess.list2cmdline(argv)}")
            return True
        result = _run(argv)
    except (OSError, subprocess.SubprocessError) as e:
        click.echo(f"{client.label}: failed ({e})")
        return False
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip() or f"exit status {result.returncode}"
        click.echo(f"{client.label}: failed ({detail})")
        return False
    click.echo(f"{client.label}: added")
    return True


def _write_template(*, dry_run: bool) -> Path:
    template = mneva_home() / PROFILE_TEMPLATE_NAME
    if template.exists():
        click.echo(f"Profile template: {template} already exists, left unchanged")
    elif dry_run:
        click.echo(f"Profile template: would write {template}")
    else:
        ensure_home()
        template.write_text(profile_template(), encoding="utf-8")
        click.echo(f"Profile template: wrote {template}")
    return template


def _install_extension(*, dry_run: bool) -> Path:
    existed = (mneva_home() / "extension").is_dir()
    path, changed = native_host.install_extension(dry_run=dry_run)
    if not changed:
        click.echo(f"Browser extension: {path} is up to date")
    elif dry_run:
        click.echo(f"Browser extension: would copy to {path}")
    elif existed:
        click.echo(
            f"Browser extension: updated {path}. It reloads itself the next time it "
            "reads your profile. One loaded before mneva 0.4.2 cannot: click its "
            "reload icon in chrome://extensions once."
        )
    else:
        click.echo(f"Browser extension: copied to {path}")
    return path


def _next_steps(template: Path, extension: Path) -> str:
    """The first-run guide, in Chinese on a Chinese system (like the template).

    English when stdout cannot encode Chinese, e.g. output redirected to a file
    on a Chinese-language Windows whose ANSI code page is not Chinese.
    """
    if _system_language().lower().startswith("zh"):
        text = _next_steps_zh(template, extension)
        try:
            text.encode(getattr(sys.stdout, "encoding", None) or "utf-8")
        except UnicodeEncodeError:
            pass
        else:
            return text
    return f"""
Next steps:
  1. Write your profile: mneva profile
     It opens {template} in a text editor. Fill in the sections,
     save, and press Enter; each section is saved into mneva. Run it again
     whenever you want to change something.
  2. Check it: mneva brief
     For tools without MCP: mneva brief --copy, then paste into that tool's
     "about you" setting (ChatGPT: add --max-chars 1500). mneva reminds you
     when your profile changes after a copy.
  3. Restart Claude Code, Codex or the Claude desktop app. mneva tells them to
     read your profile at the start of each conversation; if one skips it,
     say "read my mneva profile".
  4. Browser (ChatGPT, Claude, Gemini, Grok, DeepSeek, Doubao and Kimi on the
     web): install the mneva extension from your browser's store.
     Chrome: {CHROME_STORE_URL}
     Edge:   {EDGE_STORE_URL}
     New chats then start with your profile. If you cannot use the store,
     open chrome://extensions (Edge: edge://extensions), turn on Developer
     mode, click "Load unpacked" and pick {extension}
"""


def _next_steps_zh(template: Path, extension: Path) -> str:
    return f"""
下一步：
  1. 写你的档案：mneva profile
     它会用文本编辑器打开 {template}。把各节填好，保存，
     再回到这里按回车，每一节都会存进 mneva。以后想改，再运行一次就行。
  2. 检查一下：mneva brief
     不支持 MCP 的工具：运行 mneva brief --copy，再粘贴到那个工具的“关于你”设置里
     （ChatGPT 加上 --max-chars 1500）。复制之后档案有变化，mneva 会提醒你。
  3. 重启 Claude Code、Codex 或 Claude 桌面版。mneva 会让它们在每次对话开始时
     读你的档案；如果哪个没读，就对它说“读一下我的 mneva 档案”。
  4. 浏览器（网页版 ChatGPT、Claude、Gemini、Grok、DeepSeek、豆包和 Kimi）：
     从浏览器的商店安装 mneva 扩展。
     Chrome：{CHROME_STORE_URL}
     Edge：  {EDGE_STORE_URL}
     之后新开的对话就会带上你的档案。打不开商店的话，打开 chrome://extensions
     （Edge 是 edge://extensions），打开“开发者模式”，点“加载已解压的扩展程序”
     （Edge 叫“加载解压缩的扩展”），选择 {extension}
"""  # noqa: RUF001 (Chinese full-width punctuation is intended)


def _register_browser_bridge(*, dry_run: bool) -> bool:
    try:
        click.echo(native_host.register(native_host_argv(), dry_run=dry_run))
    except OSError as e:
        click.echo(f"Browser bridge: failed ({e})")
        return False
    return True


def _register_claude_desktop(server: list[str], *, dry_run: bool) -> bool:
    ok, message = claude_desktop.register(
        server, dry_run=dry_run, folder=claude_desktop.config_dir()
    )
    click.echo(message)
    return ok


@click.command("setup")
@click.option(
    "--dry-run", is_flag=True, help="Show what setup would do without changing anything."
)
# `mneva upgrade` runs setup again to refresh the extension copy and the host
# launcher; the first-run guide is noise at that point.
@click.option("--after-upgrade", is_flag=True, hidden=True)
def setup_command(dry_run: bool, after_upgrade: bool) -> None:
    """Connect mneva to Claude Code, Codex, Claude desktop and your browser."""
    server = server_argv()
    # Evaluate every client before failing, so one broken CLI does not hide
    # the state of the other.
    results = [_register(client, server, dry_run=dry_run) for client in CLIENTS]
    results.append(_register_claude_desktop(server, dry_run=dry_run))
    results.append(_register_browser_bridge(dry_run=dry_run))
    extension = _install_extension(dry_run=dry_run)
    template = _write_template(dry_run=dry_run)
    if not after_upgrade:
        click.echo(_next_steps(template, extension))
    if not all(results):
        raise click.ClickException("some agents could not be registered; see above")
