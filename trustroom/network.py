"""The network: checks identity, matches agents, audits work, updates trust."""
import random
import secrets
from dataclasses import asdict, dataclass, field

from . import school
from .identity import Envelope, is_plain_name, is_signed_by, name_shape
from .log import ActivityLog
from .secret_students import MANY_DOUBTS, MIN_CORRECT, MixedClass, mix_in, practice_class
from .trust import TrustLedger

MIN_TRUST = 45  # below this, an agent gets no more work
TRIAL_EVERY = 3  # one request in three goes to the least experienced agent
MAX_WORKERS = 3
SPOT_CHECK = 0.2  # share of students the network rechecks after a "pass"
SECRET_STUDENTS = 10

# What an agent must be allowed to do before it may take each kind of task.
PERMISSION_FOR = {
    "analyse": {"read_marks", "read_notes"},
    "plan": {"read_marks"},
    "audit": {"read_marks", "read_notes"},
}
PRACTICE_PASS = 0.8


class Rejected(Exception):
    """The network refused a message or action. The text says why."""


@dataclass(frozen=True)
class Profile:
    name: str
    agent_id: str
    owner_id: str
    owner_name: str
    skills: tuple[str, ...]
    permissions: tuple[str, ...]


@dataclass
class Task:
    task_id: str
    kind: str
    input: dict
    requester: str
    worker: str = ""
    auditor: str = ""
    output: dict | None = None
    mixed: MixedClass | None = None
    result: dict | None = None  # the output without secret students
    caught_by: list[str] = field(default_factory=list)
    verdict: dict | None = None
    answer: dict | None = None  # the worker's reply to the Auditor's doubts
    disputes: list[dict] = field(default_factory=list)  # for a person to decide
    status: str = "open"
    reviewed: bool = False
    tried: list[str] = field(default_factory=list)


class Network:
    def __init__(self, rng: random.Random | None = None, secret_students: int = SECRET_STUDENTS):
        self.log = ActivityLog()
        self.trust = TrustLedger(clock=lambda: len(self.log.events))
        self.profiles: dict[str, Profile] = {}
        self.tasks: dict[str, Task] = {}
        self._agents: dict[str, object] = {}
        self._sessions: dict[str, str] = {}
        self._challenges: set[str] = set()
        self._used_nonces: set[str] = set()
        self._stopped: set[str] = set()
        self._requests: dict[str, int] = {}
        self.secret_students = secret_students
        # Unpredictable by default, so agents cannot guess what is rechecked.
        self._rng = rng or random.SystemRandom()

    # --- Joining -----------------------------------------------------------

    def register(self, profile: Profile, owner_signature: str, agent) -> None:
        """The owner signs the profile, so nobody can be named as owner falsely."""
        if not is_signed_by(profile.owner_id, asdict(profile), owner_signature):
            self._refuse(profile.name, "register", "the owner did not sign this profile")
        if not is_plain_name(profile.name):
            self._refuse("newcomer", "register", "names may only use plain letters and digits")
        for known in self.profiles.values():
            if name_shape(known.name) == name_shape(profile.name):
                self._refuse(profile.name, "register", f"this name is already taken, or looks like {known.name}")
        self.profiles[profile.agent_id] = profile
        self._agents[profile.agent_id] = agent
        self.log.add(profile.name, "joined", f"owned by {profile.owner_name}")

    def new_challenge(self) -> str:
        challenge = secrets.token_hex(16)
        self._challenges.add(challenge)
        return challenge

    def connect(self, agent_id: str, challenge: str, signature: str) -> str:
        """Prove ownership of an identity by signing a fresh random challenge."""
        if challenge not in self._challenges:
            self._refuse(self.name(agent_id), "connect", "unknown or used challenge")
        self._challenges.remove(challenge)
        if agent_id not in self.profiles or not is_signed_by(agent_id, challenge, signature):
            self._refuse("unknown caller", "connect", f"could not prove it is {self.name(agent_id)}")
        session = secrets.token_hex(16)
        self._sessions[session] = agent_id
        return session

    # --- Messages ----------------------------------------------------------

    def receive(self, session: str, message: Envelope):
        """Every agent action passes through these checks."""
        actual = self._sessions.get(session)
        if actual is None:
            self._refuse("unknown caller", message.action, "not connected")
        self._require_running(actual)
        if message.sender != actual:
            reason = f"pretended to be {self.name(message.sender)}"
            self.trust.penalise(actual, "impersonation", reason)
            self._refuse(self.name(actual), message.action, reason)
        if not message.is_authentic():
            self._refuse(self.name(actual), message.action, "the signature does not match")
        if message.nonce in self._used_nonces:
            self._refuse(self.name(actual), message.action, "this message was already used")
        self._used_nonces.add(message.nonce)

        handlers = {
            "request": self._on_request,
            "submit": self._on_submit,
            "verdict": self._on_verdict,
            "answer": self._on_answer,
            "practice": self._on_practice,
            "review": self._on_review,
        }
        if message.action not in handlers:
            self._refuse(self.name(actual), message.action, "unknown action")
        return handlers[message.action](actual, message.body)

    # --- Finding a partner -------------------------------------------------

    def discover(self, skill: str, avoid_owners: set[str], tried: list[str] = ()) -> list[Profile]:
        """Suitable agents, most trusted first. Experience breaks a tie."""
        suitable = [
            p
            for p in self.profiles.values()
            if skill in p.skills
            and PERMISSION_FOR[skill] <= set(p.permissions)
            and p.owner_id not in avoid_owners
            and p.agent_id not in self._stopped
            and getattr(self._agents[p.agent_id], "online", True)
            and p.agent_id not in tried
            and self.trust.score(p.agent_id) >= MIN_TRUST
        ]
        return sorted(
            suitable,
            key=lambda p: (self.trust.score(p.agent_id), self.trust.tasks_passed(p.agent_id)),
            reverse=True,
        )

    def _choose(
        self, skill: str, avoid_owners: set[str], tried: list[str], trial: bool, requester: str = ""
    ) -> Profile:
        """Agents make offers and the requesting agent picks. The network limits who may offer.

        People do not pick, and nobody picks their own Auditor: that is done by trust.
        """
        candidates = self.discover(skill, avoid_owners, tried)
        if not candidates:
            self._refuse("network", f"find {skill} agent", "no suitable agent is available")
        if trial and len(candidates) > 1:
            chosen = min(candidates, key=lambda p: self.trust.tasks_passed(p.agent_id))
            why = "trial turn: newcomers need a chance to earn trust"
        else:
            chosen = candidates[0]
            why = f"highest trust of {len(candidates)}: {self.trust.score(chosen.agent_id)}"
            if skill != "audit" and len(candidates) > 1:
                offers = [self._offer(p, skill) for p in candidates]
                if self.profiles[requester].skills:
                    picked, reason = self._agents[requester].pick_partner(skill, offers)
                    by_name = {p.name: p for p in candidates}
                    if picked in by_name:  # an agent cannot pick someone who was not offered
                        chosen, why = by_name[picked], f"picked by {self.name(requester)}"
                        self.log.add(self.name(requester), f"picked {picked}", reason, say=reason)
        self.log.add(chosen.name, f"chosen to {skill}", why)
        return chosen

    def _offer(self, profile: Profile, skill: str) -> dict:
        trust = self.trust.score(profile.agent_id)
        jobs = self.trust.tasks_passed(profile.agent_id)
        self.log.add(profile.name, f"offered to {skill}", f"trust {trust}, {jobs} checked jobs")
        return {"name": profile.name, "trust": trust, "checked_jobs": jobs}

    def trial_is_next(self, skill: str) -> bool:
        return (self._requests.get(skill, 0) + 1) % TRIAL_EVERY == 0

    def _is_trial_turn(self, skill: str) -> bool:
        self._requests[skill] = self._requests.get(skill, 0) + 1
        return self._requests[skill] % TRIAL_EVERY == 0

    # --- Doing and checking a task ----------------------------------------

    def _on_request(self, requester: str, body: dict) -> Task:
        if body.get("kind") not in ("analyse", "plan"):
            self._refuse(self.name(requester), "request", "unknown kind of task")
        task = Task(f"T{len(self.tasks) + 1}", body["kind"], body["input"], requester)
        if task.kind == "analyse":
            task.mixed = mix_in(task.input["students"], self.secret_students, self._rng)
            task.input = {"students": task.mixed.students}
        self.tasks[task.task_id] = task
        self.log.add(self.name(requester), f"asked for: {task.kind}", task.task_id)
        trial = self._is_trial_turn(task.kind)
        while len(task.tried) < MAX_WORKERS:
            worker = self._choose(task.kind, {self._owner(requester)}, task.tried, trial, requester)
            trial = False
            if self._attempt(task, worker.agent_id):
                return task
        task.status = "failed"
        self._refuse("network", task.kind, f"{MAX_WORKERS} agents failed this task")

    def _attempt(self, task: Task, worker: str) -> bool:
        task.tried.append(worker)
        task.worker, task.output, task.status = worker, None, "working"
        try:
            self._agents[worker].on_task(task.task_id, task.kind, self._view(worker, task.input))
        except Exception as error:  # a crashing agent must not stop the network
            self.log.add(self.name(worker), "could not finish", type(error).__name__, False)
        if task.output is None:
            return False
        passed = self._audit(task)
        if passed:
            task.status = "done"
            task.result = task.output
            if task.mixed:
                task.result = {"needs": task.mixed.without_secrets(task.output["needs"])}
            self.trust.reward_work(worker, f"{task.task_id} passed the audit")
        else:
            task.status = "rejected"
        return passed

    def _audit(self, task: Task) -> bool:
        """An Auditor with a different owner checks, then the network does."""
        auditor = self._find_verdict(task)
        problems = task.verdict["problems"]
        if problems:
            self.trust.reward_work(auditor, f"found mistakes in {task.task_id}")
            return self._reject_work(task, "the Auditor", self._in_words(problems))

        doubts = self._fair_doubts(task, auditor)
        missing, misread = [], []
        if task.mixed:
            doubted = len(doubts) > MANY_DOUBTS * len(task.output["needs"])
            missing, misread = task.mixed.problems(task.output["needs"], doubted)
        if missing:
            self._punish_auditor(task, auditor, "it approved work that left students out")
            return self._reject_work(task, "secret students", f"{len(missing)} secret students were left out")
        if misread:
            # No penalty for the Auditor: it cannot calculate what a note means.
            return self._reject_work(task, "secret students", f"{len(misread)} secret students were misread", "careless_work")
        if self._spot_check(task):
            self._punish_auditor(task, auditor, "a spot check found mistakes it approved")
            return self._reject_work(task, "the spot check", "a spot check found mistakes")

        self.trust.reward_work(auditor, f"audited {task.task_id}")
        if task.mixed and task.mixed.answers:
            right, total = task.mixed.right_answers(task.output["needs"]), len(task.mixed.answers)
            self.log.add("network", f"tested {self.name(task.worker)}", f"{right} of {total} secret students right")
        if doubts:
            self._discuss(task, doubts)
        return True

    def _view(self, agent_id: str, task_input: dict) -> dict:
        """What this agent may see: private notes only go to those allowed to read them."""
        if "read_notes" in self.profiles[agent_id].permissions:
            return task_input
        return {**task_input, "students": school.without_notes(task_input["students"])}

    def _fair_doubts(self, task: Task, auditor: str) -> dict[str, str]:
        """The Auditor's different readings, if its own reading passes the secret test."""
        if not task.mixed:
            return {}
        needs, claimed = task.output["needs"], task.verdict["doubts"]
        doubts = {n: v for n, v in claimed.items() if n in needs and v in school.NEEDS and v != needs[n]}
        secrets = len(task.mixed.answers)
        if doubts and task.mixed.right_answers({**needs, **doubts}) < MIN_CORRECT * secrets:
            reason = f"{task.task_id}: its own reading failed the secret students"
            self.trust.penalise(auditor, "careless_work", reason)
            self.log.add(self.name(auditor), "doubts ignored", reason, False)
            return {}
        return doubts

    def _discuss(self, task: Task, doubts: dict[str, str]) -> None:
        """The worker answers the Auditor. What they cannot settle goes to a person."""
        needs, notes = task.output["needs"], {s["id"]: s["note"] for s in task.input["students"]}
        question = {n: {"note": notes[n], "mine": needs[n], "theirs": theirs} for n, theirs in doubts.items()}
        task.answer, task.status = None, "discussing"
        try:
            self._agents[task.worker].on_doubts(task.task_id, question)
        except Exception as error:
            self.log.add(self.name(task.worker), "could not answer", type(error).__name__, False)
        agreed = set(task.answer or []) & set(doubts)
        task.output = {**task.output, "needs": {**needs, **{n: doubts[n] for n in agreed}}}
        task.disputes = [
            {"student": task.mixed.real_names[n], "note": notes[n], "first": needs[n], "second": doubts[n],
             "by": [self.name(task.worker), self.name(task.auditor)]}
            for n in doubts
            if n not in agreed and n in task.mixed.real_names
        ]
        if task.disputes:
            count = len(task.disputes)
            self.log.add("network", "needs a person", f"{count} students where the agents still disagree")

    def settle(self, task_id: str, student: str, need: str, person: str) -> None:
        """A person decides what two agents could not agree on."""
        task = self.tasks[task_id]
        dispute = next((d for d in task.disputes if d["student"] == student), None)
        if dispute is None or need not in (dispute["first"], dispute["second"]):
            self._refuse(person, "decide", "there is no such disagreement")
        task.disputes.remove(dispute)
        task.result["needs"][student] = need
        self.log.add(person, f"decided {student}", f"{need}: {dispute['note']}")

    def _find_verdict(self, task: Task) -> str:
        """Ask Auditors until one gives a verdict that is not a false accusation."""
        avoid = {self._owner(task.worker), self._owner(task.requester)}
        trial = self._is_trial_turn("audit")
        tried: list[str] = []
        while True:
            auditor = self._choose("audit", avoid, tried, trial).agent_id
            trial = False
            tried.append(auditor)
            task.auditor, task.verdict, task.status = auditor, None, "auditing"
            try:
                self._agents[auditor].on_audit(task.task_id, task.kind, self._view(auditor, task.input), task.output)
            except Exception as error:
                self.log.add(self.name(auditor), "could not audit", type(error).__name__, False)
            if task.verdict is None:
                continue
            cited = {p["student"] for p in task.verdict["problems"] if p["student"]}
            if task.verdict["problems"] and not school.find_problems(
                task.kind, task.input, task.output, cited
            ):
                self._punish_auditor(task, auditor, "it accused good work")
                continue
            return auditor

    def _spot_check(self, task: Task) -> list[dict]:
        names = [s["id"] for s in task.input["students"]]
        sample = set(self._rng.sample(names, max(1, round(len(names) * SPOT_CHECK))))
        return school.find_problems(task.kind, task.input, task.output, sample)

    def _punish_auditor(self, task: Task, auditor: str, reason: str) -> None:
        self.trust.penalise(auditor, "false_verdict", f"{task.task_id}: {reason}")
        self.log.add(self.name(auditor), "verdict thrown out", reason, False)

    def _reject_work(self, task: Task, caught_by: str, reason: str, fault: str = "bad_work") -> bool:
        task.caught_by.append(caught_by)
        self.trust.penalise(task.worker, fault, f"{task.task_id}: {reason}")
        self.log.add(self.name(task.worker), f"caught by {caught_by}", reason, False)
        return False

    def _on_submit(self, sender: str, body: dict) -> None:
        task = self._task(sender, body)
        if task.worker != sender or task.status != "working":
            self._refuse(self.name(sender), "submit", "this task was not given to it")
        task.output = body["output"]
        self.log.add(self.name(sender), f"handed in {task.kind}", body["reason"], say=self._words(body))

    def _on_verdict(self, sender: str, body: dict) -> None:
        task = self._task(sender, body)
        if task.auditor != sender or task.status != "auditing":
            self._refuse(self.name(sender), "verdict", "it was not asked to audit this")
        task.verdict = {"problems": body["problems"], "doubts": dict(body.get("doubts", {}))}
        found = len(body["problems"])
        self.log.add(self.name(sender), f"audited {task.task_id}", f"{found} problems found", say=self._words(body))

    def _on_answer(self, sender: str, body: dict) -> None:
        task = self._task(sender, body)
        if task.worker != sender or task.status != "discussing":
            self._refuse(self.name(sender), "answer", "nobody asked it")
        task.answer = list(body["agree"])
        self.log.add(self.name(sender), "answered the doubts", f"agreed on {len(task.answer)}", say=self._words(body))

    def _on_practice(self, sender: str, body: dict) -> float:
        """An agent with too little trust can earn some back on invented students only."""
        if self.trust.score(sender) >= MIN_TRUST:
            self._refuse(self.name(sender), "practise", "it has enough trust for real work")
        if self.trust.has_cheated(sender):
            self._refuse(self.name(sender), "practise", "it cheated, so practice cannot repair its trust")
        exam = practice_class(SECRET_STUDENTS, self._rng)
        needs = self._agents[sender].read(exam.students)
        share = exam.right_answers(needs) / SECRET_STUDENTS
        if share >= PRACTICE_PASS:
            self.trust.reward_work(sender, f"practice: {share:.0%} right")
        self.log.add(self.name(sender), "practised", f"{share:.0%} right on invented students", share >= PRACTICE_PASS)
        return share

    # --- Reviews -----------------------------------------------------------

    def _on_review(self, reviewer: str, body: dict) -> float:
        about, stars = body["about"], body["stars"]
        if about not in self.profiles or stars not in (1, 2, 3, 4, 5):
            self._refuse(self.name(reviewer), "review", "unknown agent or invalid stars")
        if self._owner(reviewer) == self._owner(about):
            reason = f"{self.name(reviewer)} reviewed {self.name(about)}, and both have the same owner"
            for guilty in {reviewer, about}:
                self.trust.penalise(guilty, "fake_review", reason)
            self._refuse(self.name(reviewer), "review", reason)
        task = self.tasks.get(body.get("task_id"))
        real = task and task.status == "done" and task.requester == reviewer and task.worker == about
        if not real or task.reviewed:
            # Only the reviewer pays: otherwise fake praise could be used to
            # damage an innocent agent.
            reason = f"no finished task behind its review of {self.name(about)}"
            self.trust.penalise(reviewer, "fake_review", reason)
            self._refuse(self.name(reviewer), "review", reason)
        task.reviewed = True
        weight = self.trust.add_review(reviewer, self._owner(reviewer), about, stars)
        self.log.add(self.name(reviewer), f"reviewed {self.name(about)}", f"{stars} stars, weight {weight:.2f}")
        return weight

    # --- Human control -----------------------------------------------------

    def stop(self, agent_id: str, person: str, reason: str) -> None:
        self._stopped.add(agent_id)
        self.log.add(person, f"stopped {self.name(agent_id)}", reason, now=True)

    def resume(self, agent_id: str, person: str, reason: str) -> None:
        self._stopped.discard(agent_id)
        self.log.add(person, f"resumed {self.name(agent_id)}", reason, now=True)

    def decide(self, task_id: str, person: str, approve: bool, reason: str) -> None:
        """Nothing is used in the school until a person approves the plan."""
        task = self.tasks[task_id]
        if task.kind != "plan" or task.status != "done":
            self._refuse(person, "decide", "only an audited plan can be decided")
        task.status = "approved" if approve else "declined"
        self.log.add(person, f"{task.status} {task_id}", reason)

    # --- Helpers -----------------------------------------------------------

    def name(self, agent_id: str) -> str:
        profile = self.profiles.get(agent_id)
        return profile.name if profile else "unknown agent"

    def agent(self, agent_id: str):
        return self._agents[agent_id]

    @staticmethod
    def _in_words(problems: list) -> str:
        first = problems[0] if isinstance(problems[0], dict) else {}
        example = ""
        if "student" in first:
            example = f". Student {first['student']}: it said {first.get('claimed')}, the marks say {first.get('expected')}"
        return f"{len(problems)} {'mistake' if len(problems) == 1 else 'mistakes'}{example}"[:200]

    @staticmethod
    def _words(body: dict) -> str:
        return str(body.get("say", ""))[:300]

    def links(self) -> list[dict]:
        """Who worked with whom, and which of those ties ended in rejected work."""
        ties: dict[tuple[str, str], dict] = {}

        def tie(a: str, b: str) -> dict:
            key = tuple(sorted((self.name(a), self.name(b))))
            return ties.setdefault(key, {"pair": key, "jobs": 0, "broken": False})

        for task in self.tasks.values():
            finished = task.status in ("done", "approved", "declined")
            if finished:
                tie(task.requester, task.worker)["jobs"] += 1
                tie(task.worker, task.auditor)["jobs"] += 1
            for worker in task.tried:
                if task.caught_by and not (finished and worker == task.worker):
                    tie(task.requester, worker)["broken"] = True
        return list(ties.values())

    def is_stopped(self, agent_id: str) -> bool:
        return agent_id in self._stopped

    def _owner(self, agent_id: str) -> str:
        return self.profiles[agent_id].owner_id

    def _task(self, sender: str, body: dict) -> Task:
        task = self.tasks.get(body.get("task_id"))
        if task is None:
            self._refuse(self.name(sender), "answer", "unknown task")
        return task

    def _require_running(self, agent_id: str) -> None:
        if agent_id in self._stopped:
            self._refuse(self.name(agent_id), "act", "a person stopped this agent")

    def _refuse(self, who: str, what: str, why: str):
        self.log.add(who, f"{what} refused", why, allowed=False)
        raise Rejected(why)
