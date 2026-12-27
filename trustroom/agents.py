"""The agents, and the team job they do together."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from . import school
from .ai import Writer
from .identity import Envelope, KeyPair
from .network import Network, Profile, Task


class Agent:
    """Holds a private key and talks to the network only through signed messages."""

    skills: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()
    writer = Writer()

    def __init__(self, network: Network, name: str, owner: KeyPair, owner_name: str):
        self.network = network
        self.keys = KeyPair()
        self.id = self.keys.public_id
        profile = Profile(name, self.id, owner.public_id, owner_name, self.skills, self.permissions)
        network.register(profile, owner.sign(asdict(profile)), self)
        challenge = network.new_challenge()
        self.session = network.connect(self.id, challenge, self.keys.sign(challenge))

    def send(self, action: str, body: dict):
        return self.network.receive(self.session, Envelope.seal(self.keys, self.id, action, body))

    def request(self, kind: str, task_input: dict) -> Task:
        return self.send("request", {"kind": kind, "input": task_input})

    def review(self, about: str, stars: int, task_id: str | None = None):
        return self.send("review", {"about": about, "stars": stars, "task_id": task_id})

    def submit(self, task_id: str, output: dict, reason: str, say: str = "") -> None:
        self.send("submit", {"task_id": task_id, "output": output, "reason": reason, "say": say})


# What a note can really mean, for when no AI model is connected.
READINGS = {
    "attendance": "The marks fell because this student is often away.",
    "reading": "This student struggles with the text, not the subject.",
    "maths": "Some basics are missing, so harder tasks go wrong.",
    "confidence": "This student knows more than the mark shows.",
}


class Principal(Agent):
    """The person's account. It asks and decides, but does no agent work."""


class Analyst(Agent):
    """Finds who dropped a tier (by code) and reads their notes (with AI)."""

    skills = ("analyse",)
    permissions = ("read_marks", "read_notes")

    def on_task(self, task_id: str, kind: str, task_input: dict) -> None:
        dropped = school.dropped_students(task_input["students"])
        needs, reader = self.writer.read_notes({s["id"]: s["note"] for s in dropped})
        reason = f"read {len(dropped)} notes (by {reader})"
        self.submit(task_id, {"needs": needs}, reason, self._explain_one(dropped, needs))

    def read(self, students: list[dict]) -> dict[str, str]:
        return self.writer.read_notes({s["id"]: s["note"] for s in school.dropped_students(students)})[0]

    def on_doubts(self, task_id: str, doubts: dict[str, dict]) -> None:
        """The Auditor reads some notes differently: think again about each."""
        with ThreadPoolExecutor() as pool:
            views = list(pool.map(lambda d: self.writer.reconsider(d["note"], d["mine"], d["theirs"]), doubts.values()))
        agree = [name for name, (yes, _) in zip(doubts, views) if yes]
        held = [(d, why) for d, (yes, why) in zip(doubts.values(), views) if not yes]
        if not held:
            say = "You're right. I read those again, and I agree with you on all of them."
        else:
            doubt, why = held[0]
            say = f"{'You convinced me on some. But on' if agree else 'I read it again. On'} “{doubt['note']}” "
            say += f"I still say {doubt['mine']}. {why}".strip()
        self.send("answer", {"task_id": task_id, "agree": agree, "say": say})

    def _explain_one(self, dropped: list[dict], needs: dict[str, str]) -> str:
        """Show the principal one real note, and what it means."""
        if not dropped:
            return "Nobody dropped a tier."
        student = dropped[0]  # the network shuffles the class, so this one is random
        meaning, _ = self.writer.write(
            f'A teacher wrote about a student: "{student["note"]}" The student\'s main need is '
            f"{needs[student['id']]}. Say to the principal, in one short and warm sentence, what this "
            "note really tells us. Do not repeat the note. Say 'this student', not he or she.",
            {},
            READINGS[needs[student["id"]]],
        )
        return f"One teacher wrote: “{student['note']}” {meaning}"

    def pick_partner(self, skill: str, offers: list[dict]) -> tuple[str, str]:
        return self.writer.pick("build January support groups from my analysis", offers)

    def ask_for_plan(self, students: list[dict], needs: dict[str, str]) -> Task:
        """The Analyst asks the network for a Planner; no person picks one."""
        task = self.request("plan", {"students": students, "needs": needs})
        self.review(task.worker, 5, task.task_id)
        return task


FIRST_STEPS = {
    "attendance": "First, call home and ask what makes mornings hard.",
    "reading": "First, read one short text together, out loud.",
    "maths": "First, a quick check to find which basics are missing.",
    "confidence": "First, start each lesson with a question they can already answer.",
}


ACTIVITY_HINTS = {
    "attendance": "Think of something that makes arriving on time feel worth it.",
    "reading": "Think of something to do with one short text.",
    "maths": "Think of a hands-on way to rebuild one basic idea.",
    "confidence": "Think of a small, safe way to succeed in front of others.",
}


class Planner(Agent):
    """Builds groups (by code), then writes the summary and advice (with AI)."""

    skills = ("plan",)
    permissions = ("read_marks",)  # no private notes: it does not need them

    def on_task(self, task_id: str, kind: str, task_input: dict) -> None:
        students, groups = task_input["students"], school.plan_groups(task_input["needs"])
        with ThreadPoolExecutor() as pool:  # short requests, side by side
            summary = pool.submit(self._summarise, students)
            authors = set(pool.map(lambda group: self._advise(students, group), groups))
        text, author = summary.result()
        authors.add(author)
        reason = f"{len(groups)} groups (words by {' and '.join(sorted(authors))})"
        biggest = max(groups, key=lambda g: len(g["students"]), default=None)
        say = "Nobody needs a group."
        if biggest:
            say = f"The biggest group is {biggest['need']}, with {len(biggest['students'])} students. {biggest['advice']}"
        self.submit(task_id, {"summary": text, "groups": groups}, reason, say)

    def _summarise(self, students: list[dict]) -> tuple[str, str]:
        facts = school.analysis_facts(students)
        return self.writer.write(
            "Tell a school principal what changed between the two benchmark tests, "
            "and say if the averages hide students who dropped a support tier.",
            facts,
            f"{facts['dropped_a_tier']} of {facts['students']} students dropped a support tier "
            f"and {facts['improved_a_tier']} improved.",
        )

    def _advise(self, students: list[dict], group: dict) -> str:
        facts = school.group_facts(students, group)
        who = "one student" if facts["students"] == 1 else "a small group of students"
        group["advice"], author = self.writer.write(
            f"Suggest one concrete first activity a teacher can do in the first lesson of January "
            f"with {who}, whose main need is {group['need']}. {ACTIVITY_HINTS[group['need']]} "
            "Say exactly what to do, starting with the action. A meeting, check-in or review is "
            "not an activity. Do not repeat the facts or say when it happens.",
            facts,
            FIRST_STEPS[group["need"]],
        )
        return author


class Auditor(Agent):
    """Recalculates what can be calculated, and gives a second opinion on the notes."""

    skills = ("audit",)
    permissions = ("read_marks", "read_notes")

    def on_audit(self, task_id: str, kind: str, task_input: dict, output: dict) -> None:
        problems = school.find_problems(kind, task_input, output)
        doubts: dict[str, str] = {}
        if kind == "analyse" and not problems:
            mine = self.read(task_input["students"])
            doubts = {n: mine[n] for n, need in output["needs"].items() if mine.get(n, need) != need}
        say = self._say(kind, task_input, output, problems, doubts)
        self.send("verdict", {"task_id": task_id, "problems": problems, "doubts": doubts, "say": say})

    def read(self, students: list[dict]) -> dict[str, str]:
        notes = {s["id"]: s["note"] for s in school.dropped_students(students)}
        return self.writer.read_notes(notes, school.second_opinion)[0]

    @staticmethod
    def _say(kind: str, task_input: dict, output: dict, problems: list[dict], doubts: dict) -> str:
        if problems:
            return f"Stop. I checked it against the marks and found {len(problems)} mistakes. This can't go on."
        if kind == "plan":
            return "Every student has exactly one group, and every number is true. It can go to the principal."
        if not doubts:
            return f"I recalculated all {len(task_input['students'])} students, and I read every note the same way."
        name, need = next(iter(doubts.items()))
        note = next(s["note"] for s in task_input["students"] if s["id"] == name)
        return f"Nobody is missing. But “{note}” You say {output['needs'][name]}. I say {need}."


class World:
    """A fresh network with one principal and three honest agents.

    With `rivals`, each job has a second candidate. `history` runs that many
    earlier jobs, so agents arrive with a reputation they really earned.
    """

    def __init__(self, ask=None, rivals: bool = False, history: int = 0, **network_options):
        self.network = network = Network(**network_options)
        self.principal = Principal(network, "Principal", KeyPair(), "Demo School")
        self.analyst = Analyst(network, "NoteReader", KeyPair(), "Insight Lab")
        self.planner = Planner(network, "GroupPlan", KeyPair(), "Support Co")
        self.auditor = Auditor(network, "MarkAudit", KeyPair(), "Check Bureau")
        self.agents = [self.analyst, self.planner, self.auditor]
        if rivals:
            self.agents += [
                Analyst(network, "MarkScan", KeyPair(), "Data Souk"),
                Planner(network, "StudyPath", KeyPair(), "Next Step"),
                Auditor(network, "SecondCheck", KeyPair(), "Second Look"),
            ]
        secret_students, network.secret_students = network.secret_students, 0
        for number in range(history):
            students, _ = school.make_school(seed=100 + number)
            self.run_job(students)
        network.secret_students = secret_students
        self.use_ai(ask)

    def use_ai(self, ask) -> None:
        self.writer = Writer(ask)
        for agent in self.agents:
            agent.writer = self.writer

    def score(self, agent: Agent) -> float:
        return self.network.trust.score(agent.id)

    def run_job(self, students: list[dict], judge=None) -> tuple[Task, Task]:
        """Principal's question -> analysis -> plan. Waits for a human decision.

        `judge` is the person: it gets a disagreement and returns the need to use.
        Without one, the first reading stands, which only tests and history do.
        """
        analysis = self.principal.request("analyse", {"students": students})
        for dispute in list(analysis.disputes):
            need = judge(dispute) if judge else dispute["first"]
            self.network.settle(analysis.task_id, dispute["student"], need, "Principal")
        lead = self.network.agent(analysis.worker)
        plan = lead.ask_for_plan(students, analysis.result["needs"])
        return analysis, plan
