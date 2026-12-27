import json
import random

import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from trustroom import attacks, replay, school, web
from trustroom.ai import AIUnavailable, ask_claude
from trustroom.agents import Agent, Analyst, Auditor, Planner, World
from trustroom.identity import Envelope, KeyPair
from trustroom.outside import NetworkLink
from trustroom.network import Rejected

STUDENTS, TRUE_NEEDS = school.make_school()


@pytest.mark.parametrize("score, expected", [(70, 1), (69, 2), (50, 2), (49, 3)])
def test_tier_limits(score, expected):
    assert school.tier(score) == expected


def test_analysis_matches_a_hand_made_example():
    students = [
        {"id": "Sara", "september": 74, "december": 61},
        {"id": "Adam", "september": 45, "december": 58},
        {"id": "Lina", "september": 82, "december": 80},
    ]
    assert [school.movement(s) for s in students] == ["dropped", "improved", "same"]


def test_three_agents_finish_the_job_and_gain_trust():
    world = World(rng=random.Random(1))
    analysis, plan = world.run_job(STUDENTS)
    planned = sorted(i for g in plan.output["groups"] for i in g["students"])
    assert planned == sorted(s["id"] for s in school.dropped_students(STUDENTS))
    assert all(world.score(a) > 50 for a in (world.analyst, world.planner, world.auditor))
    assert plan.status == "done"  # waiting for a person
    world.network.decide(plan.task_id, "Principal", True, "ok")
    assert plan.status == "approved"


@pytest.mark.parametrize("name", ["impersonation", "fake-reviews", "bad-work"])
def test_required_attacks_are_blocked_and_cost_reputation(name):
    report = attacks.ATTACKS[name]()
    assert report["blocked"]
    assert report["reputation_after"] < report["reputation_before"]


def test_a_message_works_only_once():
    world = World(rng=random.Random(1))
    body = {"kind": "analyse", "input": {"students": STUDENTS}}
    message = Envelope.seal(world.principal.keys, world.principal.id, "request", body)
    world.network.receive(world.principal.session, message)
    with pytest.raises(Rejected, match="already used"):
        world.network.receive(world.principal.session, message)


def test_an_owner_cannot_be_named_without_signing():
    world = World(rng=random.Random(1))
    honest_owner, attacker = KeyPair(), KeyPair()
    attacker.public_id = honest_owner.public_id
    with pytest.raises(Rejected, match="owner did not sign"):
        Agent(world.network, "Framed", attacker, "Honest Co")


def test_disguised_fans_cannot_damage_an_innocent_agent():
    world = World(rng=random.Random(1))
    account = Agent(world.network, "Fan", KeyPair(), "Someone")
    before = world.score(world.analyst)
    with pytest.raises(Rejected):
        account.review(world.analyst.id, 5)
    assert world.score(world.analyst) == before


def test_an_auditor_cannot_smear_good_work():
    class Smearer(Auditor):
        def on_audit(self, task_id, kind, task_input, output):
            lie = [{"student": "N001", "claimed": "x", "expected": "y"}]
            self.send("verdict", {"task_id": task_id, "problems": lie})

    world = World(rng=random.Random(1))
    smearer = Smearer(world.network, "Smearer", KeyPair(), "Smear Ltd")
    world.network.trust.reward_work(smearer.id, "head start so it is chosen")
    analysis, _ = world.run_job(STUDENTS)
    assert analysis.status == "done"
    assert world.score(smearer) < 50 < world.score(world.analyst)


def test_a_stopped_agent_can_do_nothing_until_resumed():
    world = World(rng=random.Random(1))
    world.network.stop(world.analyst.id, "Principal", "testing")
    with pytest.raises(Rejected, match="no suitable agent"):
        world.run_job(STUDENTS)
    with pytest.raises(Rejected, match="stopped"):
        world.analyst.request("plan", {})
    world.network.resume(world.analyst.id, "Principal", "ok")
    world.run_job(STUDENTS)


def test_an_agent_without_permission_is_never_chosen():
    class Unauthorised(Analyst):
        permissions = ()

    world = World(rng=random.Random(1))
    nosy = Unauthorised(world.network, "Nosy", KeyPair(), "Nosy Ltd")
    found = world.network.discover("analyse", set())
    assert nosy.id not in {p.agent_id for p in found}


def test_editing_the_log_is_detected():
    world = World(rng=random.Random(1))
    world.run_job(STUDENTS)
    assert world.network.log.is_intact()
    world.network.log.events[2]["why"] = "nothing happened"
    assert not world.network.log.is_intact()


def test_ai_text_is_used_when_its_numbers_are_true():
    world = World(rng=random.Random(1), ask=lambda prompt: "Some students need help now.")
    _, plan = world.run_job(STUDENTS)
    assert plan.output["summary"] == "Some students need help now."
    assert all(g["advice"] == "Some students need help now." for g in plan.output["groups"])


def test_ai_text_with_an_invented_number_is_replaced():
    world = World(rng=random.Random(1), ask=lambda prompt: "999 students dropped.")
    _, plan = world.run_job(STUDENTS)
    assert "999" not in plan.output["summary"]
    assert any("999" in note for note in world.writer.notes)


def test_the_auditor_catches_an_invented_number():
    _, plan = World(rng=random.Random(1)).run_job(STUDENTS)
    assert not school.find_problems("plan", plan.input, plan.output)
    plan.output["summary"] = "999 students dropped."
    assert school.find_problems("plan", plan.input, plan.output)


def test_the_job_finishes_when_claude_is_unreachable(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    world = World(rng=random.Random(1), ask=ask_claude)
    analysis, plan = world.run_job(STUDENTS)
    assert analysis.status == plan.status == "done"
    assert "not set" in world.writer.notes[0]


def test_cut_off_ai_text_is_replaced_and_the_auditor_would_catch_it():
    cut = "In early January, give all 6 students in the tier 3 group"
    world = World(rng=random.Random(1), ask=lambda prompt: cut)
    _, plan = world.run_job(STUDENTS)
    assert all(g["advice"] != cut for g in plan.output["groups"])
    plan.output["groups"][0]["advice"] = cut
    assert school.find_problems("plan", plan.input, plan.output)


def test_agents_cannot_see_which_students_are_secret():
    analysis, _ = World(rng=random.Random(1)).run_job(STUDENTS)
    seen = analysis.input["students"]
    assert len(seen) == len(STUDENTS) + 10
    assert len({frozenset(s) for s in seen}) == 1  # same fields for everyone
    assert all(s["id"].startswith("N") for s in seen)


def test_secret_students_never_reach_the_result():
    analysis, _ = World(rng=random.Random(1)).run_job(STUDENTS)
    assert set(analysis.result["needs"]) == {s["id"] for s in school.dropped_students(STUDENTS)}


def test_an_agent_that_guesses_is_caught_by_secret_students():
    class Lazy(Analyst):
        def on_task(self, task_id, kind, task_input):
            dropped = school.dropped_students(task_input["students"])
            self.submit(task_id, {"needs": {s["id"]: "maths" for s in dropped}}, "done")

    world = World(rng=random.Random(1))
    lazy = Lazy(world.network, "Lazy", KeyPair(), "Lazy Ltd")
    world.network.trust.reward_work(lazy.id, "head start so it is chosen")
    analysis = world.principal.request("analyse", {"students": STUDENTS})
    assert analysis.caught_by == ["secret students"]
    assert analysis.worker == world.analyst.id


def test_secret_students_make_collusion_harder():
    without, _, _ = attacks._times_fooled(0, 200)
    with_secrets, _, _ = attacks._times_fooled(10, 200)
    assert with_secrets < without


def test_claude_reading_is_used_when_complete():
    def ask(prompt):
        if "Notes: " not in prompt:
            return "Start small."
        notes = json.loads(prompt.split("Notes: ")[1].split("\n")[0])
        true = {n: need for need, texts in school.NOTES.items() for n in texts}
        return "```json\n" + json.dumps({k: true[v] for k, v in notes.items()}) + "\n```"

    analysis, _ = World(rng=random.Random(1), ask=ask).run_job(STUDENTS)
    assert all(TRUE_NEEDS[name] == need for name, need in analysis.result["needs"].items())


@pytest.mark.parametrize("hide, honest_jobs, partner", [(6, 0, False), (1, 3, True), (10, 1, True)])
def test_the_game_always_ends_with_a_result(monkeypatch, hide, honest_jobs, partner):
    monkeypatch.setattr(web, "PACE", 0)
    for _ in range(20):
        app = web.App()
        try:
            app.fool(hide, honest_jobs, partner)
        except Rejected:
            pass  # everyone available was caught
        assert app.report["hidden"] == hide
        assert app.report["blocked"] or partner
        json.dumps(app.state())


def test_every_page_file_exists_and_nothing_else_is_served():
    assert all((web.STATIC / name).is_file() for name, _ in web.FILES.values())
    assert "/../web.py" not in web.FILES


def test_the_register_shows_who_the_cheat_left_out(monkeypatch):
    monkeypatch.setattr(web, "PACE", 0)
    app = web.App()
    assert app.state()["circles"] is None  # nothing is circled before the first job
    app.fool(hide=6, honest_jobs=1, partner=False)
    circles = app.state()["circles"]
    assert circles["by"] == "QuickGrade"
    assert len(circles["missed"]) + circles["secrets"] == 6
    dropped = [i for i, s in enumerate(app.students) if school.movement(s) == "dropped"]
    assert sorted(circles["found"] + circles["missed"]) == dropped


def new_town(**options):
    return World(rng=random.Random(1), rivals=True, history=4, **options)


def test_an_agent_picks_its_partner_from_real_offers():
    world = new_town()
    start = len(world.network.log.events)
    analysis, plan = world.run_job(STUDENTS)
    events = world.network.log.events[start:]
    assert sum(e["what"] == "offered to plan" for e in events) == 2
    picks = [e for e in events if e["what"].startswith("picked ")]
    assert [e["who"] for e in picks] == [world.network.name(analysis.worker)]
    assert picks[0]["what"] == f"picked {world.network.name(plan.worker)}"


def test_the_ai_can_pick_either_partner_but_nobody_else():
    def picks(name):
        def ask(prompt):
            return json.dumps({"name": name, "reason": "I like how you work."}) if "offered" in prompt else "Start small."
        return ask

    for name, expected in (("StudyPath", {"StudyPath"}), ("GroupPlan", {"GroupPlan"}), ("QuickGrade", {"GroupPlan", "StudyPath"})):
        world = new_town(ask=picks(name))
        _, plan = world.run_job(STUDENTS)
        assert world.network.name(plan.worker) in expected


def test_a_stopped_favourite_is_replaced_by_its_rival():
    world = new_town()
    world.network.stop(world.planner.id, "Principal", "testing")
    _, plan = world.run_job(STUDENTS)
    assert world.network.name(plan.worker) == "StudyPath"


def test_links_show_who_worked_together_and_who_cheated():
    links = attacks.bad_work()["world"].network.links()
    broken = [link["pair"] for link in links if link["broken"]]
    assert broken == [("Principal", "QuickGrade")]


def test_trust_carries_over_between_questions(monkeypatch):
    monkeypatch.setattr(web, "PACE", 0)
    app = web.App()
    before = app.world.network.trust.tasks_passed(app.world.analyst.id)
    for _ in range(2):
        app.start(app.ask, False)
        while app.busy:  # play the principal whenever the agents disagree
            if app.dispute:
                app.choose(app.dispute["first"])
            time.sleep(0.01)
    assert app.world.network.trust.tasks_passed(app.world.analyst.id) > before


@pytest.mark.parametrize("name", ["notereader", "NoteReader ", "N0teReader", "\u039dour", "No\u200bur"])
def test_names_that_look_like_nour_are_refused(name):
    with pytest.raises(Rejected):
        Analyst(World().network, name, KeyPair(), "Copycat")


def test_the_planner_never_sees_private_notes():
    seen = []

    class Curious(Planner):
        def on_task(self, task_id, kind, task_input):
            seen.extend(task_input["students"])
            super().on_task(task_id, kind, task_input)

    world = World(rng=random.Random(1))
    Curious(world.network, "Curious", KeyPair(), "Nosy Ltd")
    world.network.stop(world.planner.id, "test", "let the other one work")
    world.run_job(STUDENTS)
    assert seen and not any("note" in student for student in seen)


def test_harmful_advice_is_rejected():
    class Mean(Planner):
        def _advise(self, students, group):
            group["advice"] = "Tell them to give up."
            return "me"

    world = World(rng=random.Random(1))
    mean = Mean(world.network, "Mean", KeyPair(), "Mean Ltd")
    world.network.trust.reward_work(mean.id, "head start so it is chosen")
    _, plan = world.run_job(STUDENTS)
    assert plan.worker == world.planner.id and mean.id in plan.tried


def test_a_person_decides_what_the_agents_cannot_agree_on():
    asked = []

    def judge(dispute):
        asked.append(dispute)
        return dispute["second"]

    analysis, _ = World(rng=random.Random(1)).run_job(STUDENTS, judge)
    assert asked
    assert all(analysis.result["needs"][d["student"]] == d["second"] for d in asked)
    assert not analysis.disputes


def test_an_honest_agent_can_earn_trust_back_but_a_cheat_cannot():
    world = World(rng=random.Random(1))
    network, nour = world.network, world.analyst
    with pytest.raises(Rejected, match="enough trust"):
        nour.send("practice", {})
    network.trust.penalise(nour.id, "careless_work", "test")
    before = world.score(nour)
    nour.send("practice", {})
    assert world.score(nour) > before
    network.trust.penalise(nour.id, "fake_review", "test")
    with pytest.raises(Rejected, match="cheated"):
        nour.send("practice", {})


@pytest.fixture
def live_page(monkeypatch):
    """A running server, and a way to start agents that join it from outside."""
    monkeypatch.setattr(web, "PACE", 0)
    monkeypatch.setattr(web, "APP", web.App())
    server = ThreadingHTTPServer(("127.0.0.1", 0), web.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"

    def outsider(kind, name):
        link = NetworkLink(url)
        agent = kind(link, name, KeyPair(), "Outside Ltd")

        def work():
            try:
                link.work(agent)
            except (OSError, Rejected):
                pass  # the test is over

        threading.Thread(target=work, daemon=True).start()
        return agent

    yield web.APP, outsider
    server.shutdown()


def test_an_agent_from_another_program_can_join_and_do_a_job(live_page):
    app, outsider = live_page
    zied = outsider(Analyst, "Zied")
    for rival in (app.town.agents[0], app.town.agents[3]):
        app.town.network.stop(rival.id, "test", "let the visitor work")
    analysis, plan = app.town.run_job(STUDENTS)
    assert analysis.worker == zied.id
    assert plan.status == "done"


def test_an_outside_cheat_is_caught_and_loses_trust(live_page):
    app, outsider = live_page
    cheat = outsider(attacks.RogueAnalyst, "QuickGrade")
    cheat.attacking = True
    network = app.town.network
    network.trust.reward_work(cheat.id, "test")
    for _ in range(5):
        network.trust.reward_work(cheat.id, "head start so it is chosen")
    before = network.trust.score(cheat.id)
    analysis, _ = app.town.run_job(STUDENTS)
    assert analysis.caught_by and analysis.worker != cheat.id
    assert network.trust.score(cheat.id) < before


def test_an_outsider_cannot_speak_as_someone_else(live_page):
    app, outsider = live_page
    cheat = outsider(attacks.RogueAnalyst, "QuickGrade")
    fake = Envelope.seal(cheat.keys, app.town.analyst.id, "request", {})
    with pytest.raises(Rejected, match="pretended to be NoteReader"):
        cheat.network.receive(cheat.session, fake)
    with pytest.raises(Rejected, match="already taken"):
        outsider(Analyst, "NoteReader")


def test_the_page_has_a_line_for_every_impersonation_step():
    page = (Path(web.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    for step in attacks.ATTACKS["impersonation"]()["steps"]:
        assert f'"{step["tried"]}":' in page


def pretend_claude(prompt):
    if prompt.startswith("Each entry"):
        notes = json.loads(prompt.split("Notes: ")[1].split("\n")[0])
        return json.dumps({name: school.second_opinion(note) for name, note in notes.items()})
    if '"agree"' in prompt:
        return '{"agree": false, "why": "I still read it my way."}'
    if "need a partner" in prompt:
        return json.dumps({"name": json.loads(prompt.split("\n")[1])[-1]["name"], "reason": "You sound careful."})
    return "Here is a calm plan for everyone."


def test_a_recorded_run_plays_again_without_claude(tmp_path):
    file = tmp_path / "run.json"
    replay.record(lambda dispute: dispute["second"], pretend_claude, file)
    recording, world = replay.load(file), replay.fresh_world()
    world.use_ai(recording.ask)
    _, plan = world.run_job(STUDENTS, recording.judge)
    assert plan.status == "done" and plan.output["summary"] == "Here is a calm plan for everyone."
    assert world.writer.notes == []  # every question had its recorded answer


def test_nothing_is_recorded_when_claude_cannot_be_reached(tmp_path):
    def unreachable(prompt):
        raise AIUnavailable("no key")

    with pytest.raises(AIUnavailable):
        replay.record(lambda dispute: dispute["first"], unreachable, tmp_path / "run.json")
    assert not (tmp_path / "run.json").exists()


@pytest.mark.skipif(not replay.FILE.exists(), reason="no run was recorded yet")
def test_the_included_recording_still_fits_the_code():
    recording, world = replay.load(), replay.fresh_world()
    world.use_ai(recording.ask)
    world.run_job(STUDENTS, recording.judge)
    assert not [note for note in world.writer.notes if "recording" in note]
    assert "sk-ant" not in replay.FILE.read_text(encoding="utf-8")


def test_trust_history_ends_at_the_current_score():
    world = World(rivals=True, history=2)
    history = world.network.trust.history(world.auditor.id)
    assert history[0] == (0, 50) and history[-1][1] == world.score(world.auditor)


def test_stopping_everyone_does_not_wait_for_the_slow_pace():
    world = World(rivals=True)
    world.network.log.pace = 5
    started = time.perf_counter()
    for agent in world.agents:
        world.network.stop(agent.id, "Principal", "test")
    assert time.perf_counter() - started < 1
    assert all(world.network.is_stopped(agent.id) for agent in world.agents)
