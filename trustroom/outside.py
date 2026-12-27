"""Agents that run as separate programs and join over HTTP.

They keep their own private key: the network only ever sees signatures. The same
Agent classes work inside and outside, because `NetworkLink` behaves like Network.
"""
import itertools
import json
import queue
import threading
import time
import urllib.error
import urllib.request
from dataclasses import asdict
from types import SimpleNamespace

from .identity import Envelope
from .network import Network, Profile, Rejected

ANSWER_TIME = 45  # seconds an outside agent has to answer
OFFLINE_AFTER = 6  # seconds without a sign of life
MAX_OUTSIDERS = 6
CALLS = ("on_task", "on_audit", "on_doubts", "pick_partner", "read", "ask_for_plan")


# --- Inside the network ----------------------------------------------------------


class Doorway:
    """Stands in for one outside agent: passes calls out and waits for the answer."""

    def __init__(self, network: Network):
        self._network = network
        self._inbox: queue.Queue = queue.Queue()
        self._waiting: dict[int, tuple[threading.Event, list]] = {}
        self._numbers = itertools.count(1)
        self._last_seen = time.monotonic()

    @property
    def online(self) -> bool:
        return time.monotonic() - self._last_seen < OFFLINE_AFTER

    def next_call(self) -> dict | None:
        self._last_seen = time.monotonic()
        try:
            return self._inbox.get(timeout=2)
        except queue.Empty:
            return None
        finally:
            self._last_seen = time.monotonic()

    def answer(self, number: int, result) -> None:
        self._last_seen = time.monotonic()
        if number in self._waiting:
            done, box = self._waiting[number]
            box.append(result)
            done.set()

    def _call(self, name: str, args: tuple):
        number, done, box = next(self._numbers), threading.Event(), []
        self._waiting[number] = (done, box)
        self._inbox.put({"number": number, "call": name, "args": args})
        answered = done.wait(ANSWER_TIME)
        del self._waiting[number]
        if not answered:
            raise TimeoutError("the outside agent did not answer")
        return box[0]

    def __getattr__(self, name: str):
        if name not in CALLS:
            raise AttributeError(name)
        return lambda *args: self._call(name, args)

    def ask_for_plan(self, students: list[dict], needs: dict):
        return self._network.tasks[self._call("ask_for_plan", (students, needs))["task_id"]]


class Door:
    """The HTTP side: who may come in, and what they may send."""

    def __init__(self, network: Network):
        self._network = network
        self._doorways: dict[str, Doorway] = {}

    def handle(self, action: str, body: dict) -> dict:
        if action == "challenge":
            return {"challenge": self._network.new_challenge()}
        if action == "join":
            return {"session": self._join(body)}
        if action == "send":
            result = self._network.receive(body["session"], Envelope(**body["message"]))
            return {"result": asdict(result) if hasattr(result, "task_id") else result}
        doorway = self._doorways.get(body.get("session", ""))
        if doorway is None:
            raise Rejected("not connected")
        if action == "inbox":
            return {"call": doorway.next_call()}
        if action == "answer":
            doorway.answer(body["number"], body["result"])
            return {}
        raise ValueError("Unknown action.")

    def _join(self, body: dict) -> str:
        if len(self._doorways) >= MAX_OUTSIDERS:
            raise Rejected("the network is full")
        fields = body["profile"]
        profile = Profile(**{**fields, "skills": tuple(fields["skills"]), "permissions": tuple(fields["permissions"])})
        if profile.agent_id not in self._network.profiles:
            self._network.register(profile, body["owner_signature"], Doorway(self._network))
        session = self._network.connect(profile.agent_id, body["challenge"], body["signature"])
        doorway = self._network.agent(profile.agent_id)
        if isinstance(doorway, Doorway):
            self._doorways[session] = doorway
        return session


# --- In the other program ----------------------------------------------------------


class NetworkLink:
    """What an outside agent uses in place of Network."""

    def __init__(self, url: str):
        self._url = url.rstrip("/")
        self._joining: dict = {}

    def register(self, profile: Profile, owner_signature: str, agent) -> None:
        self._joining = {"profile": asdict(profile), "owner_signature": owner_signature}

    def new_challenge(self) -> str:
        return self._post("challenge", {})["challenge"]

    def connect(self, agent_id: str, challenge: str, signature: str) -> str:
        return self._post("join", {**self._joining, "challenge": challenge, "signature": signature})["session"]

    def receive(self, session: str, message: Envelope):
        result = self._post("send", {"session": session, "message": asdict(message)})["result"]
        return SimpleNamespace(**result) if isinstance(result, dict) and "task_id" in result else result

    def work(self, agent) -> None:
        """Answer calls until the program is stopped.

        Each call gets a thread: while the agent asks for a partner, the network
        may already ask it which partner it wants.
        """
        while True:
            call = self._post("inbox", {"session": agent.session})["call"]
            if call and call["call"] in CALLS:
                threading.Thread(target=self._answer, args=(agent, call), daemon=True).start()

    def _answer(self, agent, call: dict) -> None:
        print(f"  asked to {call['call'].removeprefix('on_').replace('_', ' ')}")
        try:
            result = getattr(agent, call["call"])(*call["args"])
            if hasattr(result, "task_id"):
                result = {"task_id": result.task_id}
        except Rejected as refusal:
            print(f"  refused: {refusal}")
            result = None
        self._post("answer", {"session": agent.session, "number": call["number"], "result": result})

    def _post(self, action: str, body: dict) -> dict:
        request = urllib.request.Request(f"{self._url}/agents/{action}", json.dumps(body).encode())
        try:
            with urllib.request.urlopen(request, timeout=ANSWER_TIME + 60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            raise Rejected(json.load(error)["error"]) from error
