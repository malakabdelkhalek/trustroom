"""Secret students: questions the network already knows the answer to.

When nobody can calculate the right answer, we can still test the agent. The
network hides a few invented students among the real ones and gives everybody a
new random number, so an agent cannot tell which are which.

The idea comes from crowdsourcing, where known questions are mixed in to find
people who guess. Fresh secret students are made for every task.
"""
import random
from dataclasses import dataclass

from . import school

# Reading a note is a judgement, so perfection is not required. Someone who
# only guesses gets about 25% right.
MIN_CORRECT = 0.6
# When the Auditor disagrees with many readings, the test gets harder.
MANY_DOUBTS = 0.35
MIN_CORRECT_IF_DOUBTED = 0.9


@dataclass(frozen=True)
class MixedClass:
    students: list[dict]  # what agents see: real and secret, renumbered
    real_names: dict[str, str]  # new number -> real student
    answers: dict[str, str]  # new number -> true need, for secret students only

    def problems(self, needs: dict, doubted: bool = False) -> tuple[list[str], list[str]]:
        """Return (secret students left out, secret students misread)."""
        missing = [name for name in self.answers if name not in needs]
        misread = [n for n, need in self.answers.items() if n in needs and needs[n] != need]
        pass_mark = MIN_CORRECT_IF_DOUBTED if doubted else MIN_CORRECT
        too_many = len(misread) > round((1 - pass_mark) * len(self.answers), 6)
        return missing, misread if too_many else []

    def right_answers(self, needs: dict) -> int:
        return sum(needs.get(name) == need for name, need in self.answers.items())

    def without_secrets(self, needs: dict) -> dict:
        return {self.real_names[n]: need for n, need in needs.items() if n in self.real_names}


def mix_in(students: list[dict], count: int, rng: random.Random) -> MixedClass:
    secrets = []
    while len(secrets) < count:
        student, need = school.make_student("", rng)
        if school.movement(student) == "dropped":
            secrets.append((student, need))

    everyone = [(s, s["id"], None) for s in students] + [(s, None, need) for s, need in secrets]
    rng.shuffle(everyone)
    seen, real_names, answers = [], {}, {}
    for number, (student, real_name, need) in enumerate(everyone, start=1):
        name = f"N{number:03}"
        seen.append({**student, "id": name})
        if real_name is None:
            answers[name] = need
        else:
            real_names[name] = real_name
    return MixedClass(seen, real_names, answers)


def practice_class(count: int, rng: random.Random) -> MixedClass:
    """Only invented students: a safe way for an agent to earn trust back."""
    return mix_in([], count, rng)
