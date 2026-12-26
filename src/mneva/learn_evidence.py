"""learn_evidence.py: the facts learning found, each backed by the user's own words.

The extract step returns every fact with short verbatim quotes. A quote counts
only when it appears in a ``role: "user"`` prompt: an AI reply can be phrased as
"you said you want French", so the model's word is not enough. The day each
quote was typed is kept for KEEP_DAYS, so one fact can collect evidence across
the daily runs; auto-apply needs two different days (learn_apply.py).

This is bookkeeping, not memory: deleting the file only resets the day counts.
Spec: .claude/specs/p1-web-users.spec.md, "Auto-apply with undo".
"""
from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from mneva.history import Prompt

EVIDENCE_FILE = "learn-evidence.json"
KEEP_DAYS = 30
# A fact older than this is out of the profile's "now" anyway.
MAX_FACTS = 400
# How many known facts the extract step sees, newest first, to link repeats.
PROMPT_FACTS = 200
# Shorter quotes ("帮我", "thanks") match almost any prompt and prove nothing.
MIN_QUOTE_CHARS = 5


def local_day(when: datetime) -> str:
    """The day on the user's own clock: "two different days" means theirs, not UTC's."""
    return when.astimezone().date().isoformat()


def _norm(text: str) -> str:
    return " ".join(text.split()).casefold()


@dataclass
class Ledger:
    # id -> {"fact": str, "quotes": {quote: [day, ...]}}
    facts: dict[str, dict[str, Any]] = field(default_factory=dict)
    next_id: int = 1

    @classmethod
    def load(cls, home: Path) -> Ledger:
        try:
            raw = json.loads((home / EVIDENCE_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        if not isinstance(raw, dict) or not isinstance(raw.get("facts"), dict):
            return cls()
        next_id = raw.get("next_id")
        return cls(facts=raw["facts"], next_id=next_id if isinstance(next_id, int) else 1)

    def save(self, home: Path) -> None:
        value = {"next_id": self.next_id, "facts": self.facts}
        (home / EVIDENCE_FILE).write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")

    def _days(self, fid: str) -> set[str]:
        quotes = self.facts.get(fid, {}).get("quotes", {})
        return {d for days in quotes.values() for d in days}

    def day_counts(self, ids: Iterable[str]) -> dict[str, int]:
        return {fid: len(self._days(fid)) for fid in ids}

    def quotes(self, ids: Iterable[str]) -> dict[str, list[str]]:
        """The user's own words behind each fact, for the names-and-numbers gate."""
        return {fid: list(self.facts.get(fid, {}).get("quotes", {})) for fid in ids}

    def _newest(self, fid: str) -> str:
        return max(self._days(fid), default="")

    def prune(self, today: date) -> None:
        cutoff = (today - timedelta(days=KEEP_DAYS)).isoformat()
        kept = sorted((f for f in self.facts if self._newest(f) >= cutoff), key=self._newest, reverse=True)
        self.facts = {f: self.facts[f] for f in kept[:MAX_FACTS]}

    def known(self) -> str:
        """Known facts for the extract prompt, newest first, so a repeat reuses its id."""
        ids = sorted(self.facts, key=self._newest, reverse=True)[:PROMPT_FACTS]
        return "\n".join(f"[{fid}] {self.facts[fid]['fact']}" for fid in ids)

    def lines(self, ids: Iterable[str]) -> list[str]:
        """Facts for the merge prompt: id, last day seen, how many days, text."""
        return [
            f"[{fid}] {self._newest(fid)}, seen on {len(self._days(fid))} day(s): {self.facts[fid]['fact']}"
            for fid in ids
        ]

    def add(self, raw_facts: Iterable[Any], prompts: list[Prompt]) -> list[str]:
        """Keep the facts whose quotes the user typed; return their ids, in order, once each."""
        typed = [(_norm(p.text), local_day(p.when)) for p in prompts if p.role == "user"]
        touched: list[str] = []
        for raw in raw_facts:
            if not isinstance(raw, dict) or not isinstance(raw.get("fact"), str) or not raw["fact"].strip():
                continue
            verified: dict[str, set[str]] = {}
            for quote in raw.get("quotes") or []:
                if not isinstance(quote, str) or len(_norm(quote)) < MIN_QUOTE_CHARS:
                    continue
                days = {day for text, day in typed if _norm(quote) in text}
                if days:
                    verified.setdefault(quote.strip(), set()).update(days)
            if not verified:
                continue
            fid = raw.get("same_as")
            if not isinstance(fid, str) or fid not in self.facts:
                fid = f"F{self.next_id}"
                self.next_id += 1
                self.facts[fid] = {"fact": "", "quotes": {}}
            entry = self.facts[fid]
            entry["fact"] = raw["fact"].strip()
            for quote, days in verified.items():
                entry["quotes"][quote] = sorted(set(entry["quotes"].get(quote, [])) | days)
            if fid not in touched:
                touched.append(fid)
        return touched
