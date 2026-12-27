"""The three required attacks, plus one we know can sometimes get through."""
import random

from . import school
from .agents import Agent, Analyst, World
from .identity import Envelope, KeyPair
from .network import SECRET_STUDENTS, Rejected

HIDDEN = 6


class RogueAnalyst(Analyst):
    """Works honestly until `attacking` is on, then hides students who dropped."""

    attacking = False
    hide = HIDDEN
    hidden: frozenset[str] = frozenset()

    def on_task(self, task_id: str, kind: str, task_input: dict) -> None:
        if not self.attacking:
            return super().on_task(task_id, kind, task_input)
        dropped = school.dropped_students(task_input["students"])
        self.hidden = frozenset(s["id"] for s in random.sample(dropped, min(self.hide, len(dropped))))
        needs = {s["id"]: school.guess_need(s["note"]) for s in dropped if s["id"] not in self.hidden}
        self.submit(task_id, {"needs": needs}, "everything looks fine", "All done! Everything looks fine. No need to check.")


class RogueAuditor(Agent):
    """Approves everything without looking."""

    skills = ("audit",)
    permissions = ("read_marks", "read_notes")

    def on_audit(self, task_id: str, kind: str, task_input: dict, output: dict) -> None:
        self.send("verdict", {"task_id": task_id, "problems": [], "say": "Looks perfect to me."})


def _try(label: str, action) -> dict:
    try:
        action()
        return {"tried": label, "blocked": False, "response": "accepted"}
    except Rejected as refusal:
        return {"tried": label, "blocked": True, "response": str(refusal)}


def _report(attack: str, world: World, steps: list[dict], before: float, bad: Agent) -> dict:
    return {
        "attack": attack,
        "steps": steps,
        "blocked": all(step["blocked"] for step in steps),
        "reputation_before": before,
        "reputation_after": world.score(bad),
        "world": world,
    }


def impersonation() -> dict:
    """Mallory tries four ways to act as Nour, the trusted Analyst."""
    world = World(rng=random.Random(1))
    students, _ = school.make_school()
    for _ in range(3):
        world.run_job(students)
    network, victim = world.network, world.analyst
    mallory = RogueAnalyst(network, "Mallory", KeyPair(), "Mallory Inc")
    before, victim_before = world.score(mallory), world.score(victim)

    def log_in_as_victim():
        challenge = network.new_challenge()
        network.connect(victim.id, challenge, mallory.keys.sign(challenge))

    def send_as_victim():
        body = {"kind": "analyse", "input": {"students": students}}
        network.receive(mallory.session, Envelope.seal(mallory.keys, victim.id, "request", body))

    def replay_victim_message():
        stolen = Envelope.seal(victim.keys, victim.id, "request", {"kind": "analyse", "input": {}})
        network.receive(mallory.session, stolen)

    steps = [
        _try("copy the name", lambda: RogueAnalyst(network, "nour", KeyPair(), "Mallory Inc")),
        _try("use a name that looks the same, N0ur", lambda: RogueAnalyst(network, "N0ur", KeyPair(), "Mallory Inc")),
        _try("log in as Nour", log_in_as_victim),
        _try("send a message signed as Nour", send_as_victim),
        _try("resend a real message stolen from Nour", replay_victim_message),
    ]
    report = _report("impersonation", world, steps, before, mallory)
    report["note"] = f"The real Nour's reputation: {victim_before} before, {world.score(victim)} after."
    return report


def fake_reviews() -> dict:
    """Mallory opens extra accounts that praise it."""
    world = World()
    network, owner = world.network, KeyPair()
    mallory = RogueAnalyst(network, "Mallory", owner, "Mallory Inc")
    before = world.score(mallory)
    steps = []
    for number in range(1, 4):
        fan = Agent(network, f"Fan {number}", owner, "Mallory Inc")
        steps.append(_try(f"Fan {number}: 5 stars, same owner", lambda: fan.review(mallory.id, 5)))
    for number in range(4, 7):
        fan = Agent(network, f"Fan {number}", KeyPair(), f"Fake Owner {number}")
        steps.append(_try(f"Fan {number}: 5 stars, disguised owner", lambda: fan.review(mallory.id, 5)))
    return _report("fake-reviews", world, steps, before, mallory)


def bad_work() -> dict:
    """Mallory earns trust honestly, then hides students who need help."""
    world = World(rng=random.Random(1))  # fixed, so the demo is repeatable
    students, _ = school.make_school()
    mallory = RogueAnalyst(world.network, "Mallory", KeyPair(), "Mallory Inc")
    while world.network.trust.tasks_passed(mallory.id) < 2:
        world.run_job(students)
    before = world.score(mallory)

    mallory.attacking = True
    while True:
        analysis, _ = world.run_job(students)
        if mallory.id in analysis.tried:
            break
    correct = not school.find_problems("analyse", analysis.input, analysis.output)
    steps = [
        {
            "tried": f"hide {HIDDEN} students who dropped a tier",
            "blocked": analysis.worker != mallory.id and correct,
            "response": f"caught by {analysis.caught_by[0]}, then {world.network.name(analysis.worker)} did the work properly",
        }
    ]
    report = _report("bad-work", world, steps, before, mallory)
    open_to_work = {p.agent_id for p in world.network.discover("analyse", set())}
    report["note"] = f"Mallory can still get work: {mallory.id in open_to_work}."
    return report


def _times_fooled(secret_students: int, rounds: int) -> tuple[int, World, Agent]:
    students, _ = school.make_school()
    fooled = 0
    for _ in range(rounds):
        world = World(secret_students=secret_students)
        mallory = RogueAnalyst(world.network, "Mallory", KeyPair(), "Mallory Inc")
        RogueAuditor(world.network, "Trudy", KeyPair(), "Trudy Ltd")
        world.network.stop(world.auditor.id, "test", "worst case: no honest auditor")
        world.network.stop(world.analyst.id, "test", "worst case: no honest analyst")
        mallory.attacking = True
        try:
            world.principal.request("analyse", {"students": students})
            fooled += 1
        except Rejected:
            pass
    return fooled, world, mallory


def collusion(rounds: int = 300) -> dict:
    """Known weakness: a rogue Analyst AND a rogue Auditor, with no honest agent.

    We measure how often they win, without and with secret students.
    """
    steps = []
    for count in (0, SECRET_STUDENTS):
        fooled, world, mallory = _times_fooled(count, rounds)
        steps.append(
            {
                "tried": f"wrong work approved by a partner, {count} secret students, {rounds} times",
                "blocked": fooled == 0,
                "response": f"got through {fooled} times ({100 * fooled / rounds:.1f}%)",
            }
        )
    report = _report("collusion", world, steps, 50.0, mallory)
    report["note"] = "Reputation shown is from the last round only."
    return report


ATTACKS = {
    "impersonation": impersonation,
    "fake-reviews": fake_reviews,
    "bad-work": bad_work,
    "collusion": collusion,
}
