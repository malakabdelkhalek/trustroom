"""Record one real run with Claude, and play it again without a key.

Only Claude's answers and the person's choices are saved. In a replay the whole
network runs for real: identities, offers, audits, secret students and trust.
Claude's saved answer is used only if the network asks exactly the same question.
"""
import json
import random
from collections.abc import Callable
from datetime import date
from pathlib import Path

from . import school
from .agents import World
from .ai import MODEL, AIUnavailable, ask_claude

FILE = Path(__file__).with_name("claude_run.json")
SEED = 2026  # the same secret students every time, so Claude is asked the same things


def fresh_world() -> World:
    return World(rng=random.Random(SEED), rivals=True, history=4)


class Recording:
    """Claude's saved answers. Can be used in place of `ask_claude`."""

    def __init__(self, data: dict):
        self.date = data["date"]
        self.model = data["model"]
        self._choices = data["choices"]
        self._answers: dict[str, list[str]] = {}
        for call in data["calls"]:
            self._answers.setdefault(call["prompt"], []).append(call["answer"])

    def ask(self, prompt: str) -> str:
        if not self._answers.get(prompt):
            raise AIUnavailable("the recording has no answer to this question")
        return self._answers[prompt].pop(0)

    def judge(self, dispute: dict) -> str:
        return self._choices.get(dispute["note"], dispute["first"])


def load(file: Path = FILE) -> Recording | None:
    return Recording(json.loads(file.read_text(encoding="utf-8"))) if file.exists() else None


def record(
    choose: Callable[[dict], str], ask: Callable[[str], str] = ask_claude, file: Path = FILE
) -> World:
    """Run one job with Claude and save it. `choose` is the person deciding."""
    ask("Answer with the word ready.")  # fails now, not halfway, if Claude cannot be reached
    calls, choices, failures = [], {}, []

    def ask_and_save(prompt: str) -> str:
        try:
            answer = ask(prompt)
        except AIUnavailable as error:
            failures.append(error)
            raise
        calls.append({"prompt": prompt, "answer": answer})
        return answer

    def judge(dispute: dict) -> str:
        if dispute["note"] not in choices:
            choices[dispute["note"]] = choose(dispute)
        return choices[dispute["note"]]

    world = fresh_world()
    world.use_ai(ask_and_save)
    students, _ = school.make_school()
    world.run_job(students, judge)
    if failures:
        raise failures[0]  # never save half a run
    data = {"date": date.today().isoformat(), "model": MODEL, "choices": choices, "calls": calls}
    file.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return world
