"""How fair and how strict are the secret students? Run: python measure.py"""
import random

from trustroom import attacks, school
from trustroom.agents import Analyst, World
from trustroom.identity import KeyPair
from trustroom.network import Rejected

ROUNDS = 2000


class Guesser(Analyst):
    """Answers "maths" for everyone without reading the notes."""

    def on_task(self, task_id, kind, task_input):
        dropped = school.dropped_students(task_input["students"])
        self.submit(task_id, {"needs": {s["id"]: "maths" for s in dropped}}, "done")


def times_accepted(make_only_guesser: bool) -> int:
    students, _ = school.make_school()
    accepted = 0
    for _ in range(ROUNDS):
        world = World()
        if make_only_guesser:
            Guesser(world.network, "Guesser", KeyPair(), "Guess Ltd")
            world.network.stop(world.analyst.id, "test", "only the guesser is left")
        try:
            world.principal.request("analyse", {"students": students})
            accepted += 1
        except Rejected:
            pass
    return accepted


class Swapper(Analyst):
    """Reads the notes, then gives some students the wrong need on purpose."""

    swaps = 0

    def on_task(self, task_id, kind, task_input):
        dropped = school.dropped_students(task_input["students"])
        needs = {s["id"]: school.guess_need(s["note"]) for s in dropped}
        for student in random.sample(dropped, self.swaps):
            name = student["id"]
            needs[name] = random.choice([need for need in school.NEEDS if need != needs[name]])
        self.submit(task_id, {"needs": needs}, "done")


def swaps_accepted(swaps: int) -> tuple[int, int, int]:
    """Return (jobs accepted, wrong needs kept quietly, wrong needs made)."""
    students, true_needs = school.make_school()
    accepted = quiet = made = 0
    for _ in range(ROUNDS):
        world = World()
        swapper = Swapper(world.network, "Swapper", KeyPair(), "Swap Ltd")
        swapper.swaps = swaps
        world.network.stop(world.analyst.id, "test", "only the swapper is left")
        try:
            task = world.principal.request("analyse", {"students": students})
        except Rejected:
            continue
        accepted += 1
        disputed = {d["student"] for d in task.disputes}
        for name, need in task.result["needs"].items():
            wrong = need != true_needs[name]
            made += wrong
            quiet += wrong and name not in disputed
    return accepted, quiet, made


if __name__ == "__main__":
    honest, guesser = times_accepted(False), times_accepted(True)
    print(f"Honest agent wrongly rejected: {100 * (1 - honest / ROUNDS):.1f}% of {ROUNDS}")
    print(f"Guessing agent accepted:       {100 * guesser / ROUNDS:.1f}% of {ROUNDS}")
    for hidden in (1, 3, 6):
        attacks.RogueAnalyst.hide = hidden
        results = [attacks._times_fooled(count, ROUNDS)[0] for count in (0, 10)]
        shares = " -> ".join(f"{100 * r / ROUNDS:.1f}%" for r in results)
        print(f"Two partners hide {hidden}: gets through {shares} with secret students")
    for swaps in (3, 8):
        accepted, quiet, made = swaps_accepted(swaps)
        print(
            f"Swaps {swaps} of 25 needs: accepted {100 * accepted / ROUNDS:.1f}%. "
            f"Of the wrong needs in accepted work, {100 * quiet / max(made, 1):.1f}% reached the plan without a person seeing them"
        )
