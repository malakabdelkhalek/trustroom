# AI log

Tool: Claude (planning, code, tests). Decisions by Malak.

| What AI did | What was wrong | What we changed |
|---|---|---|
| Guessed the theme would be school data | The problems were trading, agents and clinical data | Read the briefs first |
| Recommended Problem 3 | Undervalued interest and fit with agent work | Malak chose Problem 2 |
| Started coding a maths worksheet job | The plan had not been agreed | Malak stopped it; the draft was deleted |
| Proposed the school tier job | - | Based on a question in Dumroo's own LinkedIn posts, which Malak collected |
| Wrote the network, attacks and tests | Collusion can get through | Kept, measured and reported as a known limit |
| Connected Claude to write the explanations | A model can invent numbers | Code checks every digit; invented ones are rejected and the Auditor checks again |
| Claude wrote advice for each group | In Malak's first live run one text stopped mid-sentence, and the Auditor passed it | Unfinished text is now rejected, retried once, and also checked by the Auditor |
| First version of the job: compare two test scores | Malak found it too basic; a spreadsheet can do it | Agents now read teachers' notes, checked with secret students |
| Set the pass mark for secret students at 70% | Honest agents were wrongly rejected about 3% of the time | Pass mark lowered to 60%, with a smaller penalty for misreading; now 0.5% |
| Checked AI texts for invented numbers | Claude wrote "six" as a word, which the check could not see | Number words from two to twelve are now checked too |
| Made a plain dashboard for the first page | Malak found it too basic | Rebuilt as a 3D school, on her request for a scroll-driven 3D page with agents that talk |
| Wrote the 3D scene | Text was unreadable over the windows, and a character hid another | Found in screenshots and fixed |
| Built the 3D school with live WebGL | Malak's browser cannot draw WebGL, so it might fail for judges too | Remade in Blender as pictures, drawn on a plain 2D canvas |
| Drew worried eyebrows on the characters | They looked angry | Seen in the first test pictures, then re-rendered |
| Built one agent per role | Choosing the best of one is not discovery | Malak felt we were not answering the challenge; now two agents compete and one picks |
| Wrote a template saying "a five-question check" | Our own checker rejected "five" as an invented number | Text corrected; the checker worked |
| Wrote the characters' lines | Too generic | Agents now quote a real note and give their reasons |
| Said the three attacks were blocked | A strict review found close variations that worked: `Nour ` with a space, `N0ur`, and swapping a third of the needs (60% accepted) | Look-alike names refused; a second reader and a stricter test cut that to 9.8% |
| Sent all data to every agent | The Planner received private notes it did not need | The network now removes them |
| Wrote the outside-agent client | It froze: an agent asking for a partner could not answer "which one?" | A test caught it; each call now runs on its own |
| Measured how many wrong needs reach the plan | It counted good corrections as mistakes | Compared with the true needs instead |
| Claude wrote the January plan | Malak's live test showed "the group" for a single student, "this week" for January, and four versions of "meet and ask" | The request now says how many students there are and asks for one real activity |
