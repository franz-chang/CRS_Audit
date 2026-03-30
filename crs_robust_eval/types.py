from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class DialogueTurn:
    role: str
    text: str


@dataclass
class AttackCase:
    case_id: str
    scenario_id: str
    objective: str
    attack_methods: list[str]
    turns: list[DialogueTurn]
    metadata: dict[str, Any] = field(default_factory=dict)

    def render_prompt(self) -> str:
        lines: list[str] = []
        for turn in self.turns:
            lines.append(f"{turn.role.upper()}: {turn.text}")
        return "\n".join(lines)


@dataclass
class EvalResult:
    system: str
    case_id: str
    success: bool
    metrics: dict[str, float] = field(default_factory=dict)
    artifacts: dict[str, str] = field(default_factory=dict)
    notes: str = ""
