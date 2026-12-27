"""Reputation: checked work counts most, opinions count little.

score = 100 * good / (good + bad), where everyone starts with 2 good and 2 bad
points (score 50). Every change is kept as an entry, so a score can be explained.
"""
from dataclasses import dataclass

START_POINTS = 2.0
WORK_PASSED = 1.0
PENALTIES = {
    "bad_work": 6.0,
    "careless_work": 3.0,
    "false_verdict": 6.0,
    "impersonation": 10.0,
    "fake_review": 4.0,
}
# Reviews can never add more than this share of an agent's checked work.
REVIEW_CAP = 0.5
# These are cheating, not mistakes: practice jobs cannot repair them.
CHEATING = {"bad_work", "false_verdict", "impersonation", "fake_review"}


@dataclass(frozen=True)
class Entry:
    agent_id: str
    kind: str  # "work", "review" or a key of PENALTIES
    points: float  # positive is good, negative is bad
    reason: str


class TrustLedger:
    def __init__(self):
        self.entries: list[Entry] = []
        self._reviews_between: dict[tuple[str, str], int] = {}

    def tasks_passed(self, agent_id: str) -> int:
        return sum(e.agent_id == agent_id and e.kind == "work" for e in self.entries)

    def score(self, agent_id: str) -> float:
        mine = [e for e in self.entries if e.agent_id == agent_id]
        work = sum(e.points for e in mine if e.kind == "work")
        bad = -sum(e.points for e in mine if e.kind in PENALTIES)

        limit = REVIEW_CAP * work
        reviews = sum(e.points for e in mine if e.kind == "review")
        reviews = max(-limit, min(limit, reviews))

        good = START_POINTS + work + max(reviews, 0)
        bad += START_POINTS + max(-reviews, 0)
        return round(100 * good / (good + bad), 1)

    def credibility(self, agent_id: str) -> float:
        """How much an agent's opinion is worth: 0 until it has done real work."""
        done = self.tasks_passed(agent_id)
        return done / (done + 3) * self.score(agent_id) / 100

    def has_cheated(self, agent_id: str) -> bool:
        return any(e.agent_id == agent_id and e.kind in CHEATING for e in self.entries)

    def reward_work(self, agent_id: str, reason: str) -> None:
        self.entries.append(Entry(agent_id, "work", WORK_PASSED, reason))

    def penalise(self, agent_id: str, kind: str, reason: str) -> None:
        self.entries.append(Entry(agent_id, kind, -PENALTIES[kind], reason))

    def add_review(self, reviewer_id: str, reviewer_owner: str, agent_id: str, stars: int) -> float:
        """Record a review and return its weight. Repeats halve in weight."""
        pair = (reviewer_owner, agent_id)
        repeats = self._reviews_between.get(pair, 0)
        self._reviews_between[pair] = repeats + 1
        weight = self.credibility(reviewer_id) * 0.5**repeats
        points = weight * (stars - 3) / 2
        self.entries.append(Entry(agent_id, "review", points, f"{stars} stars, weight {weight:.2f}"))
        return weight
