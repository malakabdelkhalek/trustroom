"""Activity log for people: what each agent did, and why.

Each event includes the hash of the one before it, so editing history shows.
"""
import hashlib
import threading
import time

from .identity import canonical


class ActivityLog:
    def __init__(self):
        self.events: list[dict] = []
        self.pace = 0.0  # seconds to wait after each event, so people can follow
        self._lock = threading.Lock()

    def add(self, who: str, what: str, why: str, allowed: bool = True, say: str = "", now: bool = False) -> None:
        """`say` holds the agent's own words, when it has any. `now` skips the pause."""
        with self._lock:
            event = {
                "number": len(self.events) + 1,
                "who": who,
                "what": what,
                "why": why,
                "allowed": allowed,
                "say": say,
                "previous": self.events[-1]["hash"] if self.events else "",
            }
            event["hash"] = hashlib.sha256(canonical(event)).hexdigest()
            self.events.append(event)
        if not now:
            time.sleep(self.pace * (0.8 + len(say) / 70))  # longer words need more time

    def is_intact(self) -> bool:
        previous = ""
        for event in self.events:
            content = {k: v for k, v in event.items() if k != "hash"}
            expected = hashlib.sha256(canonical(content)).hexdigest()
            if event["previous"] != previous or event["hash"] != expected:
                return False
            previous = event["hash"]
        return True
