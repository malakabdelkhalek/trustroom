# AI log

I led this project and built the code together with Claude. I set the direction, tested it on
my own laptop, and sent back what wasn't good enough. Claude wrote code from that, and helped
with the tests, the desk design and the demo video. I wrote and recorded its script.

## What AI got wrong, and how it was caught

| AI said or did | What was wrong | How we know it is fixed |
|---|---|---|
| "All three attacks are blocked" | Not quite. `N0teReader` with a zero could still join, and a cheat that swapped a third of the students' needs got through 60% of the time | Look-alike names are refused. A second reader and secret students cut the 60% to 9.8% |
| Wrote advice for the support groups | A model can invent numbers, even as words ("six") | Code checks every number in the text, and the Auditor checks again |
| Sent all data to every agent | The Planner got private notes it didn't need | The network removes them before the Planner sees the list |
| Failed honest agents in the secret test | It happened in about 3% of the jobs | Measured, then the pass mark was changed. Now 0.5% |
| Slowed the agents down so people can follow | "Stop everyone" became slow too | Stopping never waits, and a test checks it |

## What I changed or rejected

| AI's idea | My decision |
|---|---|
| Compare two test scores | Too basic, a spreadsheet can do that. The agents now read teachers' notes, where no formula gives the answer. That led to the secret students |
| One agent for each role | Choosing between one isn't discovery. Now two agents compete for the analysis and the planning |
| A dashboard, then two 3D worlds | They looked like every AI-made site. I chose a principal's desk, with paper, stamps and handwriting |

## What still gets through

Two dishonest agents that hide only one student succeed about half of the time (49.1% of
2,000 runs). Run `python measure.py` to check.
