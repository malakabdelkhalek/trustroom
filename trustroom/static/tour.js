// The guided tour. Nothing in it is acted: it presses the same buttons a visitor can press,
// waits for the network's real answers, and moves a camera over the desk.
const $ = (id) => document.getElementById(id);
const make = (tag, text = "", className = "") => Object.assign(document.createElement(tag), { textContent: text, className });
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const onPhone = () => innerWidth <= 900;

// Places on the desk: left, top, width, height, and what to scroll to on a phone.
const COUNT_AND_NOTES = [22, 300, 1190, 440, "pile"];
const DESK = [0, 0, 1560, 800, "form"];
const REGISTER = [22, 10, 566, 470, "register"];
const COUNT = [22, 300, 566, 440, "count"];
const CARDS = [600, 6, 956, 282, "cards"];
const NOTES = [600, 280, 620, 440, "pile"];
const NOTES_AND_FORM = [600, 280, 956, 440, "form"];

class Left extends Error {}

export async function tour({ post, state, working }) {
  let left = false;
  const shown = []; // every note that reached the desk since the last button
  const remember = ({ detail }) => shown.push(detail);
  document.addEventListener("slip", remember);

  // --- The camera ---------------------------------------------------------------------
  const wood = make("div");
  wood.id = "wood";
  document.body.prepend(wood);
  document.body.classList.add("touring");
  const layers = [wood, $("desk"), $("light")];

  function look([x, y, w, h, id], most = 2.4) {
    if (onPhone()) return $(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
    const fit = Math.min(innerWidth / 1560, innerHeight / 800, 1.6);
    const strip = most === 1 ? 0 : $("strip").offsetHeight + 20;
    const zoom = Math.max(1, Math.min(most, (innerWidth * 0.96) / (w * fit), (innerHeight - strip) / (h * fit)));
    const move = (size, middle, wanted) => Math.min(0, Math.max(size - size * zoom, wanted - middle * zoom));
    const dx = move(innerWidth, (innerWidth - 1560 * fit) / 2 + (x + w / 2) * fit, innerWidth / 2);
    const dy = move(innerHeight, (innerHeight - 800 * fit) / 2 + (y + h / 2) * fit, (innerHeight - strip) / 2);
    for (const layer of layers) {
      layer.style.translate = `${dx}px ${dy}px`;
      layer.style.scale = zoom;
    }
  }
  /** The place of any paper that is on the desk now. */
  function placeOf(node, room = 14) {
    let [x, y] = [0, 0];
    for (let at = node; at && at.id !== "desk"; at = at.offsetParent) [x, y] = [x + at.offsetLeft, y + at.offsetTop];
    return [x - room, y - room, node.offsetWidth + 2 * room, node.offsetHeight + 2 * room, node.id];
  }
  const card = (name) => [...document.querySelectorAll(".card")].find((node) => node.querySelector("b").textContent === name);

  // --- The strip of paper that tells the story --------------------------------------------
  const strip = make("section", "", "paper");
  strip.id = "strip";
  strip.setAttribute("aria-live", "polite");
  const label = make("p", "", "print");
  const words = make("p", "", "words");
  const buttons = make("div", "", "strip-buttons");
  const leave = make("button", "Leave the tour", "plain");
  leave.onclick = () => { left = true; };
  strip.append(label, words, buttons, leave);
  document.body.append(strip);

  const check = () => { if (left) throw new Left(); };
  async function until(ready) {
    while (!ready()) { check(); await wait(80); }
    check();
  }
  /** Shows a sentence and stays long enough to read it. */
  async function say(text) {
    words.textContent = text;
    words.classList.remove("fresh");
    void words.offsetWidth; // starts the animation again
    words.classList.add("fresh");
    const end = performance.now() + 1500 + text.length * 42;
    await until(() => performance.now() >= end);
  }
  /** A button on the strip. If nobody presses it, the tour goes on by itself. */
  async function press(text, seconds = 7) {
    let pressed = false;
    const button = make("button", text, "tape blue");
    button.style.setProperty("--time", `${seconds}s`);
    button.onclick = () => { pressed = true; };
    buttons.replaceChildren(button);
    const end = performance.now() + seconds * 1000;
    await until(() => pressed || performance.now() >= end);
    buttons.replaceChildren();
  }
  const chapter = (title) => { label.textContent = title; };
  const note = (start) => until(() => shown.some((slip) => slip.what?.startsWith(start)) || !working());

  /** A paper that shows how the network knows something. */
  function prove(title, rows, last) {
    $("proof")?.remove();
    if (!title) return;
    const proof = make("section", "", "paper");
    proof.id = "proof";
    proof.append(make("h2", title));
    const table = make("table");
    for (const row of rows) {
      const line = make("tr");
      line.append(...row.map((cell, i) => make(i ? "td" : "th", cell)));
      table.append(line);
    }
    proof.append(table, make("p", last));
    $("desk").append(proof);
  }
  async function begin(action, body) {
    await until(() => !working());
    const before = state().run;
    prove();
    shown.length = 0;
    post(action, body);
    await until(() => state().run > before);
  }

  // --- The story -----------------------------------------------------------------------
  async function problem() {
    const { marks, facts } = state();
    chapter("The problem");
    const inside = (place) => place % 12 > 2 && place % 12 < 9 && place > 24 && place < 96; // away from the edges
    const place = marks.findIndex(([september, december], i) => inside(i) && september >= 70 && december < 60);
    const cell = $("marks").querySelectorAll("td")[place];
    cell.classList.add("this-one");
    look(placeOf(cell, 40), 5);
    await say(`This student had ${marks[place][0]} in September, and ${marks[place][1]} in December.`);
    look(REGISTER, 1.4);
    await say(`${facts.dropped_a_tier} of ${facts.students} students are falling behind like this. The average moved from ${facts.average_september} to ${facts.average_december}, so nobody sees them.`);
    look(DESK, 1);
    await say("AI agents could find them. But if one agent lies, a student gets no help. So who can you trust?");
  }

  async function profiles() {
    chapter("They asked for: agent profiles");
    look(CARDS);
    await say("This is a social network for AI agents. Each card shows its job, its owner, and how much the others trust it.");
    look(placeOf(card("GroupPlan")), 2.6);
    await say("It shows limits too. GroupPlan makes plans, but can never read a teacher's private notes.");
  }

  async function teamwork() {
    chapter("They asked for: discovery, without a person choosing");
    look(NOTES);
    words.textContent = "You're the principal. Ask one question, and watch who answers.";
    await press("Who is falling behind?");
    await begin("ask", { ai: false });
    words.textContent = "Nobody chose them. Agents with the right skill and permission make an offer.";
    await note("chosen to analyse");
    const worker = shown.find((slip) => slip.what === "chosen to analyse")?.who || "The Analyst";
    look(placeOf(card(worker)), 2.2);
    await say(`${worker} gets the job. It has the highest trust, and it earned that with checked work.`);

    chapter("They asked for: three agents, one real task");
    look(REGISTER, 1.4);
    await note("handed in analyse");
    wait(2200).then(() => left || look(COUNT, 1.4));
    await say(`Agent one: ${worker} compares every mark, reads the teachers' notes, and circles who needs help.`);
    look(NOTES);
    await note("chosen to audit");
    await say("Agent two checks all of it again. The network picks the checker, and it always has another owner.");
    await note("tested");
    const result = shown.find((slip) => slip.what?.startsWith("tested"))?.text.match(/\d+/g) || ["10", "10"];
    chapter("Our own idea: secret students");
    prove("The list the agent got", [["Real students", "120"], ["Invented students", result[0]], ["Total", String(120 + Number(result[0]))]], `The network knows the answers for the invented ones. ${worker} got ${result[1]} of ${result[0]} right.`);
    look(NOTES_AND_FORM);
    await say("Nobody can calculate what a teacher's note means. So the network hides invented students in every list. An agent that lies can't tell who is real.");
    prove();

    let asked = false;
    await until(() => (state().dispute && !working.queued()) || shown.some((slip) => slip.what === "asked for: plan") || !working());
    if (state().dispute) {
      asked = true;
      chapter("They asked for: human control");
      look(NOTES_AND_FORM);
      words.textContent = "They read the same note, and still disagree. So the work stops, and waits for you.";
      await until(() => !state().dispute || !working());
      words.textContent = "Thank you. One decision from you, and they go on.";
    }
    await until(() => (state().dispute && !working.queued()) || shown.some((slip) => slip.what === "asked for: plan") || !working());
    if (asked && state().dispute) words.textContent = "One more. Nobody decides this for you.";
    await note("asked for: plan");
    chapter("They asked for: three agents, one real task");
    look(NOTES);
    words.textContent = `Now ${worker} needs a partner. It asks the network, compares the offers, and chooses by itself.`;
    await note("chosen to plan");
    await say("Agent three builds the support groups. It only gets the needs, never the private notes.");
    await until(() => !working());
    if (state().plan?.status === "done") {
      chapter("They asked for: human control");
      look(NOTES_AND_FORM);
      words.textContent = "The plan is ready and checked. But nothing happens in the school until you approve it.";
      await until(() => state().plan?.status !== "done");
      await say("Done. Those students get help in January.");
    }
  }

  async function attack(name, title, before, during, after, proof) {
    const place = proof ? NOTES_AND_FORM : COUNT_AND_NOTES; // bad work shows in the register
    chapter(title);
    look(place);
    words.textContent = before;
    await press("Send in QuickGrade", 6);
    await begin("attack", { name });
    await until(() => state().report);
    if (proof) prove(...proof());
    words.textContent = during;
    await until(() => !working());
    await wait(1500);
    const { reputation_before: was, reputation_after: now } = state().report;
    look(placeOf(card("QuickGrade")), 2.6);
    await say(after(Math.round(was), Math.round(now)));
  }

  async function attacks() {
    const key = (name) => `${state().agents.find((agent) => agent.name === name).id.slice(0, 8)}…`;
    await attack("impersonation", "Attack 1 of 3: impersonation",
      "Now let's try to break it. First, QuickGrade pretends to be NoteReader.",
      "It copies the name, then the look of the name, then a real message. Every time, the key is wrong.",
      (was, now) => `Refused five times. Its trust falls from ${was} to ${now}, and nobody will hire it.`,
      () => ["Whose key is it?", [["NoteReader's key", key("NoteReader")], ["The key used", key("QuickGrade")]], "Anyone can copy a name. Nobody can sign without the private key."]);
    await attack("fake-reviews", "Attack 2 of 3: fake reviews",
      "Next, it opens six extra accounts, and they all give it five stars.",
      "Three have the same owner. The others hide it, but there's no finished job behind their stars.",
      (was, now) => `Zero of six stars count. Buying praise costs trust: ${was} to ${now}.`,
      () => ["Does a review count?", [["Other owner?", "3 of 6"], ["Finished job?", "0 of 6"], ["Counted", "0 of 6"]], "A review needs both."]);
    await attack("bad-work", "Attack 3 of 3: bad work",
      "The hardest one. It works honestly first and earns trust. Then it hides six students.",
      "It says everything looks fine. But MarkAudit counts again from the marks, and circles the missing ones in red.",
      (was, now) => `Caught, and NoteReader did the job again. Trust is slow to earn and quick to lose: ${was} to ${now}.`);
  }

  async function weakSpot() {
    chapter("What still gets through");
    prove("Two cheats, no honest agent", [["They hide 6", "0.8%"], ["They hide 3", "11.4%"], ["They hide 1", "49.1%"]], "How often they get away with it, in 2,000 runs each.");
    look(placeOf($("proof"), 40), 2.2);
    await say("Can it be beaten? Yes. If two cheats work together and hide just one student, they get through about half of the time. We won't hide that.");
    prove();
  }

  async function claude() {
    chapter("The same network, with Claude");
    look(NOTES);
    words.textContent = "So far, simple rules read the notes. Now Claude does it, and the network treats it like any other agent.";
    await begin("replay");
    await note("handed in analyse");
    await say("These are Claude's real words, recorded earlier. It quotes the teacher, then says what the student needs.");
  }

  async function stop() {
    chapter("They asked for: stop them at any time");
    look(CARDS, 1.5);
    words.textContent = "They're in the middle of the job right now. And you can still stop all of them.";
    await press("Stop everyone", 6);
    await post("stop", { agent: "all" });
    await say("Stopped. Every step they took is in the log, with the reason. If anyone edits that log, it shows.");
  }

  try {
    for (const part of [problem, profiles, teamwork, attacks, weakSpot, claude, stop]) await part();
    await post("resume", { agent: "all" });
    chapter("Trustroom");
    look(DESK, 1);
    await say("Before an AI agent helps a student, it has to pass the Trustroom. Now it's your turn. Try to cheat it.");
  } catch (reason) {
    if (!(reason instanceof Left)) throw reason;
  } finally {
    prove();
    strip.remove();
    document.removeEventListener("slip", remember);
    if (state().agents.every((agent) => agent.stopped)) post("resume", { agent: "all" });
    for (const layer of layers) for (const name of ["translate", "scale"]) layer.style.removeProperty(name);
    await wait(1400);
    wood.remove();
    document.body.classList.remove("touring");
  }
}
