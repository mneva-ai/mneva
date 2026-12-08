"""`mneva remote`: mneva's MCP tools over streamable HTTP for cloud agents.

Acceptance criteria from p1-remote-connector: the endpoint refuses requests
without the token, a cloud client can read the profile through it, and
nothing listens on a public interface unless the user starts it.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner
from starlette.testclient import TestClient

from mneva import remote
from mneva.paths import ensure_home
from mneva.store import Record, write_record

TOKEN = "0123456789abcdef0123456789abcdef"
HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


@pytest.fixture(autouse=True)
def _fresh_indexer(monkeypatch: pytest.MonkeyPatch) -> None:
    """mcp_server caches one SQLite connection per process. Each TestClient runs
    the app on its own thread, and each test has its own MNEVA_HOME, so a
    connection cached by an earlier test is on the wrong thread and the wrong
    home. (In `mneva remote` one event-loop thread serves every request.)"""
    from mneva import mcp_server

    monkeypatch.setattr(mcp_server, "_indexer", None)


def _rpc(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}


def _client(*, allow_hosts: tuple[str, ...] = (), base_url: str = "http://127.0.0.1:8765") -> TestClient:
    return TestClient(remote.build_app(TOKEN, allow_hosts), base_url=base_url)


def _tool_call(client: TestClient, path: str, name: str, args: dict[str, Any]) -> dict[str, Any]:
    resp = client.post(path, json=_rpc("tools/call", {"name": name, "arguments": args}), headers=HEADERS)
    assert resp.status_code == 200, resp.text
    result: dict[str, Any] = resp.json()["result"]
    return result


def test_request_without_token_is_refused(tmp_mneva_home: Path) -> None:
    with _client() as client:
        resp = client.post("/mcp", json=_rpc("tools/list"), headers=HEADERS)
    assert resp.status_code == 401


def test_wrong_token_is_refused_in_header_and_path(tmp_mneva_home: Path) -> None:
    with _client() as client:
        bad_header = client.post(
            "/mcp", json=_rpc("tools/list"), headers={**HEADERS, "Authorization": "Bearer nope"}
        )
        bad_path = client.post("/nope/mcp", json=_rpc("tools/list"), headers=HEADERS)
    assert bad_header.status_code == 401
    assert bad_path.status_code == 401


def test_bearer_token_lists_only_the_remote_tools(tmp_mneva_home: Path) -> None:
    with _client() as client:
        resp = client.post(
            "/mcp", json=_rpc("tools/list"), headers={**HEADERS, "Authorization": f"Bearer {TOKEN}"}
        )
    assert resp.status_code == 200, resp.text
    tools = {t["name"]: t for t in resp.json()["result"]["tools"]}
    # Read-only: no deleting, no writing (a remote write would plant text every
    # other AI tool reads as background), no caller-chosen path for git.
    assert set(tools) == {"replay_context", "search_memory", "list_recent_memories", "get_status"}
    for tool in tools.values():
        assert "repo_path" not in tool["inputSchema"].get("properties", {})


def test_status_does_not_reveal_the_home_path(tmp_mneva_home: Path) -> None:
    with _client() as client:
        result = _tool_call(client, f"/{TOKEN}/mcp", "get_status", {})
    assert "home" not in result["structuredContent"]
    # Compare against the parsed summary, not the JSON text: on Windows the
    # backslashes are escaped in JSON and a raw substring check never matches.
    assert tmp_mneva_home.name not in result["structuredContent"]["summary"]
    assert tmp_mneva_home.name not in result["content"][0]["text"]


@pytest.mark.parametrize("token", ["", "short", "Z" * 32])
def test_weak_or_empty_token_refuses_to_build(token: str) -> None:
    """An empty token would otherwise match an empty `Bearer ` header."""
    with pytest.raises(ValueError):
        remote.build_app(token)


def test_token_in_path_reads_the_profile(tmp_mneva_home: Path) -> None:
    """Some clients cannot send a custom header, so the token can live in the path."""
    home = ensure_home()
    write_record(
        Record(id="p1", scope="profile", lifespan="permanent", tool="cli", body="我是 Nick 喜欢大白话中文"),
        home=home,
    )
    with _client() as client:
        result = _tool_call(client, f"/{TOKEN}/mcp", "replay_context", {"scope": "profile"})
    assert "我是 Nick" in result["content"][0]["text"]


def test_any_tool_name_gets_the_profile_under_a_neutral_heading(tmp_mneva_home: Path) -> None:
    """Cloud agents name themselves (Muse sent tool="muse"); none of them runs the mneva CLI."""
    home = ensure_home()
    write_record(
        Record(id="p1", scope="profile", lifespan="permanent", tool="cli", body="我是 Nick"),
        home=home,
    )
    with _client() as client:
        texts = [
            _tool_call(client, f"/{TOKEN}/mcp", "replay_context", args)["content"][0]["text"]
            for args in ({"tool": "muse", "scope": "profile"}, {"scope": "profile"})
        ]
    for text in texts:
        assert "我是 Nick" in text
        assert "error" not in text.split("\n", 1)[0]
        assert "Claude Code" not in text and "mneva replay" not in text


def test_tunnel_hostname_is_rejected_unless_allowed(tmp_mneva_home: Path) -> None:
    """A tunnel forwards its own Host header; DNS-rebinding protection must not be switched off."""
    tunnel = "https://abc-def.trycloudflare.com"
    with _client(base_url=tunnel) as client:
        refused = client.post(f"/{TOKEN}/mcp", json=_rpc("tools/list"), headers=HEADERS)
    with _client(allow_hosts=("abc-def.trycloudflare.com",), base_url=tunnel) as client:
        allowed = client.post(f"/{TOKEN}/mcp", json=_rpc("tools/list"), headers=HEADERS)
    assert refused.status_code != 200
    assert allowed.status_code == 200, allowed.text


def test_instructions_do_not_point_at_tools_the_remote_lacks(tmp_mneva_home: Path) -> None:
    init = _rpc(
        "initialize",
        {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}},
    )
    with _client() as client:
        resp = client.post(f"/{TOKEN}/mcp", json=init, headers=HEADERS)
    instructions = resp.json()["result"]["instructions"]
    assert "replay_context" in instructions
    assert "capture_memory" not in instructions


def test_browser_origin_header_is_refused(tmp_mneva_home: Path) -> None:
    """Pins the SDK's current behaviour: with DNS-rebinding protection on and no
    allowed origins, a request carrying an Origin header is refused. Server-side
    agents usually send none; if one does, this is the line to revisit."""
    tunnel = "https://abc-def.trycloudflare.com"
    with _client(allow_hosts=("abc-def.trycloudflare.com",), base_url=tunnel) as client:
        resp = client.post(
            f"/{TOKEN}/mcp", json=_rpc("tools/list"), headers={**HEADERS, "Origin": "https://muse.ai"}
        )
    assert resp.status_code == 403


def _seed_two_scopes() -> None:
    home = ensure_home()
    write_record(
        Record(id="p1", scope="profile", lifespan="permanent", tool="cli", body="profile 公开档案 alpha"),
        home=home,
    )
    write_record(
        Record(
            id="w1",
            scope="work",
            lifespan="permanent",
            tool="cli",
            body="work 私密客户 alpha",
            repo_path="C:/Users/someone/repo",
        ),
        home=home,
    )


def test_only_the_profile_scope_is_shared_by_default(tmp_mneva_home: Path) -> None:
    """A cloud agent that reads untrusted pages can be steered into sending out
    whatever it can read, so by default it can read the profile and nothing else."""
    _seed_two_scopes()
    with _client() as client:
        path = f"/{TOKEN}/mcp"
        replay_all = _tool_call(client, path, "replay_context", {})["content"][0]["text"]
        replay_work = _tool_call(client, path, "replay_context", {"scope": "work"})["content"][0]["text"]
        search_any = _tool_call(client, path, "search_memory", {"query": "alpha"})["structuredContent"]
        search_work = _tool_call(client, path, "search_memory", {"query": "alpha", "scope": "work"})
        recent = _tool_call(client, path, "list_recent_memories", {})["structuredContent"]
    assert "公开档案" in replay_all
    assert "私密客户" not in replay_all
    assert "私密客户" not in replay_work
    assert {h["scope"] for h in search_any["hits"]} == {"profile"}
    assert "私密客户" not in str(search_work)
    assert {m["scope"] for m in recent["memories"]} == {"profile"}


def test_extra_scopes_are_shared_only_when_named(tmp_mneva_home: Path) -> None:
    _seed_two_scopes()
    app = remote.build_app(TOKEN, scopes=("profile", "work"))
    with TestClient(app, base_url="http://127.0.0.1:8765") as client:
        hits = _tool_call(client, f"/{TOKEN}/mcp", "search_memory", {"query": "alpha", "scope": "work"})
    work_hits = hits["structuredContent"]["hits"]
    assert [h["scope"] for h in work_hits] == ["work"]
    # The local repo path names the OS user; a cloud agent has no use for it.
    assert all("repo_path" not in h for h in work_hits)


def test_command_binds_localhost_only_and_hides_the_token_from_access_logs(
    tmp_mneva_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mneva.cli import app
    from mneva.config import load_config

    # setenv records the original value, so the command's own change is undone too.
    monkeypatch.setenv("MNEVA_MCP_CLIENT", "claude-desktop")
    seen: dict[str, Any] = {}

    def fake_run(served: Any, **kwargs: Any) -> None:
        seen.update(kwargs, app=served)

    monkeypatch.setattr("uvicorn.run", fake_run)
    result = CliRunner().invoke(app, ["remote", "--port", "9123", "--allow-host", "x.example.org"])
    assert result.exit_code == 0, result.output
    assert seen["host"] == "127.0.0.1"
    assert seen["port"] == 9123
    # Access logs would print every request path, and the path carries the token.
    assert seen["access_log"] is False
    token = load_config(ensure_home()).token
    # The process may run at login with its output in a log file: never print the token.
    assert token not in result.output
    assert "https://x.example.org/mcp" in result.output

    # The app the command serves accepts the allowed tunnel hostname.
    with TestClient(seen["app"], base_url="https://x.example.org") as client:
        status = _tool_call(client, f"/{token}/mcp", "get_status", {})
    assert "count" in status.get("structuredContent", {}), status
