"""Auto-apply with undo (spec p1-web-users, acceptance 14a to 14c).

Learned edits apply by themselves only when every gate passes; anything else
stays a proposal. Every auto-apply keeps a snapshot that `mneva learn --undo`
restores byte for byte. A fake provider stands in for the model.
"""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from click.testing import CliRunner

from mneva import learn as learn_mod
from mneva import learn_auto
from mneva.cli import app
from mneva.history import Prompt
from mneva.learn_apply import PROFILE_LIMIT_CHARS, Edit, apply_edits, auto_apply, never_hit, undo
from mneva.learn_evidence import Ledger, local_day
from mneva.store import Record, iter_records, read_record, write_record

DAY1 = datetime(2026, 5, 3, 12, tzinfo=UTC)
DAY2 = DAY1 + timedelta(days=1)


def _user(text: str, when: datetime = DAY1) -> Prompt:
    return Prompt(source="claude-code", when=when, text=text)


# --- evidence: verbatim user quotes, counted by day ------------------------


def test_a_quote_found_only_in_assistant_text_is_dropped() -> None:
    ledger = Ledger()
    prompts = [
        _user("帮我把这一页翻译一下"),
        Prompt(source="web", when=DAY1, text="你之前说过你想要法语回答", role="assistant"),
    ]
    raw = [
        {"fact": "wants answers in French", "quotes": ["你想要法语回答"], "same_as": None},
        {"fact": "translates pages", "quotes": ["把这一页翻译"], "same_as": None},
    ]
    touched = ledger.add(raw, prompts)
    assert len(touched) == 1
    assert ledger.facts[touched[0]]["fact"] == "translates pages"


def test_short_or_missing_quotes_do_not_count() -> None:
    ledger = Ledger()
    raw = [
        {"fact": "a", "quotes": ["帮我"], "same_as": None},
        {"fact": "b", "quotes": [], "same_as": None},
        "2026-05-03: an old-style fact with no quote",
    ]
    assert ledger.add(raw, [_user("帮我把这一页翻译一下")]) == []


def test_the_same_fact_on_a_later_day_adds_a_day(tmp_mneva_home: Path) -> None:
    ledger = Ledger()
    (fid,) = ledger.add([{"fact": "用中文", "quotes": ["请用中文回答"], "same_as": None}], [_user("请用中文回答我", DAY1)])
    assert ledger.day_counts([fid]) == {fid: 1}
    ledger.save(tmp_mneva_home)

    again = Ledger.load(tmp_mneva_home)
    raw = [{"fact": "answers in Chinese", "quotes": ["以后都用中文回答"], "same_as": fid}]
    assert again.add(raw, [_user("以后都用中文回答", DAY2)]) == [fid]
    assert again.day_counts([fid]) == {fid: 2}
    assert again.facts[fid]["fact"] == "answers in Chinese"  # newest wording


def test_one_prompt_repeated_on_two_days_counts_twice() -> None:
    ledger = Ledger()
    raw = [{"fact": "用中文", "quotes": ["请用中文回答"], "same_as": None}]
    (fid,) = ledger.add(raw, [_user("请用中文回答", DAY1), _user("请用中文回答 谢谢", DAY2)])
    assert ledger.day_counts([fid]) == {fid: 2}


def test_old_evidence_is_forgotten() -> None:
    ledger = Ledger()
    (fid,) = ledger.add([{"fact": "x", "quotes": ["请用中文回答"], "same_as": None}], [_user("请用中文回答", DAY1)])
    ledger.prune(datetime.fromisoformat(local_day(DAY1)).date() + timedelta(days=31))
    assert fid not in ledger.facts


# --- the four gates (14a) ---------------------------------------------------


PROJECTS = "aaaa000000000001"
LONG = "2. **大项目**。" + "这里写了很多背景和约定。" * 20
# Like a real profile: one line per project holds its progress and its rules.
USER_BODY = f"## 我在做的事\n\n1. **花园日记**。给园丁用的 App。当前阶段: 内测。规则: 数据必须和官方一致。\n{LONG}"


@pytest.fixture
def home(tmp_mneva_home: Path) -> Path:
    # A section mneva learned (hash stored) and one the user wrote.
    apply_edits([Edit(op="add", id=None, body="## 偏好\n\n- 用中文回答", reason="r")], tmp_mneva_home)
    user = Record(id=PROJECTS, scope="profile", lifespan="permanent", tool="mneva-profile",
                  body=USER_BODY, source="profile-file#我在做的事")
    write_record(user, home=tmp_mneva_home)
    return tmp_mneva_home


def _learned(home: Path) -> Record:
    (record,) = [r for r in iter_records(home=home) if r.source == "mneva learn"]
    return record


DAYS = {"F1": 2, "F2": 1}


def _append(rid: str, line: str = "- 先给结论", facts: tuple[str, ...] = ("F1",)) -> Edit:
    return Edit(op="append", id=rid, body=line, reason="r", facts=list(facts))


def _update(rid: str, old: str, new: str, *, status: bool = False) -> Edit:
    return Edit(op="update", id=rid, body=new, reason="r", facts=["F1"], old=old, status=status)


def test_well_evidenced_edits_to_a_learned_section_apply(home: Path) -> None:
    rid = _learned(home).id
    applied, held = auto_apply([_append(rid), _update(rid, "用中文回答", "用中文回答, 术语附英文")], home, DAYS)
    assert [e.id for e in applied] == [rid, rid] and held == []
    assert read_record(rid, home=home).body == "## 偏好\n\n- 用中文回答, 术语附英文\n- 先给结论"
    # Still mneva's own section, so a later run may change it again.
    applied, held = auto_apply([_update(rid, "先给结论", "先给结论, 再展开")], home, DAYS)
    assert len(applied) == 1 and held == []


def test_add_with_two_day_facts_applies(home: Path) -> None:
    applied, held = auto_apply([Edit(op="add", id=None, body="## 工具\n\n- Claude Code", reason="r", facts=["F1"])], home, DAYS)
    assert len(applied) == 1 and held == []
    assert any("Claude Code" in r.body for r in iter_records(home=home))


@pytest.mark.parametrize(
    ("make", "why"),
    [
        (lambda h: _append(_learned(h).id, facts=("F2",)), "one day"),
        (lambda h: _append(_learned(h).id, facts=("F1", "F9")), "one day"),  # F9: dropped, no user quote
        (lambda h: _append(_learned(h).id, facts=()), "quote"),
        (lambda h: _append(_learned(h).id, "- 我的签证在续"), "never"),
        (lambda h: _append(_learned(h).id, "- " + "长" * PROFILE_LIMIT_CHARS), "no room"),
        (lambda h: _update(PROJECTS, "**花园日记**", "**菜园日记**"), "you wrote"),
        # Called progress by the model, but code can tell it is not only that.
        (lambda h: _update(PROJECTS, "规则: 数据必须和官方一致", "数据大致一致", status=True), "rule"),
        (lambda h: _update(PROJECTS, "和官方一致", "大致一致", status=True), "rule"),  # half of the rule's sentence
        (lambda h: _update(PROJECTS, "给园丁用的 App。", "", status=True), "delete"),
        (lambda h: _update(PROJECTS, LONG, "都做完了", status=True), "long"),
        (lambda h: Edit(op="remove", id=_learned(h).id, body=None, reason="r", facts=["F1"]), "remove"),
    ],
)
def test_edits_that_miss_a_gate_stay_proposals(home: Path, make, why: str) -> None:
    edit = make(home)
    before = {r.id: r.body for r in iter_records(home=home)}
    applied, held = auto_apply([edit], home, DAYS)
    assert applied == [] and len(held) == 1 and why in held[0].hold
    assert {r.id: r.body for r in iter_records(home=home)} == before


def test_progress_in_a_section_the_user_wrote_updates_and_nothing_else_changes(home: Path) -> None:
    before = read_record(PROJECTS, home=home)
    edits = [
        _update(PROJECTS, "当前阶段: 内测", "当前阶段: 提交应用商店", status=True),
        _append(PROJECTS, "3. **播客**。当前阶段: 录第一期。"),
    ]
    applied, held = auto_apply(edits, home, DAYS)
    assert len(applied) == 2 and held == []
    after = read_record(PROJECTS, home=home)
    assert after.body == before.body.replace("当前阶段: 内测", "当前阶段: 提交应用商店") + "\n3. **播客**。当前阶段: 录第一期。"
    assert replace(after, body=before.body) == before


def test_a_section_the_user_wrote_stays_theirs_after_an_automatic_edit(home: Path) -> None:
    auto_apply([_append(PROJECTS, "3. **播客**。")], home, DAYS)
    applied, held = auto_apply([_update(PROJECTS, "**花园日记**", "**菜园日记**")], home, DAYS)
    assert applied == [] and "you wrote" in held[0].hold


def test_a_learned_section_the_user_edited_counts_as_theirs(home: Path) -> None:
    record = _learned(home)
    write_record(replace(record, body=record.body + "\n- 我自己加的"), home=home, overwrite=True)
    reword = _update(record.id, "我自己加的", "别的")
    applied, held = auto_apply([reword], home, DAYS)
    assert applied == [] and "you wrote" in held[0].hold
    # An added line does not hand the section back to mneva, and neither does its undo.
    auto_apply([_append(record.id)], home, DAYS)
    assert auto_apply([reword], home, DAYS)[0] == []
    undo(home)
    assert auto_apply([replace(reword, facts=["F3"])], home, {"F3": 2})[0] == []


def test_the_never_list_looks_only_at_what_an_edit_puts_in(home: Path) -> None:
    write_record(Record(id="cccc000000000001", scope="profile", lifespan="permanent", tool="cli",
                        body="## 配合\n\n- 填密钥留给我"), home=home)
    applied, held = auto_apply([_append("cccc000000000001")], home, DAYS)
    assert len(applied) == 1 and held == []


def test_a_full_profile_still_takes_edits_that_do_not_grow_it(home: Path) -> None:
    write_record(Record(id="cccc000000000001", scope="profile", lifespan="permanent", tool="cli",
                        body="## 长\n\n" + "长" * PROFILE_LIMIT_CHARS), home=home)
    applied, held = auto_apply([_update(PROJECTS, "当前阶段: 内测", "当前阶段: 公测", status=True), _append(PROJECTS)], home, DAYS)
    assert len(applied) == 1 and "no room" in held[0].hold


def test_never_list_in_code() -> None:
    assert never_hit("- 用中文回答, 先给结论") is None
    assert never_hit("- my password is hunter2") is not None
    assert never_hit("- key sk-abcdefghijklmnopqrstuv") is not None
    assert never_hit("- 在办 H-1B 签证") is not None
    assert never_hit("- 最近在吃抗抑郁的药") is not None
    assert never_hit("- 房贷还有 30 万") is not None


# --- snapshot and undo (14b) -------------------------------------------------


def test_undo_restores_every_file_byte_for_byte(home: Path) -> None:
    rid = _learned(home).id
    path = home / "store" / f"{rid}.md"
    before = path.read_bytes()
    add = Edit(op="add", id=None, body="## 工具\n\n- Claude Code", reason="r", facts=["F1"])
    auto_apply([_append(rid), add], home, DAYS)
    assert len(list(iter_records(home=home))) == 3

    lines = undo(home)
    assert path.read_bytes() == before
    assert len(list(iter_records(home=home))) == 2  # the added section is gone again
    assert any("restored" in line for line in lines)
    assert undo(home) == ["Nothing to undo."]


def test_undo_leaves_a_file_edited_since_the_run_alone(home: Path) -> None:
    record = _learned(home)
    auto_apply([_append(record.id)], home, DAYS)
    write_record(replace(record, body="## 偏好\n\n- 我改过了"), home=home, overwrite=True)

    lines = undo(home)
    assert read_record(record.id, home=home).body.endswith("我改过了")
    assert any("left" in line and record.id in line for line in lines)


def test_an_undone_change_is_not_applied_again_by_itself(home: Path) -> None:
    rid = _learned(home).id
    auto_apply([_append(rid)], home, DAYS)
    undo(home)
    applied, held = auto_apply([_append(rid, "- 先说结论")], home, DAYS)
    assert applied == [] and "undid" in held[0].hold
    # Other facts may still change the section: one undo does not freeze it.
    applied, held = auto_apply([_append(rid, "- 多举例", facts=("F3",))], home, {"F3": 2})
    assert len(applied) == 1 and held == []


def test_snapshots_keep_the_newest_runs(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from mneva import learn_apply

    monkeypatch.setattr(learn_apply, "KEEP_SNAPSHOTS", 2)
    for n in range(3):
        auto_apply([Edit(op="add", id=None, body=f"## 段 {n}\n\n- x", reason="r", facts=["F1"])], home, DAYS)
    assert len(list((home / learn_apply.SNAPSHOT_DIR).iterdir())) == 2


# --- the whole run, from the command line (14a, 14b, 14c) ------------------


class TwoDayProvider:
    name = "fake"
    cost_usd = 0.0

    def __init__(self, learned_id: str) -> None:
        self.learned_id = learned_id

    def complete(self, prompt: str, *, max_tokens: int) -> str:
        if learn_mod.PROFILE_MARKER in prompt:
            fid = prompt.split("=== FACTS ===\n", 1)[1].split("]", 1)[0].lstrip("[")
            edit = {"op": "append", "id": self.learned_id, "new": "- 先给结论",
                    "reason": "多次要求先给结论", "facts": [fid]}
            return json.dumps({"edits": [edit]}, ensure_ascii=False)
        return json.dumps({"facts": [{"fact": "wants the conclusion first", "quotes": ["先给结论, 再展开"], "same_as": None}]})


@pytest.fixture
def cli_home(home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    claude_dir = tmp_path / "claude"
    claude_dir.mkdir()
    rows = [
        {"display": f"先给结论, 再展开 ({n})", "pastedContents": {}, "timestamp": int(when.timestamp() * 1000),
         "project": "x", "sessionId": "s"}
        for n, when in enumerate((DAY1, DAY2))
    ]
    (claude_dir / "history.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(claude_dir))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "no-codex"))
    fake = TwoDayProvider(_learned(home).id)
    monkeypatch.setattr(learn_mod, "make_providers", lambda backend, **kw: (fake, fake))
    return home


def test_cli_run_applies_by_itself_and_undo_rolls_it_back(cli_home: Path) -> None:
    rid = _learned(cli_home).id
    before = (cli_home / "store" / f"{rid}.md").read_bytes()
    runner = CliRunner()

    result = runner.invoke(app, ["learn"])
    assert result.exit_code == 0, result.output
    assert read_record(rid, home=cli_home).body.endswith("先给结论")
    assert "mneva learn --undo" in result.output
    assert not (cli_home / learn_mod.PROPOSAL_FILE).exists()

    result = runner.invoke(app, ["learn", "--undo"])
    assert result.exit_code == 0, result.output
    assert (cli_home / "store" / f"{rid}.md").read_bytes() == before


def test_held_edits_are_saved_even_when_the_report_cannot_be_printed(cli_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class OneHeld(TwoDayProvider):
        def complete(self, prompt: str, *, max_tokens: int) -> str:
            answer = json.loads(super().complete(prompt, max_tokens=max_tokens))
            if "edits" in answer:
                answer["edits"].append({**answer["edits"][0], "new": "- 每周汇报", "facts": []})
            return json.dumps(answer, ensure_ascii=False)

    def ascii_only(message: str = "", **kwargs: object) -> None:
        message.encode("ascii")

    fake = OneHeld(_learned(cli_home).id)
    monkeypatch.setattr(learn_mod, "make_providers", lambda backend, **kw: (fake, fake))
    monkeypatch.setattr(learn_mod.click, "echo", ascii_only)
    with pytest.raises(UnicodeEncodeError):
        learn_mod.new_proposal(cli_home, backend="claude-code", from_start=False)
    saved = json.loads((cli_home / learn_mod.PROPOSAL_FILE).read_text(encoding="utf-8"))
    assert [e["body"] for e in saved["edits"]] == ["- 每周汇报"]
    assert [e["body"] for e in saved["applied"]] == ["- 先给结论"]


def test_review_mode_applies_nothing_without_an_accept(cli_home: Path) -> None:
    rid = _learned(cli_home).id
    runner = CliRunner()
    result = runner.invoke(app, ["learn", "--mode", "review"])
    assert result.exit_code == 0, result.output
    assert learn_mod.learn_mode(cli_home) == "review"

    result = runner.invoke(app, ["learn"])
    assert result.exit_code == 0, result.output
    assert read_record(rid, home=cli_home).body == "## 偏好\n\n- 用中文回答"
    assert json.loads((cli_home / learn_mod.PROPOSAL_FILE).read_text(encoding="utf-8"))["edits"]

    runner.invoke(app, ["learn", "--mode", "auto"])
    assert learn_mod.learn_mode(cli_home) == "auto"


def test_a_held_proposal_does_not_stop_the_daily_run_in_auto_mode(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(learn_auto.OFF_VAR, raising=False)
    monkeypatch.setattr(learn_auto.shutil, "which", lambda name: "/bin/claude")
    (home / learn_mod.PROPOSAL_FILE).write_text('{"edits": []}', encoding="utf-8")
    now = datetime.now(UTC)
    assert learn_auto.should_start(home, now)
    learn_mod.set_learn_mode(home, "review")
    assert not learn_auto.should_start(home, now)


def test_a_write_failing_partway_still_leaves_what_was_applied_undoable(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from mneva import learn_apply

    rid = _learned(home).id
    before = (home / "store" / f"{rid}.md").read_bytes()
    real_write = learn_apply._write
    calls = {"n": 0}

    def flaky(edit, *args):
        calls["n"] += 1
        if calls["n"] == 2:
            raise OSError("disk full")
        return real_write(edit, *args)

    monkeypatch.setattr(learn_apply, "_write", flaky)
    add = Edit(op="add", id=None, body="## 工具\n\n- Claude Code", reason="r", facts=["F1"])
    with pytest.raises(OSError):
        auto_apply([_append(rid), add], home, DAYS)
    monkeypatch.setattr(learn_apply, "_write", real_write)

    assert any("restored" in line for line in undo(home))
    assert (home / "store" / f"{rid}.md").read_bytes() == before


def test_undo_goes_on_when_one_file_cannot_be_restored(home: Path) -> None:
    from mneva import learn_apply

    rid = _learned(home).id
    add = Edit(op="add", id=None, body="## 工具\n\n- Claude Code", reason="r", facts=["F1"])
    auto_apply([_append(rid), add], home, DAYS)
    (run,) = list((home / learn_apply.SNAPSHOT_DIR).iterdir())
    (run / f"{rid}.md").unlink()  # e.g. removed by a cleanup tool

    lines = undo(home)
    assert any("could not restore" in line and rid in line for line in lines)
    assert any("which the update added" in line for line in lines)
    assert undo(home) == ["Nothing to undo."]


# --- names and numbers must come from the cited quotes ---------------------
# 12/17 on the founder's PC: an update said "公测 (Vercel)" while the fact it
# cited never mentioned Vercel; only an uncited one-day fact did.


def test_a_name_no_cited_quote_says_keeps_the_edit_a_proposal(home: Path) -> None:
    edit = _update(PROJECTS, "当前阶段: 内测", "当前阶段: 公测\uff08Vercel\uff09", status=True)
    applied, held = auto_apply([edit], home, DAYS, fact_quotes={"F1": ["这周开始公测了"]})
    assert applied == [] and "Vercel" in held[0].hold


def test_a_name_a_cited_quote_says_applies(home: Path) -> None:
    edit = _update(PROJECTS, "当前阶段: 内测", "当前阶段: 公测\uff08Vercel\uff09", status=True)
    applied, held = auto_apply([edit], home, DAYS, fact_quotes={"F1": ["这周在 vercel 上开始公测了"]})
    assert len(applied) == 1 and held == []


def test_numbers_count_as_details_and_names_already_in_the_section_pass(home: Path) -> None:
    rid = "cccc000000000001"
    write_record(Record(id=rid, scope="profile", lifespan="permanent", tool="cli",
                        body="## 工具\n\n- 写代码用 Claude Code"), home=home)
    quotes = {"F1": ["帮我准备下周的发布"]}
    applied, held = auto_apply([_append(rid, "- 发布前先跑 Claude Code 检查")], home, DAYS, fact_quotes=quotes)
    assert len(applied) == 1
    applied, held = auto_apply([_append(rid, "- 每天 30 分钟复盘")], home, DAYS, fact_quotes=quotes)
    assert applied == [] and "30" in held[0].hold


def test_plain_english_words_and_sentence_starts_are_not_checked(home: Path) -> None:
    rid = _learned(home).id
    edit = _append(rid, "- Ships the beta on Friday. Then writes the notes.")
    applied, held = auto_apply([edit], home, DAYS, fact_quotes={"F1": ["we ship the beta on friday"]})
    assert len(applied) == 1 and held == []


def test_the_ledger_hands_out_the_quotes_of_the_facts_asked_for() -> None:
    ledger = Ledger()
    raw = [{"fact": "ships on Vercel", "quotes": ["上线用 vercel 部署"], "same_as": None}]
    (fid,) = ledger.add(raw, [_user("今天上线用 vercel 部署")])
    assert ledger.quotes([fid, "F99"]) == {fid: ["上线用 vercel 部署"], "F99": []}
