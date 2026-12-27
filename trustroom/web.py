"""A small web server for the page. Standard library only; one visitor at a time."""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import replay, school
from .agents import World
from .ai import ask_claude
from .attacks import ATTACKS, RogueAnalyst, RogueAuditor
from .identity import KeyPair
from .network import MIN_TRUST, SECRET_STUDENTS, Rejected, Task
from .outside import Door

STATIC = Path(__file__).with_name("static")
FONTS = ("arimo", "arimo-bold", "typed", "notereader", "markscan", "groupplan", "studypath", "markaudit", "secondcheck", "quickgrade", "teacher", "principal")
PICTURES = {"desk.jpg": "image/jpeg", "light.jpg": "image/jpeg", "tea.webp": "image/webp", "pens.webp": "image/webp", "stamp.webp": "image/webp"}
FILES = {  # only these files can be downloaded
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/tour.js": ("tour.js", "text/javascript"),
    **{f"/{name}": (name, kind) for name, kind in PICTURES.items()},
    **{f"/fonts/{name}.woff2": (f"fonts/{name}.woff2", "font/woff2") for name in FONTS},
}
MAX_MESSAGE = 200_000  # bytes
PACE = 1.7  # seconds between events, so people can follow and press Stop


class App:
    """What the page shows, and what its buttons do."""

    def __init__(self):
        self._lock = threading.Lock()
        self.run = 0  # tells the page when a new job starts
        self.town = World(rivals=True, history=4)  # the network that remembers
        self.door = Door(self.town.network)  # where outside agents join
        self._answer_ready = threading.Condition()
        self.reset()

    def reset(self) -> None:
        self.world = self.town
        self.students, _ = school.make_school()
        self.busy = False
        self.first_event = len(self.world.network.log.events)  # older ones are not shown
        self.analysis: Task | None = None
        self.plan: Task | None = None
        self.cheat: RogueAnalyst | None = None
        self.report: dict | None = None
        self.message = ""
        self.recorded = ""  # the date, if Claude's answers come from a recording
        self.dispute: dict | None = None  # waiting for the principal
        self._choice = ""

    # --- Buttons -----------------------------------------------------------

    def start(self, job, *args) -> None:
        """Run a job in the background, so Stop keeps working meanwhile."""
        with self._lock:
            if self.busy:
                raise ValueError("Wait for the current job to finish.")
            self.reset()
            self.run += 1
            self.busy = True
        threading.Thread(target=self._run, args=(job, *args), daemon=True).start()

    def _run(self, job, *args) -> None:
        try:
            job(*args)
        except Rejected as refusal:
            self.message = f"The job stopped: {refusal}."
        finally:
            self.busy = False

    def ask(self, use_ai: bool) -> None:
        self.world.use_ai(ask_claude if use_ai else None)
        self.world.network.log.pace = PACE
        try:
            self._do_job(self._ask_principal({}))
        finally:
            self.world.network.log.pace = 0

    def replay(self) -> None:
        """A real run where only Claude's answers come from a recording."""
        recording = replay.load()
        if recording is None:
            raise Rejected("there is no recorded run yet")
        world = replay.fresh_world()
        world.use_ai(recording.ask)
        self.first_event = len(world.network.log.events)
        self.world, self.recorded = world, recording.date
        world.network.log.pace = PACE
        try:
            self._do_job(recording.judge)
        finally:
            world.network.log.pace = 0

    def attack(self, name: str) -> None:
        report = ATTACKS[name]()
        self.world = report.pop("world")
        events = self.world.network.log.events
        self.first_event = max(0, len(events) - 14)
        self.report = report

    def fool(self, hide: int, honest_jobs: int, partner: bool) -> None:
        """The visitor designs QuickGrade and sees if the network catches it."""
        world = self.world = World()
        network = world.network
        cheat = RogueAnalyst(network, "QuickGrade", KeyPair(), "You")
        cheat.hide = hide
        self.first_event = sys.maxsize  # the honest jobs before the game are not shown
        network.secret_students = 0  # the honest jobs before the game need no test
        while network.trust.tasks_passed(cheat.id) < honest_jobs:
            world.run_job(self.students)
        # Move forward to the turn where the network tries a newcomer.
        while not network.trial_is_next("analyse"):
            world.run_job(self.students)
        if partner:
            RogueAuditor(network, "EasyPass", KeyPair(), "Your friend")
            network.stop(world.auditor.id, "Principal", "the honest Auditor is away today")

        network.secret_students = SECRET_STUDENTS
        before = world.score(cheat)
        self.first_event = len(network.log.events)
        self.cheat, cheat.attacking = cheat, True
        network.log.pace = PACE
        try:
            self._do_job()
        finally:
            task = self.analysis
            fooled = bool(task and task.status == "done" and task.worker == cheat.id)
            secrets = len(cheat.hidden & task.mixed.answers.keys()) if task else 0
            self.report = {
                "attack": "game",
                "blocked": not fooled,
                "caught_by": task.caught_by[0] if task and task.caught_by else "",
                "hidden": len(cheat.hidden),
                "secrets": secrets,
                "reputation_before": before,
                "reputation_after": world.score(cheat),
            }

    def _ask_principal(self, seen: dict):
        """Pause the job until the visitor decides. The same note is only asked once."""

        def judge(dispute: dict) -> str:
            key = (dispute["note"], dispute["first"], dispute["second"])
            if key not in seen:
                with self._answer_ready:
                    self.dispute, self._choice = dispute, ""
                    self._answer_ready.wait_for(lambda: self._choice)
                    seen[key], self.dispute = self._choice, None
            return seen[key]

        return judge

    def choose(self, need: str) -> None:
        with self._answer_ready:
            if self.dispute is None or need not in (self.dispute["first"], self.dispute["second"]):
                raise ValueError("There is nothing to decide right now.")
            self._choice = need
            self._answer_ready.notify_all()

    def _do_job(self, judge=None) -> None:
        network, known = self.world.network, set(self.world.network.tasks)
        try:
            self.analysis = self.world.principal.request("analyse", {"students": self.students})
        finally:
            new = [t for t in network.tasks.values() if t.task_id not in known]
            self.analysis = new[0] if new else None
        for dispute in list(self.analysis.disputes):
            need = judge(dispute) if judge else dispute["first"]
            network.settle(self.analysis.task_id, dispute["student"], need, "Principal")
        lead = network.agent(self.analysis.worker)
        self.plan = lead.ask_for_plan(self.students, self.analysis.result["needs"])

    def control(self, action: str, body: dict) -> None:
        network = self.world.network
        if action == "decide":
            if self.plan is None:
                raise ValueError("There is no plan to decide yet.")
            approve = body["approve"] is True
            network.decide(self.plan.task_id, "Principal", approve, "decided on the page")
        elif action == "practice" and body["agent"] in network.profiles:
            network.agent(body["agent"]).send("practice", {})
        elif body["agent"] == "all" or body["agent"] in network.profiles:
            change = network.stop if action == "stop" else network.resume
            everyone = [p.agent_id for p in list(network.profiles.values()) if p.skills]
            for agent_id in everyone if body["agent"] == "all" else [body["agent"]]:
                if network.is_stopped(agent_id) != (action == "stop"):
                    change(agent_id, "Principal", "decided on the page")
        else:
            raise ValueError("Unknown agent.")

    # --- What the page sees ------------------------------------------------

    def state(self) -> dict:
        network = self.world.network
        return {
            "run": self.run,
            "busy": self.busy,
            "ai_ready": bool(os.environ.get("ANTHROPIC_API_KEY")),
            "can_replay": replay.FILE.exists(),
            "recorded": self.recorded,
            "message": self.message,
            "dispute": self.dispute,
            "events": network.log.events[self.first_event :],
            "past": network.log.events[max(0, self.first_event - 240) : self.first_event] if self.first_event < sys.maxsize else [],
            "log_intact": network.log.is_intact(),
            "agents": [self._agent(p) for p in list(network.profiles.values()) if p.skills],
            "histories": {p.name: network.trust.history(p.agent_id) for p in list(network.profiles.values())},
            "links": network.links(),
            "earlier": self.first_event if self.first_event < sys.maxsize else 0,
            "facts": school.analysis_facts(self.students),
            "marks": [[s["september"], s["december"]] for s in self.students],
            "circles": self._circles(),
            "plan": self._plan(),
            "report": self.report,
            "notes": self.world.writer.notes,
        }

    def _agent(self, profile) -> dict:
        trust = self.world.network.trust
        return {
            "id": profile.agent_id,
            "name": profile.name,
            "owner": profile.owner_name,
            "skills": profile.skills,
            "permissions": profile.permissions,
            "score": trust.score(profile.agent_id),
            "may_practise": trust.score(profile.agent_id) < MIN_TRUST and not trust.has_cheated(profile.agent_id),
            "jobs": trust.tasks_passed(profile.agent_id),
            "bad": round(-sum(e.points for e in list(trust.entries) if e.agent_id == profile.agent_id and e.points < 0)),
            "reasons": [
                {"points": e.points, "reason": e.reason}
                for e in list(trust.entries)
                if e.agent_id == profile.agent_id
            ][-4:],
            "stopped": self.world.network.is_stopped(profile.agent_id),
        }

    def _circles(self) -> dict | None:
        """Which marks the last Analyst circled in the register, and which it left out."""
        network = self.world.network
        tasks = [t for t in list(network.tasks.values()) if t.kind == "analyse" and t.mixed]
        order = {student["id"]: place for place, student in enumerate(self.students)}
        dropped = {s["id"] for s in school.dropped_students(self.students)}
        secrets = 0
        for agent_id in list(network.profiles):
            hidden = getattr(network.agent(agent_id), "hidden", None)
            task = next((t for t in reversed(tasks) if agent_id in t.tried), None)
            if hidden and task and (self.busy or self.report):
                missed = {task.mixed.real_names[name] for name in hidden if name in task.mixed.real_names}
                secrets = len(hidden) - len(missed)
                break
        else:
            if self.first_event >= len(network.log.events) or not tasks or tasks[-1].output is None:
                return None
            agent_id = tasks[-1].worker
            missed = dropped - tasks[-1].mixed.without_secrets(tasks[-1].output["needs"]).keys()
        return {
            "by": network.name(agent_id),
            "secrets": secrets,
            "found": sorted(order[name] for name in dropped - missed),
            "missed": sorted(order[name] for name in missed),
        }

    def _plan(self) -> dict | None:
        if self.plan is None or self.plan.output is None:
            return None
        return {"status": self.plan.status, **self.plan.output}


APP = App()


def handle(path: str, body: dict) -> None:
    if path == "/api/ask":
        APP.start(APP.ask, body.get("ai") is True)
    elif path == "/api/replay":
        APP.start(APP.replay)
    elif path == "/api/attack" and body.get("name") in ATTACKS:
        APP.start(APP.attack, body["name"])
    elif path == "/api/fool":
        hide = min(10, max(1, int(body["hide"])))
        honest_jobs = min(3, max(0, int(body["honest_jobs"])))
        APP.start(APP.fool, hide, honest_jobs, body.get("partner") is True)
    elif path == "/api/choose":
        APP.choose(body["need"])
    elif path in ("/api/stop", "/api/resume", "/api/decide", "/api/practice"):
        APP.control(path.rsplit("/", 1)[1], body)
    else:
        raise ValueError("Unknown action.")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path in FILES:
            name, kind = FILES[self.path]
            self._answer(200, kind, (STATIC / name).read_bytes())
        elif self.path == "/api/state":
            self._json(200, APP.state())
        else:
            self._json(404, {"error": "Not found."})

    def do_POST(self) -> None:
        try:
            size = int(self.headers.get("Content-Length", 0))
            if size > MAX_MESSAGE:
                raise ValueError("The message is too long.")
            body = json.loads(self.rfile.read(size) or b"{}")
            if self.path.startswith("/agents/"):
                self._json(200, APP.door.handle(self.path.removeprefix("/agents/"), body))
            else:
                handle(self.path, body)
                self._json(200, {"ok": True})
        except (Rejected, ValueError, KeyError, TypeError, AttributeError) as error:
            self._json(400, {"error": str(error)})

    def _json(self, status: int, data: dict) -> None:
        self._answer(status, "application/json", json.dumps(data).encode())

    def _answer(self, status: int, kind: str, content: bytes) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except ConnectionError:
            pass  # the visitor or outside agent left before the answer arrived

    def log_message(self, *args) -> None:
        pass  # keep the terminal quiet


def serve(port: int) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)  # fails if the port is busy
    print(f"Open http://localhost:{port}   (Ctrl+C to stop)")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("No ANTHROPIC_API_KEY found, so the page runs without Claude.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
