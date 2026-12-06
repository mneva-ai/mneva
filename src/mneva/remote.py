"""`mneva remote`: mneva's MCP tools over streamable HTTP, for cloud agents.

Cloud agents (Muse, Claude web custom connectors, ChatGPT connectors) cannot
start a local stdio process; they only accept an HTTPS MCP URL. This serves a
reduced set of the stdio tools on 127.0.0.1, behind the token from
``config.json``. The user exposes it with a tunnel they run themselves, so
there is still no mneva cloud and no account.

Security choices, each load-bearing:

* Off by default. Nothing listens until the user runs ``mneva remote``, and it
  binds 127.0.0.1 only; the tunnel is the one way in from outside.
* Every HTTP request needs the token, as ``Authorization: Bearer <token>`` or
  as the first path segment (``/<token>/mcp``). The path form is for clients
  that cannot send a custom header.
* Read-only tool surface. No ``forget_memory`` (nobody deletes memories over
  the internet) and no ``repo_path`` argument (it makes this process run git
  on a path the caller chooses). No ``capture_memory`` either, for now: the
  profile is read as trusted background by every AI tool the user connects,
  so a remote write is a prompt-injection path into all of them. Remote
  writes wait for a review step (captured as a draft, promoted by the user);
  until then, writes come from local stdio clients only.
* A token shorter than 32 hex characters refuses to start, so an empty or
  hand-edited token can never match an empty Bearer header.
* DNS-rebinding protection stays on. The tunnel's public hostname must be
  allowed explicitly with ``--allow-host``.
* No access log, because the request path carries the token.
"""
from __future__ import annotations

import json
import os
import re
import secrets
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

import click

from mneva.config import ConfigError, load_config
from mneva.paths import ensure_home

if TYPE_CHECKING:
    from mcp.server.fastmcp import FastMCP
    from starlette.types import ASGIApp, Receive, Scope, Send

# The MCP SDK is imported inside the functions below, not here: cli.py imports
# this module, and loading the SDK up front adds ~0.8 s to every mneva command.

REMOTE_CLIENT = "remote"
DEFAULT_PORT = 8765
_LOCAL_HOSTS = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
_INSTRUCTIONS = (
    "mneva holds the user's own long-term memory as Markdown files. "
    'Once per conversation, before your first substantive answer, call replay_context with scope="profile" '
    "and use what it returns as background on who the user is and how they want to work. "
    "Do not ask first, and do not repeat it back. If it is empty, carry on. "
    "Use search_memory when you need something more specific. "
    "This connection is read-only: if the user asks you to remember something, "
    "tell them to save it from a local tool such as Claude Code or Claude desktop."
)
# config.generate_token() makes 32 hex characters (128 bits).
_TOKEN_SHAPE = re.compile(r"[0-9a-f]{32,}")


def build_server(allow_hosts: Iterable[str] = ()) -> FastMCP:
    """The remote tool surface: read the profile and memories. Read-only."""
    from mcp.server.fastmcp import FastMCP
    from mcp.server.transport_security import TransportSecuritySettings

    from mneva import mcp_server as local

    hosts = [*_LOCAL_HOSTS]
    for host in allow_hosts:
        # A tunnel serves HTTPS on the default port, so its Host header has no port.
        hosts += [host, f"{host}:*"]
    server = FastMCP(
        "mneva",
        instructions=_INSTRUCTIONS,
        host="127.0.0.1",
        stateless_http=True,  # cloud agents do not keep MCP sessions between calls
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True, allowed_hosts=hosts
        ),
    )

    @server.tool()
    def replay_context(tool: str = "claude-code", scope: str | None = None) -> str:
        """Return the user's background as Markdown. Call once per conversation with scope="profile"."""
        # FastMCP's decorator erases return types, hence the typed locals here and below.
        text: str = local.replay_context(tool=tool, scope=scope)
        return text

    @server.tool()
    def search_memory(
        query: str, scope: str | None = None, lifespan: str | None = None, top_k: int = 10
    ) -> dict[str, Any]:
        """Search the user's memories by text. Returns ``hits`` and a human-readable ``summary``."""
        hits: dict[str, Any] = local.search_memory(
            query=query, scope=scope, lifespan=lifespan, top_k=top_k
        )
        return hits

    @server.tool()
    def list_recent_memories(scope: str | None = None, limit: int = 20) -> dict[str, Any]:
        """List the most recently captured memories, newest first."""
        recent: dict[str, Any] = local.list_recent_memories(scope=scope, limit=limit)
        return recent

    @server.tool()
    def get_status() -> dict[str, Any]:
        """Health probe: record count and index mode."""
        status: dict[str, Any] = local.get_status()
        # The home path names the OS user; a cloud agent has no use for it.
        # It appears in both the "home" key and the human-readable summary.
        home = status.pop("home", "")
        if home:
            status["summary"] = str(status.get("summary", "")).replace(f", home: {home}", "")
        return status

    return server


class TokenGate:
    """ASGI middleware: refuse any HTTP request that does not carry the token."""

    def __init__(self, app: ASGIApp, token: str) -> None:
        self._app = app
        self._token = token

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":  # starts the MCP session manager; carries no request
            await self._app(scope, receive, send)
            return
        if scope["type"] != "http":  # websocket or anything a future SDK adds
            return
        path: str = scope["path"]
        first, _, rest = path.lstrip("/").partition("/")
        if secrets.compare_digest(first.encode(), self._token.encode()):
            inner = "/" + rest
            scope = {**scope, "path": inner, "raw_path": inner.encode()}
        elif not self._bearer_ok(scope):
            await _refuse(send)
            return
        await self._app(scope, receive, send)

    def _bearer_ok(self, scope: Scope) -> bool:
        for name, value in scope.get("headers", []):
            if name == b"authorization":
                kind, _, presented = value.decode("latin-1").partition(" ")
                return kind.lower() == "bearer" and secrets.compare_digest(
                    presented.strip().encode(), self._token.encode()
                )
        return False


async def _refuse(send: Send) -> None:
    body = json.dumps({"error": "missing or invalid mneva token"}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"www-authenticate", b"Bearer"),
                (b"content-length", str(len(body)).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


def build_app(token: str, allow_hosts: Iterable[str] = ()) -> ASGIApp:
    """The full ASGI app: token gate in front of the reduced MCP server."""
    if not _TOKEN_SHAPE.fullmatch(token):
        raise ValueError("mneva token must be at least 32 hex characters")
    return TokenGate(build_server(allow_hosts).streamable_http_app(), token)


@click.command("remote")
@click.option("--port", default=DEFAULT_PORT, type=int, show_default=True)
@click.option(
    "--allow-host",
    "allow_hosts",
    multiple=True,
    help="Public hostname of your tunnel, e.g. memory.example.org. Repeatable.",
)
def remote_command(port: int, allow_hosts: tuple[str, ...]) -> None:
    """Serve mneva to cloud agents (Muse, Claude web) through your own tunnel.

    Listens on 127.0.0.1 only. Point a tunnel such as cloudflared at the local
    address, pass its hostname with --allow-host, and give the agent the
    public URL. Anyone with the URL can read your memories: keep it private.
    """
    from mneva import mcp_server as local

    # This process serves only the remote endpoint, so its reads show up as
    # "remote" in the attribution log. Set here, not in build_app, so tests
    # and library callers do not have their environment changed under them.
    os.environ["MNEVA_MCP_CLIENT"] = REMOTE_CLIENT
    local._auto_init()
    home = ensure_home()
    try:
        token = load_config(home).token
        app = build_app(token, allow_hosts)
    except (ConfigError, ValueError) as e:
        raise click.ClickException(str(e)) from e
    click.echo(f"mneva remote: http://127.0.0.1:{port}/{token}/mcp")
    click.echo(
        f"  Tunnel target: http://127.0.0.1:{port}   (or send 'Authorization: Bearer <token>' to /mcp)"
    )
    if allow_hosts:
        for host in allow_hosts:
            click.echo(f"  Agent URL:     https://{host}/{token}/mcp")
    else:
        click.echo("  No --allow-host given: only local requests are accepted.")
    click.echo("  The URL contains your token. Anyone who has it can read your memories.")
    import uvicorn

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        access_log=False,
    )
