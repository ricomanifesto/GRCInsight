"""Per-admission first-route selection from bounded primary deadline observations."""

from dataclasses import dataclass, field
import json
import re
import time
from typing import Literal

from services.openrouter_client import GenerationMode, OpenRouterError

WINDOW = 24 * 3600
COOLDOWN = 6 * 3600
STAGES = {GenerationMode.TEXT: "analysis", GenerationMode.REPORT_PLAN: "report_plan"}
KEY = re.compile(r"(?:run:[0-9]{1,20}|digest:[a-f0-9]{40})")
History = dict[str, list[tuple[str, int]]]


def now_seconds() -> int:
    return int(time.time())


def _unique(pairs: list[tuple[str, object]]) -> dict:
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate deadline field")
    return dict(pairs)


def _history(raw: bytes) -> History:
    """Treat malformed evidence as no history. Never persist unvalidated fields."""
    try:
        data = json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return {}
    if (
        not isinstance(data, dict)
        or type(data.get("version")) is not int
        or data.pop("version") != 1
        or not data.keys() <= set(STAGES.values())
    ):
        return {}
    history: History = {}
    for stage, rows in data.items():
        if not isinstance(rows, list) or not 1 <= len(rows) <= 2:
            return {}
        entries: list[tuple[str, int]] = []
        for row in rows:
            if not isinstance(row, list) or len(row) != 2:
                return {}
            key, at = row
            if (
                not isinstance(key, str)
                or not KEY.fullmatch(key)
                or type(at) is not int
                or not 0 < at <= now_seconds()
                or (entries and (key == entries[-1][0] or at < entries[-1][1]))
            ):
                return {}
            entries.append((key, at))
        history[stage] = entries
    return history


@dataclass(frozen=True)
class StageChoice:
    mode: GenerationMode
    decision: Literal["default", "diverted", "probe"]

    @property
    def paid_first(self) -> bool:
        return (self.mode is GenerationMode.REPORT_PLAN) != (self.decision == "diverted")

    @property
    def allow_backup(self) -> bool:
        return self.mode is GenerationMode.TEXT and self.decision == "default"


@dataclass
class StageRouting:
    """One ordinary request acts as the probe. No probe runs outside generation."""

    admission: str = ""
    history: History = field(default_factory=dict)
    changed: bool = False
    choices: list[StageChoice] = field(default_factory=list)

    @classmethod
    def load(cls, admission: str, raw: bytes) -> "StageRouting":
        if not KEY.fullmatch(admission):
            raise ValueError("Invalid GRC_ADMISSION_KEY")
        return cls(admission, _history(raw))

    def choose(self, mode: GenerationMode) -> StageChoice:
        now = now_seconds()
        rows = self.history.get(STAGES[mode], [])
        if any(key == self.admission for key, _ in rows):
            raise OpenRouterError("Duplicate stage admission", sent=False)
        choice = StageChoice(mode, "default")
        if len(rows) == 2 and 0 <= rows[1][1] - rows[0][1] < WINDOW:
            age = now - rows[1][1]
            if 0 <= age < WINDOW:
                choice = StageChoice(mode, "diverted" if age < COOLDOWN else "probe")
        self.choices.append(choice)
        return choice

    def observe_primary(self, mode: GenerationMode, *, timed_out: bool) -> None:
        if not self.admission:
            return
        stage = STAGES[mode]
        previous = self.history.pop(stage, [])
        self.changed |= bool(previous) or timed_out
        if timed_out:
            now = now_seconds()
            recent = [row for row in previous if 0 <= now - row[1] < WINDOW]
            self.history[stage] = [*recent[-1:], (self.admission, now)]
