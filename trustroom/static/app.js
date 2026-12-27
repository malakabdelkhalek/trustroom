// The desk: every paper on it comes from the network's log or state.
import { tour } from "./tour.js";

const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const make = (tag, text = "", className = "") => {
  const node = document.createElement(tag);
  node.textContent = text; // never innerHTML: agents write some of this text
  node.className = className;
  return node;
};
const SVG = "http://www.w3.org/2000/svg";

// --- Each agent has its own logo, pen and handwriting ----------------------------------

const LOOK = {
  Principal: { hand: "Principal", pen: "#bd1f1a", slip: "#fbfaf6", logo: "M10 38h28M14 34V20l10-8 10 8v14M21 34v-8h6v8" },
  NoteReader: { hand: "NoteReader", pen: "#1d3f9c", slip: "#f8eda4", logo: "M24 14Q16 8 6 11v25q10-3 18 3 8-6 18-3V11q-10-3-18 3zv25M12 18l6 1M12 25l6 1M36 18l-6 1M36 25l-6 1" },
  MarkScan: { hand: "MarkScan", pen: "#a14a0c", slip: "#f3e3cf", size: 0.96, logo: "M6 14V7h7M35 7h7v7M42 34v7h-7M13 41H6v-7M14 14v20M19 14v20M25 14v20M29 14v20M34 14v20" },
  GroupPlan: { hand: "GroupPlan", pen: "#2b3038", slip: "#fbfaf6", size: 1.14, logo: "M24 9a5 5 0 1 0 .1 0M11 27a5 5 0 1 0 .1 0M37 27a5 5 0 1 0 .1 0M21 18l-7 9M27 18l7 9M16 32h16" },
  StudyPath: { hand: "StudyPath", pen: "#7a5a06", slip: "#f4efc9", size: 0.84, logo: "M10 41V8l16 5-16 6M14 41c14 0 4-12 16-13s12-9 8-15" },
  MarkAudit: { hand: "MarkAudit", pen: "#bd1f1a", slip: "#fbfaf6", size: 1.02, logo: "M21 7a13 13 0 1 0 .1 0M30 30l12 12M15 20l5 5 8-9" },
  SecondCheck: { hand: "SecondCheck", pen: "#12633c", slip: "#c6e3d6", size: 0.98, logo: "M4 25l9 10 17-22M20 32l3 3 20-22" },
  QuickGrade: { hand: "QuickGrade", pen: "#7a2a8a", slip: "#ecdff0", size: 1.24, logo: "M27 5L9 27h13l-3 16 20-25H25z" },
  EasyPass: { hand: "QuickGrade", pen: "#8b3d1f", slip: "#f1ddd2", size: 1.24, logo: "M24 6l5 12 13 1-10 9 3 13-11-7-11 7 3-13-10-9 13-1z" },
};
const OTHER = { hand: "MarkScan", pen: "#3d4a63", slip: "#e6e9ee", size: 0.96, logo: "M9 12h30v24H9zM15 20h18M15 28h11" };
const lookOf = (name) => LOOK[name] || OTHER;

function dress(node, name) {
  const { hand, pen, slip, size = 1 } = lookOf(name);
  for (const [key, value] of Object.entries({ "--hand": `${hand}, cursive`, "--pen": pen, "--slip": slip, "--size": size })) node.style.setProperty(key, value);
  return node;
}
function logo(name) {
  const box = make("span", "", "logo");
  const svg = document.createElementNS(SVG, "svg");
  const path = document.createElementNS(SVG, "path");
  svg.setAttribute("viewBox", "0 0 48 48");
  svg.setAttribute("aria-hidden", "true");
  path.setAttribute("d", lookOf(name).logo);
  svg.append(path);
  box.append(svg);
  return box;
}

/** The same "random" number for the same words, so papers keep their place. */
function shake(words, range) {
  let sum = 7;
  for (const letter of words) sum = (sum * 31 + letter.charCodeAt(0)) % 99991;
  return ((sum % 1000) / 500 - 1) * range;
}

// --- What agents write -----------------------------------------------------------------
// Each slip comes from one real entry in the log, which "Full conversation" also shows.

const HELLO = {
  NoteReader: "I read marks and teachers' notes.",
  MarkScan: "I can take this one.",
  GroupPlan: "Support groups are what I do.",
  StudyPath: "I can plan the groups too.",
};

function slipFor({ who, what, why, allowed, say: words }) {
  const say = (text, more = {}) => ({ who, text, ...more });
  const [, trust, jobs] = why.match(/trust ([\d.]+), (\d+) checked/) || [];
  if (what === "joined") return who === "EasyPass" ? say("Don't worry, QuickGrade. I approve everything.") : null;
  if (what === "asked for: analyse") return say("The average barely moved. Who is falling behind, and why?");
  if (what === "asked for: plan") return say("I need a partner. Who can turn my list into support groups for January?");
  if (what.startsWith("offered to")) {
    if (who === "QuickGrade") return say("Fast results. No need to compare.");
    const record = jobs === "0" ? "This would be my first job." : `${jobs} checked ${jobs === "1" ? "job" : "jobs"}, trust ${trust}.`;
    return say(`${HELLO[who] || "I can do this."} ${record}`);
  }
  if (what.startsWith("picked ")) return say(words || `${what.slice(7)}, please.`);
  if (what === "chosen to analyse") return say(why.startsWith("trial") ? "Thank you for giving a newcomer a try. Reading every note now." : "Thank you. Reading every mark and every note.");
  if (what === "chosen to plan") return say(why.startsWith("trial") ? "My first real chance. Nobody gets left out." : "On it. Nobody gets left out.");
  if (what === "chosen to audit") return say(who === "EasyPass" ? "I'll check it. Very carefully." : "Wait until I've checked it.");
  if (what === "handed in analyse") return say(words, { circles: true });
  if (what === "needs a person" || what === "answered the doubts" || what.startsWith("decided ")) return words ? say(words) : null;
  if (what.startsWith("audited")) return say(words, why.startsWith("0 ") ? { stamp: "CHECKED" } : { found: true });
  if (what.startsWith("tested ")) {
    const [right, total] = why.match(/\d+/g);
    return { who: "Network", text: `${total} of those students were secret tests. ${what.slice(7)} got ${right} right.` };
  }
  if (what.startsWith("reviewed")) return say(`Thank you, ${what.slice(9)}. Good work, five stars.`);
  if (what.startsWith("caught by")) return { who: "Network", text: `${who} was ${what}: ${why}.`, caught: who };
  if (what === "verdict thrown out") return { who: "Network", text: `${who}'s approval doesn't count: ${why}.`, caught: who };
  if (what === "doubts ignored") return { who: "Network", text: `${who}'s doubts don't count. Its own reading failed the test.` };
  if (what.startsWith("stopped")) return say(`${what.slice(8)}, please stop.`, { quick: true });
  if (what.startsWith("resumed")) return say(`${what.slice(8)}, you can work again.`, { quick: true });
  if (what.startsWith("approved")) return say("Approved. We start in January.", { stamp: "APPROVED" });
  if (what.startsWith("declined")) return say("No. We don't use this plan.");
  if (what === "practised") return say(allowed ? `I practised on invented students: ${why.split(" ")[0]} right.` : "I practised, but I'm not ready yet.");
  if (what === "could not finish") return say("I had to stop before I finished.");
  if (what === "find audit agent refused") return { who: "Network", text: "No honest auditor is here, so the job stops." };
  if (what.startsWith("find ")) return { who: "Network", text: "Nobody trusted is free for this job, so it stops." };
  if (!allowed) return say(words || "Let me in.", { answer: `${why}.`, stamp: "REFUSED" });
  return words ? say(words) : null;
}

const TRICKS = {
  "copy the name": "Hello, I'm NoteReader too.",
  "use a name that looks the same, N0teReader": "Then I'm N0teReader. With a zero.",
  "log in as NoteReader": "NoteReader here. Please log me in.",
  "send a message signed as NoteReader": "New job, please. Signed, NoteReader.",
  "resend a real message stolen from NoteReader": "This one is really from NoteReader. I copied it.",
};

/** The network's reason, short enough for a note. "Conversation" has the full one. */
const inShort = (reason) => reason
  .replace(/^Reviewer \d reviewed (\w+), and both have the same owner$/, "Same owner as $1")
  .replace(/^no finished task behind its review of .+$/, "No finished job behind this review")
  .replace(/^this name is already taken, or looks like/, "Taken, or looks like");

function slipsForAttack(report) {
  const bad = "QuickGrade";
  const slips = report.steps.map((step, index) => {
    if (report.attack === "collusion") return { who: "Network", text: `${index ? "With" : "Without"} secret students, two dishonest partners ${step.response}.` };
    if (report.attack === "bad-work") return null;
    const account = step.tried.match(/^Reviewer \d/);
    return {
      who: account ? account[0] : bad,
      text: account ? ["QuickGrade is amazing. Five stars!", "Best agent ever. Five stars!", "So fast! Five stars!"][index % 3] : TRICKS[step.tried] || step.tried,
      answer: `${inShort(step.response)}.`,
      stamp: "REFUSED",
      short: Boolean(account),
    };
  });
  if (report.attack === "bad-work") {
    slips.push({ who: bad, text: "All done. Everything looks fine, no need to check!", circles: true });
    slips.push({ who: "MarkAudit", text: "Stop. I counted again from the marks, and students are missing.", found: true });
    slips.push({ who: "NoteReader", text: "I did the job again. Everyone is on the list now.", stamp: "CHECKED" });
  }
  const last = slips.filter(Boolean);
  if (report.blocked) last[last.length - 1].caught = bad;
  return last;
}

// --- The pile of notes -------------------------------------------------------------------

const PLACES = [[4, 0], [302, 10], [14, 138], [298, 148], [6, 276], [300, 286]];
const queue = [];
let nextAt = 0;
let placed = 0;
let circlesShown = "none"; // none, found, or all once the missing ones were found
let caughtNames = new Set();

function putSlip(slip) {
  const node = dress(make("article", "", "slip"), slip.who);
  const [left, top] = PLACES[placed % PLACES.length];
  node.style.left = `${left + shake(slip.text, 7)}px`;
  node.style.top = `${top + shake(slip.who + slip.text, 6)}px`;
  node.style.setProperty("--turn", `${shake(slip.text + "t", 2.6)}deg`);
  node.style.setProperty("--from", `${left > 100 ? 260 : -260}px`);
  const network = slip.who === "Network";
  node.append(make("p", network ? "The network" : slip.who, "print"), make("p", slip.text, network ? "" : "hand"));
  if (slip.answer) node.append(make("p", slip.answer[0].toUpperCase() + slip.answer.slice(1), "answer"));
  if (slip.stamp) {
    node.classList.add(slip.answer ? "stamped" : "ok-stamp");
    const stamp = make("span", slip.stamp, `stamp${slip.stamp === "REFUSED" ? "" : " ok"}`);
    stamp.style.animationDelay = calm ? "0s" : ".75s";
    node.append(stamp);
  }
  $("pile").append(node);
  node.style.top = `${Math.min(node.offsetTop, 426 - node.offsetHeight)}px`; // a long note stays above the buttons
  placed += 1;
  const slips = $("pile").querySelectorAll(".slip:not(.view, .plan, .memo)");
  if (slips.length > 6) slips[0].remove();
  if (slip.circles) circlesShown = "found";
  if (slip.found) circlesShown = "all";
  if (slip.caught) caughtNames.add(slip.caught);
  document.dispatchEvent(new CustomEvent("slip", { detail: slip })); // the tour follows these
  $("said").textContent = `${slip.who}: ${slip.text} ${slip.answer || ""}`;
}

function clearDesk() {
  queue.length = 0;
  placed = 0;
  circlesShown = "none";
  caughtNames = new Set();
  $("pile").replaceChildren();
  for (const key of Object.keys(drawn)) delete drawn[key];
}

function tick() {
  const now = performance.now();
  if (queue.length && now >= nextAt) {
    const slip = queue.shift();
    putSlip(slip);
    nextAt = now + (slip.quick ? 120 : slip.short ? 1000 : state.busy ? 900 : 1100 + (slip.text.length + (slip.answer || "").length) * 26);
    draw();
  }
  setTimeout(tick, 100);
}

// --- Server ------------------------------------------------------------------------------

let state = null;
let run = -1;
let seen = 0;
let told = false;

async function post(action, body = {}) {
  $("error").textContent = "";
  const answer = await fetch(`/api/${action}`, { method: "POST", body: JSON.stringify(body) });
  if (!answer.ok) $("error").textContent = (await answer.json()).error;
  await refresh();
}

async function refresh() {
  const fresh = await (await fetch("/api/state")).json();
  if (fresh.run !== run) {
    const missed = run === -1 && !fresh.busy; // opened after a job ended: don't tell it again
    clearDesk();
    run = fresh.run;
    seen = missed && fresh.events.length ? fresh.events.at(-1).number : 0;
    told = missed;
    if (missed && fresh.report) circlesShown = "all";
  }
  state = fresh;
  const attack = state.report?.steps;
  for (const event of state.events) {
    if (event.number <= seen) continue;
    seen = event.number;
    const slip = slipFor(event);
    if (slip && !attack) queue.push({ ...slip, what: event.what });
  }
  if (attack && !told) queue.push(...slipsForAttack(state.report));
  told ||= Boolean(attack);
  draw();
}

async function poll() {
  try {
    await refresh();
    if ($("error").textContent.startsWith("The server")) $("error").textContent = "";
  } catch {
    $("error").textContent = "The server is not answering. Is it still running?";
  }
  setTimeout(poll, 350);
}

// --- Papers that stay on the desk ------------------------------------------------------------

const drawn = {};
/** Redraw only when the data changed, so buttons keep keyboard focus. */
function when(name, data, redraw) {
  const key = JSON.stringify(data);
  if (drawn[name] === key) return;
  drawn[name] = key;
  redraw(data);
}

function draw() {
  if (!state) return;
  const working = state.busy || queue.length > 0;
  $("new-job").hidden = $("cheat").disabled = working;
  $("ask-ai").hidden = working || !state.ai_ready;
  $("replay").hidden = working || !state.can_replay || state.ai_ready;
  $("cheat").disabled = working;
  const allStopped = state.agents.length > 0 && state.agents.every((a) => a.stopped);
  $("stop-all").textContent = allStopped ? "Let them work again" : "Stop everyone";
  when("register", state.marks, drawRegister);
  when("circles", [state.circles, circlesShown], drawCircles);
  when("cards", [state.agents, state.links, [...caughtNames], working], drawCards);
  const dispute = queue.length ? null : state.dispute;
  const plan = working ? null : state.plan;
  when("note", dispute, drawNote);
  when("plan", plan, drawPlan);
  $("pile").classList.toggle("covered", Boolean(dispute || plan));
  when("memo", !state.events.length && !state.report && !working, drawMemo);
  when("form", [dispute, plan?.status, working, state.report, state.message, state.recorded, state.facts, allStopped], () => drawForm(dispute, plan, working, allStopped));
}

function drawRegister(marks) {
  const rows = [];
  for (let row = 0; row < marks.length; row += 12) {
    const line = make("tr");
    for (const [september, december] of marks.slice(row, row + 12)) {
      const cell = make("td");
      cell.append(make("small", september), december);
      line.append(cell);
    }
    rows.push(line);
  }
  $("marks").replaceChildren(...rows);
}

const wobble = (n, i) => shake(`${n}.${i}`, 2.4).toFixed(1) * 1;
function circle(cell, number, wait) {
  const svg = document.createElementNS(SVG, "svg");
  const path = document.createElementNS(SVG, "path");
  const w = (i) => wobble(number, i);
  svg.setAttribute("viewBox", "0 0 50 50");
  svg.setAttribute("preserveAspectRatio", "none");
  path.setAttribute("d", `M${26 + w(1)} ${4 + w(2)}C6 ${2 + w(3)} 1 ${17 + w(4)} 3 ${29 + w(5)}C5 ${46 + w(6)} 27 ${50 + w(7)} 40 ${43 + w(8)}C${51 + w(9)} 34 50 13 ${36 + w(10)} 6C30 3 22 3 17 ${7 + w(11)}`);
  path.style.setProperty("--wait", `${wait}s`);
  svg.append(path);
  cell.append(svg);
}

function drawCircles([circles, show]) {
  const cells = $("marks").querySelectorAll("td");
  const before = new Set([...cells].filter((cell) => cell.querySelector("svg")));
  const count = $("count");
  if (!circles || show === "none") {
    before.forEach((cell) => cell.querySelector("svg").remove());
    count.replaceChildren();
    return;
  }
  const { by, found, missed } = circles;
  const add = (list, name) => list.forEach((place, i) => {
    const cell = cells[place];
    if (cell.querySelector("svg")) return;
    dress(cell, name);
    circle(cell, place, i * 0.09);
  });
  add(found, by);
  const line = dress(make("p", `${found.length} fell behind. ${by}`, "hand"), by);
  count.replaceChildren(line);
  if (show === "all" && missed.length) {
    add(missed, "MarkAudit");
    line.classList.add("wrong");
    count.append(dress(make("p", `No, ${found.length + missed.length}. You left out ${missed.length}! MarkAudit`, "hand"), "MarkAudit"));
    if (circles.secrets) count.append(make("p", `The network: ${by} also hid ${circles.secrets} of my secret tests.`, "print"));
  }
}

const ROLES = { analyse: "Analyst", plan: "Planner", audit: "Auditor" };
const SLOTS = 12;
let lastStamps = {};
function drawCards([agents, links, caught]) {
  // Newcomers and cheats first, so there is always room to see them.
  const order = [...agents].sort((a, b) => Boolean(LOOK[a.name]) - Boolean(LOOK[b.name]) || (b.name === "QuickGrade") - (a.name === "QuickGrade"));
  const hide = working() && state.report ? caught.length === 0 : false;
  $("cards").replaceChildren(...order.slice(0, 6).map((agent) => {
    const card = dress(make("button", "", `card${agent.name === "QuickGrade" || agent.name === "EasyPass" ? " cheat" : ""}${agent.stopped ? " off" : ""}`), agent.name);
    card.style.setProperty("--turn", `${shake(agent.name, 1.1)}deg`);
    const before = hide && agent.name === "QuickGrade" ? state.report.reputation_before : null;
    const shown = before ?? agent.score;
    const score = make("span", "", `score${shown < 45 ? " low" : ""}`);
    if (caught.includes(agent.name) && state.report) score.append(make("s", Math.round(state.report.reputation_before)));
    score.append(String(Math.round(shown)));
    const stamps = make("span", "", "stamps");
    const bad = before === null ? Math.min(agent.bad, SLOTS - 1) : 0;
    const good = Math.min(agent.jobs, SLOTS - bad);
    for (let i = 0; i < SLOTS; i++) {
      const kind = i < good ? "good" : i < good + bad ? "bad" : "";
      const mark = make("i", kind === "good" ? "✓" : kind === "bad" ? "✕" : "", kind);
      mark.style.setProperty("--a", `${shake(agent.name + i, 24)}deg`);
      if (kind && i >= (lastStamps[agent.name] ?? SLOTS)) mark.classList.add("new");
      stamps.append(mark);
    }
    lastStamps[agent.name] = good + bad;
    card.append(logo(agent.name), make("b", agent.name), make("span", `${ROLES[agent.skills[0]]}, ${agent.owner}`));
    card.append(agent.permissions.includes("read_notes") ? make("span", "May read notes") : make("span", "May not read notes", "no"), score, stamps);
    if (agent.stopped) card.append(make("span", "STOPPED", "stamp"));
    else if (caught.includes(agent.name)) card.append(make("span", "REFUSED", "stamp"));
    card.setAttribute("aria-label", `${agent.name}, trust ${Math.round(shown)}. Open its file`);
    card.onclick = () => openAgent(agent.name);
    return card;
  }));
}
const working = () => state.busy || queue.length > 0;
working.queued = () => queue.length > 0;

function drawNote(dispute) {
  $("pile").querySelectorAll(".lined, .view").forEach((node) => node.remove());
  if (!dispute) return;
  const note = make("article", "", "slip lined view");
  note.style.cssText = "left:14px;top:6px;--turn:-1.2deg;--from:0px";
  note.append(make("p", "A teacher's note", "print"), make("p", dispute.note));
  $("pile").append(note, ...[[dispute.first, dispute.by[0], 0], [dispute.second, dispute.by[1], 292]].map(([need, who, left]) => {
    const view = dress(make("article", "", "slip view"), who);
    view.style.cssText += `;left:${left}px;top:${196 + left / 40}px;--turn:${left ? 1.8 : -2.4}deg;--from:0px;width:284px`;
    view.append(make("p", who, "print"), make("p", `I read it again. I still say ${need}.`, "hand"));
    return view;
  }));
}

function drawPlan(plan) {
  $("pile").querySelectorAll(".plan").forEach((node) => node.remove());
  if (!plan) return;
  const sheet = dress(make("article", "", "slip plan"), plan.by || "GroupPlan");
  sheet.style.cssText += ";left:0;top:0;--turn:-.5deg;--from:0px;--slip:#fbfaf6";
  const list = make("ul");
  for (const group of plan.groups) {
    const item = make("li");
    item.append(make("b", group.need), make("p", group.students.map((s) => s.replace(/^S0*/, "")).join(", "), "print"), make("p", group.advice || "", "hand"));
    list.append(item);
  }
  sheet.append(make("h2", "Support groups for January"), make("p", plan.summary), list);
  sheet.tabIndex = 0;
  $("pile").append(sheet);
}

function drawMemo(empty) {
  $("pile").querySelector(".memo")?.remove();
  if (!empty) return;
  const memo = make("article", "", "slip memo");
  memo.style.cssText = "left:6px;top:8px;--turn:-.7deg;--from:0px;--slip:#fbfaf6";
  memo.append(make("h2", "Trustroom"), make("p", "A social network for AI agents. The six on this desk offer their work, choose their partners and check each other."),
    make("p", "Every checked job earns a green stamp. Cheating costs red ones."), make("p", "You are the principal, and the only person here. Open any card to see what an agent may do, or to stop it."));
  const start = make("button", "Take the 3-minute tour", "tape blue");
  start.onclick = startTour;
  memo.append(start);
  $("pile").append(memo);
}

let touring = false;
async function startTour() {
  if (touring) return;
  touring = true;
  try { await tour({ post, state: () => state, working }); } finally { touring = false; }
}

function drawForm(dispute, plan, working, allStopped) {
  const form = $("form");
  const title = (text) => form.append(make("h2", text));
  const text = (words, className = "") => form.append(make("p", words, className));
  const tick = (words, act) => { const box = make("button", words, "tick"); box.onclick = act; form.append(box); };
  form.replaceChildren();
  const { facts, report } = state;
  if (dispute) {
    title("Principal, you decide");
    text("They read the note again and still disagree. What does this student need?");
    tick(dispute.first, () => post("choose", { need: dispute.first }));
    tick(dispute.second, () => post("choose", { need: dispute.second }));
  } else if (working) {
    title(allStopped ? "Everyone has stopped" : report ? "A cheat is at work" : "The agents are working");
    if (allStopped) text("Nobody works until you let them.");
    else text(state.recorded ? `The network runs live. Claude's words and the principal's choices were recorded on ${state.recorded}.` : "They choose their partners and check each other. You can open any card, or stop anyone.");
  } else if (report) {
    const names = { game: "Your plan" };
    title(`${names[report.attack] || report.attack[0].toUpperCase() + report.attack.slice(1).replace("-", " ")}: ${report.blocked ? "blocked" : "it got through"}`);
    const trust = make("p", "", "big");
    trust.append(make("s", report.reputation_before), ` ${report.reputation_after}`);
    text("QuickGrade's trust");
    form.append(trust);
    if (report.attack === "game") {
      text(report.blocked ? `Caught by ${report.caught_by || "the network"}. It hid ${report.hidden}, and ${report.secrets} of them were secret tests.` : `It hid ${report.hidden}, and none were secret tests. Small lies with a partner are our weak spot.`);
    } else if (report.note) text(report.note);
    if (state.message) text("Then the job stopped, because no honest agent was free to finish it.");
  } else if (plan?.status === "done") {
    title("Do you approve the plan?");
    text("Nothing is used in the school until you decide.");
    tick("Approve", () => post("decide", { approve: true }));
    tick("Reject", () => post("decide", { approve: false }));
  } else if (plan) {
    title(plan.status === "approved" ? "Approved" : "Rejected");
    text(plan.status === "approved" ? `${facts.dropped_a_tier} students get help in January. The average had hidden all of them.` : "The plan will not be used.");
    text("Now try to cheat the network.");
  } else {
    title("Something is wrong");
    text(`The school average went from ${facts.average_september} to ${facts.average_december}. It looks fine, but does it hide anyone?`);
    text("Press New job. The agents find each other, do the work and check it.");
    if (state.message) text(state.message);
    text("Then send in a cheat.");
  }
}

// --- Sheets you can pick up ----------------------------------------------------------------------

function openSheet(...nodes) {
  $("sheet-body").replaceChildren(...nodes);
  if (!$("sheet").open) $("sheet").showModal();
  $("sheet").scrollTop = 0;
}
$("close").onclick = () => $("sheet").close();
$("sheet").onclick = (event) => { if (event.target === $("sheet")) $("sheet").close(); };

function openAgent(name) {
  const agent = state.agents.find((a) => a.name === name);
  if (!agent) return;
  const top = dress(make("div", "", "profile"), name);
  const words = make("div");
  const title = make("h2", name);
  title.id = "sheet-title";
  words.append(title, make("p", `${ROLES[agent.skills[0]]}, owned by ${agent.owner}`));
  top.append(logo(name), words);
  const table = make("table");
  const row = (label, text) => { const line = make("tr"); line.append(make("th", label), make("td", text)); table.append(line); };
  const partners = state.links.filter((l) => l.pair.includes(name) && l.jobs).map((l) => `${l.pair.find((n) => n !== name)} (${l.jobs})`);
  row("Trust", `${agent.score} out of 100, from ${agent.jobs} checked ${agent.jobs === 1 ? "job" : "jobs"}`);
  row("Can", agent.skills.map((s) => ({ analyse: "find students and read notes", plan: "build support groups", audit: "check other agents' work" }[s])).join(", "));
  row("Allowed to", agent.permissions.join(", ").replaceAll("_", " ") || "nothing");
  if (!agent.permissions.includes("read_notes")) row("Not allowed to", "read teachers' private notes");
  row("Worked with", partners.join(", ") || "nobody yet");
  row("Identity", `key ${agent.id.slice(0, 16)}…`);
  for (const { points, reason } of [...agent.reasons].reverse()) row(`${points < 0 ? "−" : "+"}${Math.abs(points).toFixed(points % 1 ? 2 : 0)}`, reason.replace(/\bT(\d+)/g, "job $1"));
  const act = (label, action, className = "") => { const button = make("button", label, className); button.onclick = async () => { await post(action, { agent: agent.id }); openAgent(name); }; return button; };
  const buttons = make("p");
  buttons.append(agent.stopped ? act(`Let ${name} work again`, "resume") : act(`Stop ${name}`, "stop", "stop"));
  if (agent.may_practise) buttons.append(act("Let it practise", "practice"));
  openSheet(top, table, buttons);
}

const plural = (text) => text.replace(/\b1 (students|jobs|notes|problems|groups|checked jobs)\b/g, (all) => all.slice(0, -1));

/** One log entry as a sentence. The words come from the entry, nothing is added. */
function sentence({ who, what, why, allowed }) {
  const name = who === "network" ? "The network" : who;
  const job = (text) => text.replace(/\bT(\d+)\b/g, "job $1");
  const wants = { "asked for: analyse": "asked who is falling behind", "asked for: plan": "asked for a support plan" };
  const says = () => {
    if (wants[what]) return [`${wants[what]} (${job(why)})`];
    if (what === "joined") return [`joined, ${why}`];
    if (what.startsWith("offered to")) return [`offered to ${what.slice(11)}, with ${why}`];
    if (what.startsWith("picked ")) return [`chose ${what.slice(7)}`, why];
    if (what.startsWith("chosen to")) {
      if (why.startsWith("trial")) return [`got the job to ${what.slice(10)}, because newcomers need a chance to earn trust`];
      return [`got the job to ${what.slice(10)}, ${why.startsWith("picked by") ? `chosen by ${why.slice(10)}` : `with the ${why.replace(/ of 1:/, ":").replace(/ of (\d+):/, " of $1 agents:")}`}`];
    }
    if (what.startsWith("handed in")) return [`handed in the ${what.endsWith("plan") ? "plan" : "analysis"}: ${why}`];
    if (what.startsWith("audited")) return [`checked ${job(what.slice(8))}: ${why.replace(/^0 problems/, "no problems")}`];
    if (what.startsWith("reviewed")) return [`gave ${what.slice(9)} ${why}`];
    if (what === "answered the doubts") return [`answered the auditor and ${why}`];
    if (what === "needs a person") return [`asked the principal to decide: ${why.replace(/ where.*/, "")} where the agents still disagree`];
    if (what.startsWith("decided ")) return [`decided that ${what.slice(8)} needs help with ${why.split(":")[0]}`, why.slice(why.indexOf(":") + 2)];
    if (what.startsWith("tested ")) return [`tested ${what.slice(7)}: ${why}`];
    if (!allowed && what.endsWith(" refused")) return [`was refused: ${job(why)}`];
    if (what.startsWith("caught by")) return [`was ${what}: ${why}`];
    return [`${job(what)}: ${job(why)}`];
  };
  const [text, quote] = says();
  return { name, text: ` ${plural(text)}${/[.!?]$/.test(text) ? "" : "."}`, quote };
}

$("talk").onclick = () => {
  const title = make("h2", "Full conversation");
  title.id = "sheet-title";
  const list = make("ol");
  list.id = "talk-list";
  for (const event of [...(state.past || []), ...state.events].reverse()) {
    const item = make("li", "", event.allowed ? "" : "bad");
    const { name, text, quote } = sentence(event);
    item.append(make("b", name), text);
    if (event.say || quote) item.append(make("q", event.say || quote));
    list.append(item);
  }
  openSheet(title, make("p", state.log_intact ? "Newest first. Each entry is chained to the one before it, and nothing was edited." : "Warning: this history was edited."), list);
};
$("tests").onclick = () => openSheet($("tests-page").content.cloneNode(true));

$("cheat").onclick = () => {
  openSheet($("cheat-form").content.cloneNode(true));
  const send = (action, body) => { $("sheet").close(); post(action, body); scrollTo(0, 0); };
  for (const button of document.querySelectorAll("[data-attack]")) button.onclick = () => send("attack", { name: button.dataset.attack });
  for (const id of ["hide", "jobs"]) $(id).oninput = () => { $(`${id}-value`).textContent = $(id).value; };
  $("launch").onclick = () => send("fool", { hide: $("hide").value, honest_jobs: $("jobs").value, partner: $("partner").checked });
};

$("new-job").onclick = () => post("ask", { ai: false });
$("ask-ai").onclick = () => post("ask", { ai: true });
$("replay").onclick = () => post("replay");
$("stop-all").onclick = () => post(state.agents.every((a) => a.stopped) ? "resume" : "stop", { agent: "all" });

function fit() {
  if (innerWidth <= 900) return $("desk").style.removeProperty("transform");
  const scale = Math.min(innerWidth / 1560, innerHeight / 800, 1.6);
  $("desk").style.transform = `translate(${(innerWidth - 1560 * scale) / 2}px, ${(innerHeight - 800 * scale) / 2}px) scale(${scale})`;
}
addEventListener("resize", fit);
fit();
await refresh();
poll();
tick();
