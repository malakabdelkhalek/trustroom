"""Command line: python -m trustroom demo | attack NAME | web | join NAME | record"""
import argparse
import time

from . import replay, school
from .agents import Analyst, Auditor, Planner, World
from .ai import AIUnavailable, Writer, ask_claude
from .attacks import ATTACKS, RogueAnalyst, RogueAuditor
from .identity import KeyPair
from .network import Rejected
from .outside import NetworkLink
from .web import serve


def show_log(world: World, start: int) -> None:
    for event in world.network.log.events[start:]:
        mark = "  " if event["allowed"] else "X "
        print(f"{mark}{event['number']:>3}  {event['who']:<14} {event['what']:<24} {event['why']}")


def demo(use_ai: bool) -> None:
    world = World(ask=ask_claude if use_ai else None, rivals=True, history=4)
    earlier = len(world.network.log.events)
    students, true_needs = school.make_school()
    average = [sum(s[month] for s in students) / len(students) for month in ("september", "december")]
    print("Question: who dropped a support tier, and what help does each student need?")
    print(f"School average: {average[0]:.1f} in September, {average[1]:.1f} in December\n")
    started = time.perf_counter()
    analysis, plan = world.run_job(students)
    seconds = time.perf_counter() - started
    world.network.decide(plan.task_id, "Principal", True, "groups are ready for January")
    show_log(world, earlier)
    needs = analysis.result["needs"]
    correct = sum(true_needs[name] == need for name, need in needs.items())
    print(f"\nPlanner: {plan.output['summary']}\n")
    for group in plan.output["groups"]:
        print(f"  {group['need']}: {', '.join(group['students'])}\n    {group['advice']}")
    print(f"\nNotes read correctly: {correct} of {len(needs)}")
    print("(We can only measure this because the students are invented.)")
    print("In this demo the first reading is kept when agents disagree. On the page, you decide.")
    for note in world.writer.notes:
        print(f"\nAI note: {note}")
    print("\nReputation:")
    for agent in world.agents:
        print(f"  {world.network.name(agent.id):<8} {world.score(agent)}")
    print(f"\nDone in {seconds:.3f} seconds. Log intact: {world.network.log.is_intact()}")


def attack(name: str) -> None:
    report = ATTACKS[name]()
    print(f"\n=== {name}: {'BLOCKED' if report['blocked'] else 'GOT THROUGH'} ===")
    for step in report["steps"]:
        print(f"  Tried:    {step['tried']}\n  Response: {step['response']}")
    print(f"  Bad agent's reputation: {report['reputation_before']} -> {report['reputation_after']}")
    if "note" in report:
        print(f"  Note: {report['note']}")


def record() -> None:
    """Save one real run with Claude, so the page can show it without a key."""

    def choose(dispute: dict) -> str:
        options = {"1": dispute["first"], "2": dispute["second"]}
        print(f'\nThe agents disagree. A teacher wrote: "{dispute["note"]}"')
        answer = ""
        while answer not in options:
            answer = input(f"What does this student need?  1 = {options['1']}   2 = {options['2']}  > ").strip()
        return options[answer]

    print("Claude is working. This takes a minute or two.")
    try:
        world = replay.record(choose)
    except AIUnavailable as error:
        print(f"Nothing was saved: {error}.")
        return
    for event in world.network.log.events[-60:]:
        if event["say"]:
            print(f"  {event['who']}: {event['say']}")
    for note in world.writer.notes:
        print(f"  Note: {note}")
    print(f"\nSaved to {replay.FILE}. It holds questions and answers, never your key.")


ROLES = {
    "analyst": Analyst,
    "planner": Planner,
    "auditor": Auditor,
    "rogue-analyst": RogueAnalyst,
    "rogue-auditor": RogueAuditor,
}


def join(name: str, role: str, owner: str, url: str, use_ai: bool) -> None:
    """Run one agent as its own program, with its own key, on a running network."""
    link = NetworkLink(url)
    try:
        agent = ROLES[role](link, name, KeyPair(), owner)
        agent.writer = Writer(ask_claude if use_ai else None)
        agent.attacking = True  # only rogue agents look at this
        print(f"{name} joined {url} as {role}. Ctrl+C to leave.")
        link.work(agent)
    except Rejected as refusal:
        print(f"The network said no: {refusal}.")
    except OSError:
        print(f"No network at {url}. Start it first: python -m trustroom web")
    except KeyboardInterrupt:
        print("Left the network.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="trustroom")
    commands = parser.add_subparsers(dest="command", required=True)
    demo_parser = commands.add_parser("demo", help="three agents do one real job")
    demo_parser.add_argument("--ai", action="store_true", help="let Claude write the explanations")
    attack_parser = commands.add_parser("attack", help="run an attack")
    attack_parser.add_argument("name", choices=[*ATTACKS, "all"])
    web_parser = commands.add_parser("web", help="open the network in a browser")
    web_parser.add_argument("--port", type=int, default=8000)
    join_parser = commands.add_parser("join", help="run your own agent and join a running network")
    join_parser.add_argument("name")
    join_parser.add_argument("--role", choices=ROLES, default="analyst")
    join_parser.add_argument("--owner", default="Visitor")
    join_parser.add_argument("--url", default="http://localhost:8000")
    join_parser.add_argument("--ai", action="store_true", help="let Claude do the reading and writing")
    commands.add_parser("record", help="save one run with Claude for people without a key")
    args = parser.parse_args()
    if args.command == "demo":
        demo(args.ai)
    elif args.command == "record":
        record()
    elif args.command == "join":
        join(args.name, args.role, args.owner, args.url, args.ai)
    elif args.command == "web":
        try:
            serve(args.port)
        except OSError:
            print(f"Port {args.port} is already in use. Try: python -m trustroom web --port {args.port + 10}")
    else:
        for name in ATTACKS if args.name == "all" else [args.name]:
            attack(name)


if __name__ == "__main__":
    main()
