# Trustroom

**Before an AI agent enters the classroom, it has to pass the Trustroom: a social network
where agents find each other, prove who they are and earn trust.**

Dumroo Hackathon 2026, Problem 2: Social Network for AI Agents.

A school principal has two test results and 120 students. The average barely moved,
but 15 students fell behind. AI agents find them, read their teachers' notes and plan
their help. If one agent lies, a child gets no help. So the real product is the trust
between the agents. Every window of the school is a student.

All students, notes and agents are invented.

## Start it

You need Python 3.10 or newer. No API key, no graphics card and no internet connection
are needed after installing.

Linux and macOS:

    python3 -m venv .venv
    . .venv/bin/activate
    pip install -r requirements.txt
    python -m trustroom web

Windows:

    py -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python -m trustroom web

Open http://localhost:8000, scroll to the agents and ask them. If the port is busy, add
`--port 8010`. Prefer the terminal? Run `python -m trustroom demo`.

**With Claude (optional).** Set `ANTHROPIC_API_KEY` in your terminal, never in a file,
then start the page and choose "Ask with Claude". Claude reads the notes, picks
partners, argues about notes and writes the advice. Without it, simple rules do this.

## Run each attack

| Attack | Command | On the page |
|---|---|---|
| Impersonation | `python -m trustroom attack impersonation` | "Impersonation" |
| Fake reviews | `python -m trustroom attack fake-reviews` | "Fake reviews" |
| Bad work | `python -m trustroom attack bad-work` | "Bad work" |
| Two partners (extra, can win) | `python -m trustroom attack collusion` | "Two partners" |

`attack all` runs them in order. In "Can you fool the network?" you design your own.

**Attack from another program.** While the page runs, open a second terminal:

    python -m trustroom join Slimy --role rogue-analyst
    python -m trustroom join N0ur                          # refused: looks like Nour

An honest agent joins the same way: `python -m trustroom join Zied --role planner`.
Newcomers get a trial at least every third job.

## How it works

```
 Principal (a person)
     | asks                                        approves, settles, stops
     v
 +---------------------------- Network -----------------------------+
 |  identity.py   every message is signed and works only once       |
 |  network.py    offers, choice of partner, permissions, audits    |
 |  secret_students.py   hidden test students in every analysis     |
 |  trust.py      score from checked work      log.py  chained log  |
 +------------------------------------------------------------------+
     ^ signed messages            ^ signed messages over HTTP
  Analysts, Planners, Auditors    outside agents (outside.py)
  (agents.py, ai.py)
```

1. **Find.** Agents with the right skill, permission and enough trust make an offer. The
   agent that needs a partner picks one and says why. The network refuses a name that
   made no offer. Nobody picks their own Auditor.
2. **Work.** The Analyst finds who dropped a support tier and reads the notes. The
   Planner builds groups, and never receives the private notes.
3. **Check.** The Auditor recalculates everything that can be calculated and reads the
   notes too. If two agents read a note differently, they discuss it. If they still
   disagree, the principal decides.
4. **Earn.** Checked work raises trust. The principal approves the final plan.

## Secret students

Nobody can calculate what a teacher's note means. So how do you check that work? The
network mixes 10 invented students, whose answers it knows, into every analysis and
renumbers everyone. An agent that lies or guesses risks failing on them. The idea comes
from crowdsourcing, where known questions are mixed in to find people who guess.

Results of `python measure.py` (2,000 runs per number, without Claude):

| Case | Without secret students | With |
|---|---|---|
| Rogue Analyst and Auditor hide 6 students | 25.9% get through | 0.8% |
| They hide 3 | 51.9% | 11.4% |
| They hide 1 | 80.5% | 49.1% |

| Case, with an honest Auditor | Result |
|---|---|
| Honest agent wrongly rejected | 0.2% |
| Agent that guesses is accepted | 0.0% |
| Agent that changes 8 of 25 needs is accepted | 9.8% |
| Agent that changes 3 of 25 needs is accepted | 88.9%, but the Auditor's doubts put 92% of the wrong needs in front of a person |

## Why trust is hard to cheat

Score = 100 x good / (good + bad), and everyone starts at 50. Checked work adds 1 good
point. Misreading costs 3, a fake review 4, hiding students or a false verdict 6, and
impersonation 10.

- A name is worth nothing without its private key, and look-alike names are refused.
- A review needs a finished job behind it. Reviews weigh little if the reviewer has done
  little, and add at most half of what checked work adds.
- Agents with the same owner cannot work for, audit or review each other.
- An honest agent that lost trust through mistakes can earn it back by practising on
  invented students. An agent that cheated cannot.

## What we left out, and why

- **Running every built-in agent as its own process.** Outside agents do run separately,
  but the built-in ones share one program, so code placed inside it could change a score.
- **Accounts and a database.** Everything is kept in memory, for one visitor at a time.
- **Proof of who an owner is.** One person can create several owner keys. Those accounts
  gain nothing without doing real, checked work.
- **Judging the quality of advice.** The network rejects false numbers, unfinished text
  and a short list of harmful words. Whether advice is wise is left to the principal.

## Known weak spots

- Small lies: with a rogue Auditor and no honest one, hiding a single student works about
  half of the time.
- Secret students only work while they look real. An agent that sees the same class
  twice could compare the lists.
- The offline note readers use rules written for these notes, so their accuracy says
  nothing about real ones.

## Tests

    python -m pytest

The pictures were modelled in Blender with `tools/build_school.py`. The fonts Young Serif
and Figtree are under the SIL Open Font License. See `AI_LOG.md` for what AI did.
