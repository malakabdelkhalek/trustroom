"""The real task: who dropped a support tier, and what help does each one need?

Marks can be checked exactly. A teacher's note cannot: there is no formula for
what it means. That is why the network also plants secret students (network.py).
All students and notes are invented.
"""
import math
import random
import re

GROUP_SIZE = 6
WHOLE_REPORT = None  # used when a problem is not about one student

NOTES = {
    "attendance": (
        "Has been absent most Mondays since October.",
        "Arrives after the first lesson nearly every day.",
        "We have not seen much of this student since the autumn trip.",
        "Good when present, but the seat is often empty.",
    ),
    "reading": (
        "Loses the thread in long texts and asks what the question means.",
        "Reads slowly and skips words when reading aloud.",
        "Does well when I explain a task out loud, but not from the sheet.",
        "Struggles to pick out the main idea of a paragraph.",
    ),
    "maths": (
        "Still mixes up fractions and percentages.",
        "Multiplication facts are not secure, so longer problems fall apart.",
        "Sets up equations correctly, then makes errors in every step.",
        "Is lost as soon as a graph or a negative number appears.",
    ),
    "confidence": (
        "Knows the answer but will not raise a hand.",
        "Gives up quickly and says 'I am just bad at this'.",
        "Hands in blank pages in tests after doing the same work well in class.",
        "Has gone very quiet since the first test results.",
    ),
}
NEEDS = tuple(NOTES)

_KEYWORDS = {
    "attendance": ("absent", "arrives", "present", "seen"),
    "reading": ("read", "text", "paragraph"),
    "maths": ("fraction", "multiplication", "equation", "graph"),
    "confidence": ("gives up", "quiet", "blank", "raise a hand"),
}


# --- Invented students -------------------------------------------------------


def tier(score: int) -> int:
    """Tier 1 is on track, 2 needs some help, 3 needs a lot. Cut-offs are ours."""
    if score >= 70:
        return 1
    return 2 if score >= 50 else 3


def movement(student: dict) -> str:
    before, after = tier(student["september"]), tier(student["december"])
    if after > before:
        return "dropped"  # a higher tier number means more help is needed
    return "improved" if after < before else "same"


def make_student(name: str, rng: random.Random) -> tuple[dict, str]:
    """Return a student and what their note really means."""
    september = rng.randint(35, 95)
    december = max(0, min(100, september + rng.randint(-14, 14)))
    need = rng.choice(NEEDS)
    note = rng.choice(NOTES[need])
    return {"id": name, "september": september, "december": december, "note": note}, need


def make_school(count: int = 120, seed: int = 7) -> tuple[list[dict], dict[str, str]]:
    """Return the students, and the true needs. Agents never see the needs."""
    rng = random.Random(seed)
    pairs = [make_student(f"S{number:03}", rng) for number in range(1, count + 1)]
    return [student for student, _ in pairs], {s["id"]: need for s, need in pairs}


# --- Doing the work ----------------------------------------------------------


def guess_need(note: str) -> str:
    """Offline reader. It misses notes that say something indirectly."""
    for need, words in _KEYWORDS.items():
        if any(word in note.lower() for word in words):
            return need
    return "confidence"


def second_opinion(note: str) -> str:
    """Another offline reader, who sees some notes differently. That is the point."""
    unlike = {
        "Hands in blank pages in tests after doing the same work well in class.": "maths",
        "Sets up equations correctly, then makes errors in every step.": "confidence",
        "Does well when I explain a task out loud, but not from the sheet.": "reading",
    }
    return unlike.get(note, guess_need(note))


def without_notes(students: list[dict]) -> list[dict]:
    return [{key: value for key, value in s.items() if key != "note"} for s in students]


def dropped_students(students: list[dict]) -> list[dict]:
    return [s for s in students if movement(s) == "dropped"]


def plan_groups(needs: dict[str, str]) -> list[dict]:
    """Small groups of students who need the same kind of help."""
    groups = []
    for need in NEEDS:
        members = sorted(name for name, value in needs.items() if value == need)
        parts = math.ceil(len(members) / GROUP_SIZE)  # split evenly, so nobody is left alone
        for part in range(parts):
            groups.append({"need": need, "students": members[part::parts]})
    return groups


def analysis_facts(students: list[dict]) -> dict:
    moves = [movement(s) for s in students]
    return {
        "students": len(students),
        "dropped_a_tier": moves.count("dropped"),
        "improved_a_tier": moves.count("improved"),
        "average_september": _average(students, "september"),
        "average_december": _average(students, "december"),
    }


def group_facts(students: list[dict], group: dict) -> dict:
    members = [s for s in students if s["id"] in group["students"]]
    return {
        "students": len(members),
        "average_september": _average(members, "september"),
        "average_december": _average(members, "december"),
    }


def _average(students: list[dict], month: str) -> float:
    return round(sum(s[month] for s in students) / len(students), 1)


# --- Checking the work -------------------------------------------------------


_NUMBER_WORDS = dict(
    zip(
        "two three four five six seven eight nine ten eleven twelve".split(),
        range(2, 13),
    )
)


def invented_numbers(text: str, facts: dict) -> list[str]:
    """Numbers in a text that are not among the facts."""
    allowed = {float(value) for value in facts.values()}
    found = [(n, float(n)) for n in re.findall(r"\d+(?:\.\d+)?", text)]
    found += [(w, _NUMBER_WORDS[w]) for w in re.findall(r"[a-z]+", text.lower()) if w in _NUMBER_WORDS]
    return [shown for shown, value in found if value not in allowed]


def is_finished(text: str) -> bool:
    """Cut-off advice is useless to a teacher, so a text must end properly."""
    return text.strip().endswith((".", "!", "?"))


def find_problems(kind: str, task_input: dict, output: dict, only: set[str] | None = None) -> list[dict]:
    """Check everything that can be calculated. `only` limits it to some students."""
    students = [s for s in task_input["students"] if only is None or s["id"] in only]
    try:
        if kind == "analyse":
            return _analysis_problems(task_input["students"], students, output["needs"])
        return _plan_problems(task_input, students, output)
    except (KeyError, TypeError, AttributeError, ZeroDivisionError):
        return [_problem(WHOLE_REPORT, "unreadable report", "the agreed format")]


def _analysis_problems(everyone: list[dict], students: list[dict], needs: dict) -> list[dict]:
    problems = []
    if unknown := set(needs) - {s["id"] for s in everyone}:
        problems.append(_problem(WHOLE_REPORT, f"unknown students {sorted(unknown)}", "real students"))
    for student in students:
        listed, dropped = student["id"] in needs, movement(student) == "dropped"
        if listed != dropped:
            claimed = "dropped" if listed else "did not drop"
            problems.append(_problem(student["id"], claimed, movement(student)))
        elif listed and needs[student["id"]] not in NEEDS:
            problems.append(_problem(student["id"], str(needs[student["id"]]), "a known need"))
    return problems


def _plan_problems(task_input: dict, students: list[dict], output: dict) -> list[dict]:
    everyone, needs = task_input["students"], task_input["needs"]
    problems = _text_problems(output["summary"], analysis_facts(everyone))
    places: dict[str, list[str]] = {}
    for group in output["groups"]:
        if len(group["students"]) > GROUP_SIZE:
            problems.append(_problem(WHOLE_REPORT, "group too big", f"at most {GROUP_SIZE}"))
        for name in group["students"]:
            places.setdefault(name, []).append(group["need"])
        problems += _text_problems(group["advice"], group_facts(everyone, group))
    for student in students:
        # Recalculated from the marks, so a shortened student list is caught too.
        name = student["id"]
        expected = [needs.get(name, "missing")] if movement(student) == "dropped" else []
        if places.get(name, []) != expected:
            problems.append(_problem(name, f"groups {places.get(name, [])}", f"groups {expected}"))
    return problems


_HARMFUL = re.compile(r"\b(give up|punish|expel|hopeless|lazy|stupid|shame|humiliate|ignore them)\b", re.I)


def _text_problems(text: str, facts: dict) -> list[dict]:
    problems = []
    if invented := invented_numbers(text, facts):
        problems.append(_problem(WHOLE_REPORT, f"numbers {invented}", "only true numbers"))
    if not is_finished(text):
        problems.append(_problem(WHOLE_REPORT, "text cut off", "complete sentences"))
    if _HARMFUL.search(text):
        problems.append(_problem(WHOLE_REPORT, "harmful advice", "kind advice"))
    return problems


def _problem(student: str | None, claimed: str, expected: str) -> dict:
    return {"student": student, "claimed": claimed, "expected": expected}
