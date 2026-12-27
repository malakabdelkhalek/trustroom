// Connects the page to the network: scroll, conversation, buttons.
import { createScene } from "./scene.js";

const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const make = (tag, text = "", className = "") => {
  const node = document.createElement(tag);
  node.textContent = text; // never innerHTML: agents write some of this text
  node.className = className;
  return node;
};

let scene = null;
try {
  scene = await createScene($("scene"), calm);
} catch {
  $("error").textContent = "The pictures did not load. The buttons and results below still work.";
}

// --- What agents say ---------------------------------------------------------
// Each line comes from a real entry in the network's log. The entry itself is in
// the full history at the bottom of the page.

const NAMES = { Principal: "#7a4b8c", Nour: "#2459b3", Sami: "#a85a12", Karim: "#1d7458", Yasmine: "#7d6410", Idris: "#4a5170", Lina: "#2c4680", Mallory: "#b3262b", Trudy: "#8b3d1f" };
const count = (text) => (text.match(/\d+/) || [""])[0];

function lineFor({ who, what, why, allowed, say: words }) {
  const say = (text, bad = !allowed) => ({ who, text, bad });
  const think = (text) => ({ who, text, thinking: true });
  const network = (text, bad = false, more = {}) => ({ who: "network", text, bad, ...more });
  const [, trust, jobs] = why.match(/trust ([\d.]+), (\d+) checked/) || [];
  const liar = who === "Mallory" || who === "Trudy";

  if (what === "joined") return who === "Trudy" ? say("Don't worry, Mallory. I'll approve whatever you write.", true) : null;
  if (what === "asked for: analyse") return say("Aslema! The average looks fine, so why am I worried? Who is falling behind?");
  if (what === "asked for: plan") return say("Now I need a partner. Who can turn my list into support groups for January?");
  if (what.startsWith("offered to")) {
    if (who === "Mallory") return say(`Pick me! ${jobs === "0" ? "Trust me, I'm new." : `Look: trust ${trust}. You can relax.`}`, true);
    if (Number(jobs) < 2) return say(jobs === "0" ? "Hello! It's my first day here. Will you give me a chance?" : "I'm new here. Only 1 checked job, but give me a chance!");
    return say({
      Nour: `I'd love to. ${jobs} checked jobs, trust ${trust}.`,
      Sami: `Or me! ${jobs} checked jobs, trust ${trust}.`,
      Karim: `Groups are my thing. ${jobs} checked jobs, trust ${trust}.`,
      Yasmine: `I can do it too. ${jobs} checked jobs, trust ${trust}.`,
    }[who] || `I can do it. ${jobs} checked jobs, trust ${trust}.`);
  }
  if (what.startsWith("picked ")) return say(words || `${what.slice(7)}, please.`);
  if (what === "chosen to analyse") {
    if (who === "Mallory") return think("You won't regret this.");
    return think(why.startsWith("trial") ? "My turn? Thank you! I'll read every single note." : "Thank you. I'll read every mark and every teacher's note.");
  }
  if (what === "chosen to plan") return think(why.startsWith("trial") ? "A first chance! I won't waste it." : "On it. Nobody gets left out.");
  if (what === "chosen to audit") return think(who === "Trudy" ? "I'll check it. Very, very carefully." : "Wait. Nobody uses that until I've checked it.");
  if (what === "needs a person") return network(`They still disagree about ${count(why) === "1" ? "1 student" : `${count(why)} students`}. Principal, that's your call.`);
  if (what.startsWith("decided ")) return say(`For ${what.slice(8)}, I say ${why.split(":")[0]}.`);
  if (what === "practised") return say(allowed ? `I practised on invented students: ${why.split(" ")[0]} right. I'm ready to try again.` : "I practised, but I'm not ready yet.");
  if (what === "doubts ignored") return network(`${who}'s doubts don't count: its own reading failed my test.`, true);
  if (words) return say(words, liar || /^Stop\./.test(words));
  if (what.startsWith("tested ")) {
    const [right, total] = why.match(/\d+/g);
    return network(`Surprise! ${total} of those students were my secret tests. ${what.slice(7)} got ${right} of them right.`);
  }
  if (what.startsWith("reviewed")) return say(`Thank you, ${what.slice(9)}. Five stars, and you earned them.`);
  if (what.startsWith("caught by")) return network(`${who}, stop! You were ${what}: ${why}.`, true, { caught: who });
  if (what === "verdict thrown out") return network(`${who}, your check doesn't count: ${why}.`, true);
  if (what.startsWith("stopped")) return say(`${what.slice(8)}, stop right there.`);
  if (what.startsWith("resumed")) return say(`${what.slice(8)}, you can carry on.`);
  if (what.startsWith("approved")) return say("Approved. Thank you, all of you. Let's turn the lights back on.");
  if (what.startsWith("declined")) return say("No. I'm not using this plan.");
  if (what === "could not finish") return { who, text: "I had to stop before I finished.", bad: true };
  if (what === "find audit agent refused") return network("No honest Auditor is here to check the new analysis, so the job stops.", true);
  if (what.startsWith("find ")) return network("Nobody trusted is free for this job, so it stops.", true);
  if (!allowed) return network(`Refused: ${why}.`, true);
  return null;
}

const ATTACK_LINES = {
  "copy the name": "Hi! I'm called Nour too. Funny, right?",
  "log in as Nour": "It's me, Nour. Let me in.",
  "send a message signed as Nour": "Here's a message. Signed, Nour.",
  "resend a real message stolen from Nour": "Fine. This one really is from Nour. I stole it.",
};

function linesForAttack(report) {
  const lines = [];
  report.steps.forEach((step, index) => {
    const fan = step.tried.match(/^Fan \d/);
    if (report.attack === "fake-reviews" && ![0, 3].includes(index)) return; // same idea, said once
    if (report.attack === "collusion") {
      lines.push({ who: "network", text: `${index ? "With" : "Without"} secret students, two partners ${step.response}.`, bad: index === 0 });
      return;
    }
    const bragging = report.attack === "bad-work" ? "Everyone's fine! Well, except six I didn't mention." : ATTACK_LINES[step.tried];
    const praise = index ? "Mallory? Never met her. Five stars!" : "Mallory is the best agent ever. Five stars!";
    lines.push({ who: fan ? fan[0] : "Mallory", text: fan ? praise : bragging, bad: true });
    lines.push({ who: "network", text: `Refused. ${step.response[0].toUpperCase()}${step.response.slice(1)}.`, bad: true });
  });
  if (report.blocked) lines[lines.length - 1].caught = "Mallory";
  return lines;
}

// --- Conversation ------------------------------------------------------------

const queue = [];
let bubbles = []; // newest last, at most two on screen
let nextLineAt = 0;

function showLine(line) {
  bubbles = bubbles.filter((b) => {
    const keep = b === bubbles[bubbles.length - 1] && b.line.who !== line.who && !b.line.thinking;
    if (!keep) b.node.remove();
    return keep;
  });
  bubbles.forEach((b) => b.node.classList.add("old"));
  const node = make("div", "", `bubble${line.bad ? " bad" : ""}${line.who === "network" ? " network" : ""}`);
  const inner = make("div");
  inner.style.setProperty("--who", NAMES[line.who] || "");
  inner.append(make("b", line.who === "network" ? "The school bell" : line.who), document.createTextNode(line.text));
  if (line.thinking) {
    const dots = make("div", "", "dots");
    dots.append(make("i"), make("i"), make("i"));
    inner.append(dots);
  }
  node.append(inner);
  $("bubbles").append(node);
  bubbles.push({ line, node, inner });
  $("said").textContent = `${line.who === "network" ? "The network" : line.who}: ${line.text}`;
  scene?.speak(line.who, 0.7 + line.text.length * 0.036);
  scene?.setReading(Boolean(line.thinking && line.who === "Analyst"));
  if (line.caught) scene?.setCaught(line.caught);
}

function clearTalk() {
  queue.length = 0;
  bubbles.forEach((b) => b.node.remove());
  bubbles = [];
  scene?.speak(null, 0);
  scene?.setReading(false);
  scene?.setCaught(null);
}

function talk(now) {
  if (!queue.length || now < nextLineAt) return;
  const line = queue.shift();
  showLine(line);
  nextLineAt = now + (state.busy ? 900 : 900 + line.text.length * 32);
}

function placeBubbles() {
  const width = innerWidth;
  // On a laptop, stay clear of the game panel on the left.
  const panel = document.querySelector(".panel").getBoundingClientRect();
  const edge = width > 760 && panel.top < innerHeight * 0.6 ? panel.right + 12 : 12;
  let above = null;
  for (const { line, node, inner } of [...bubbles].reverse()) {
    const spot = scene?.place(line.who, 1);
    node.hidden = !spot || !spot.seen;
    if (node.hidden) continue;
    const box = node.getBoundingClientRect();
    const x = Math.min(width - box.width - 12, Math.max(edge, spot.x - box.width / 2));
    let y = Math.max(76, spot.y - box.height - 16);
    // Two speakers close together: lift the older bubble above the new one.
    if (above && x < above.x + above.width && x + box.width > above.x && y + box.height > above.y - 14 && y < above.y + above.height) {
      y = above.y - box.height - 20;
      if (y < 66) { node.hidden = true; continue; }
    }
    node.style.transform = `translate(${x}px, ${y}px)`;
    inner.style.setProperty("--tail", `${Math.min(box.width - 26, Math.max(26, spot.x - x))}px`);
    above = { x, y, width: box.width, height: box.height };
  }
}

// --- Name plates and profile cards ---------------------------------------------

const plates = new Map();
function drawPlates(agents) {
  const names = new Set(agents.map((a) => a.name));
  for (const [name, plate] of plates) if (!names.has(name)) { plate.node.remove(); plates.delete(name); }
  for (const agent of agents) {
    if (!plates.has(agent.name)) {
      const node = make("button", "", "plate");
      const score = make("b");
      node.append(make("span", agent.name), score);
      node.onclick = () => openCard(agent.name);
      $("plates").append(node);
      plates.set(agent.name, { node, score });
    }
    const { node, score } = plates.get(agent.name);
    score.textContent = agent.stopped ? "stopped" : Math.round(agent.score);
    node.setAttribute("aria-label", `${agent.name}, trust ${Math.round(agent.score)}. Open profile`);
    node.classList.toggle("low", agent.score < 45 || agent.stopped);
  }
}

const ROLES = { analyse: "Analyst", plan: "Planner", audit: "Auditor" };
let openName = "";
function openCard(name) {
  openName = name;
  drawCard(true);
  if (!$("card").open) $("card").showModal();
}

function drawCard(force) {
  const agent = state.agents.find((a) => a.name === openName);
  if (!agent) { if ($("card").open) $("card").close(); return; }
  const key = JSON.stringify(agent);
  if (!force && drawn.card === key) return;
  drawn.card = key;
  const title = make("h2", agent.name);
  title.id = "card-name";
  const facts = make("dl");
  const fact = (term, text) => { facts.append(make("dt", term), make("dd", text)); };
  const partners = state.links.filter((l) => l.pair.includes(agent.name) && l.jobs)
    .map((l) => `${l.pair.find((n) => n !== agent.name)} (${l.jobs})`);
  fact("Can", agent.skills.map((s) => ({ analyse: "find students and read notes", plan: "build support groups", audit: "check other agents' work" }[s])).join(", "));
  fact("Allowed to", agent.permissions.join(", ").replaceAll("_", " ") || "nothing");
  if (!agent.permissions.includes("read_notes")) fact("Not allowed to", "read teachers' private notes");
  fact("Owner", agent.owner);
  fact("Identity", `key ${agent.id.slice(0, 12)}…`);
  fact("Worked with", partners.join(", ") || "nobody yet");
  const why = make("ul");
  why.append(...[...agent.reasons].reverse().map((r) => {
    const row = make("li", ` ${r.reason.replace(/\bT(\d+)/g, "job $1")}`, r.points < 0 ? "minus" : "");
    row.prepend(make("b", `${r.points < 0 ? "−" : "+"}${Math.abs(r.points).toFixed(r.points % 1 ? 2 : 0)}`));
    return row;
  }));
  const stop = make("button", agent.stopped ? `Let ${agent.name} work again` : `Stop ${agent.name}`, agent.stopped ? "main" : "danger");
  stop.onclick = () => post(agent.stopped ? "resume" : "stop", { agent: agent.id });
  const close = make("button", "Close");
  close.onclick = () => $("card").close();
  const row = make("div", "", "row");
  if (agent.may_practise) {
    const practise = make("button", "Let it practise", "main");
    practise.onclick = () => post("practice", { agent: agent.id });
    row.append(practise);
  }
  row.append(stop, close);
  const score = make("p", "", "score");
  score.append(make("strong", agent.score), ` trust, from ${agent.jobs} checked ${agent.jobs === 1 ? "job" : "jobs"}`);
  $("card").replaceChildren(make("p", ROLES[agent.skills[0]] || "Agent", "role"), title, score, facts, ...(agent.reasons.length ? [make("h3", "Latest changes"), why] : []), row);
}

$("card").onclick = (event) => { if (event.target === $("card")) $("card").close(); };
document.addEventListener("click", (event) => {
  if (!onStage || event.target.closest("button, a, input, label, dialog, .panel, .dock, .paper")) return;
  const name = scene?.personAt(event.clientX, event.clientY);
  if (name && name !== "Principal") openCard(name);
});
let onStage = false;

function placePlates(visible) {
  const taken = [];
  for (const [name, { node }] of plates) {
    const spot = scene?.place(name, -0.03);
    node.hidden = !visible || !spot || !spot.seen;
    if (node.hidden) continue;
    const { offsetWidth: width, offsetHeight: height } = node;
    const left = Math.min(innerWidth - width - 6, Math.max(6, spot.x - width / 2));
    let top = spot.y;
    while (taken.some((t) => left < t.right + 4 && left + width + 4 > t.left && Math.abs(top - t.top) < height)) top += 6;
    taken.push({ left, right: left + width, top });
    node.style.transform = `translate(${left}px, ${top}px)`;
  }
}

// --- Server ------------------------------------------------------------------

let state = { busy: false, class: [], agents: [], events: [] };
let run = -1;
let seen = 0;
let toldReport = false;
let relit = false;

async function post(action, body = {}) {
  $("error").textContent = "";
  const answer = await fetch(`/api/${action}`, { method: "POST", body: JSON.stringify(body) });
  if (!answer.ok) $("error").textContent = (await answer.json()).error;
  await refresh();
  return answer.ok;
}

async function refresh() {
  const fresh = await (await fetch("/api/state")).json();
  if (fresh.run !== run) {
    run = fresh.run;
    seen = 0;
    toldReport = relit = false;
    clearTalk();
  }
  state = fresh;
  const known = state.report && state.report.steps;
  for (const event of state.events) {
    if (event.number <= seen) continue;
    seen = event.number;
    const line = lineFor(event);
    if (line && !known) queue.push(line);
  }
  if (known && !toldReport) queue.push(...linesForAttack(state.report));
  toldReport ||= Boolean(known);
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

// --- Everything that is not 3D ---------------------------------------------------

const drawn = {};
/** Redraw only when the data changed, so buttons keep keyboard focus. */
function when(name, data, redraw) {
  const key = JSON.stringify(data);
  if (drawn[name] === key) return;
  drawn[name] = key;
  redraw(data);
}

function draw() {
  const { facts, plan, busy } = state;
  const talking = busy || queue.length > 0;
  $("average").textContent = `The school average went from ${facts.average_september} to ${facts.average_december}. The principal could go home now.`;
  $("dropped").textContent = `${facts.dropped_a_tier} of ${facts.students} students fell behind since September. The average hid every one of them.`;
  $("ask-ai").hidden = !state.ai_ready;
  for (const button of document.querySelectorAll("#ask, #ask-ai, #launch, [data-attack]")) button.disabled = talking;

  const waiting = plan?.status === "done" && !talking;
  const dispute = queue.length ? null : state.dispute;
  $("decide").hidden = !waiting;
  $("live-buttons").hidden = waiting || Boolean(dispute);
  $("choose").hidden = !dispute;
  when("dispute", dispute, drawDispute);
  $("live-text").textContent = dispute ? `“${dispute.note}” What does this student need?` : waiting ? "The plan is ready. Nothing happens until you decide."
    : talking ? "Click an agent to see its profile, or to stop it."
    : plan?.status === "approved" ? "The lights are back on. Ask again any time."
    : state.message || "Who is falling behind, and what help do they need?";
  if (plan?.status === "approved" && !relit) { relit = true; scene?.celebrate(); }

  drawPlates(state.agents);
  if ($("card").open) drawCard();
  scene?.setLinks(state.links);
  const allStopped = state.agents.length > 0 && state.agents.every((a) => a.stopped);
  $("stop-all").textContent = allStopped ? "Let them work again" : "Stop everyone";
  scene?.setPeople([{ name: "Principal", score: 80 }, ...state.agents]);
  when("report", [state.report, state.message, talking], drawReport);
  when("plan", talking ? null : plan, drawPlan);
  when("profiles", state.agents, drawProfiles);
  when("history", [state.events, state.log_intact], drawHistory);
}

function drawDispute(dispute) {
  if (!dispute) return;
  const option = (need, who) => {
    const button = make("button", `${need[0].toUpperCase()}${need.slice(1)}, like ${who}`);
    button.onclick = () => post("choose", { need });
    return button;
  };
  $("choose").replaceChildren(option(dispute.first, dispute.by[0]), option(dispute.second, dispute.by[1]));
}

function drawReport([report, message, talking]) {
  const box = $("report");
  box.hidden = talking || !report;
  if (box.hidden) return;
  const parts = [];
  if (report.attack === "game") {
    parts.push(make("h3", report.blocked ? `Caught by ${report.caught_by || "the network"}` : "You fooled the network"));
    parts.push(make("p", `Students hidden: ${report.hidden}. Secret ones among them: ${report.secrets}.`));
    parts.push(make("p", "On the school: red windows are students she hid. The windows by the clock are the secret students."));
    if (!report.blocked) parts.push(make("p", "Small lies with a partner are our known weak spot. Now try hiding more."));
  } else {
    parts.push(make("h3", `${report.attack.replace("-", " ")}: ${report.blocked ? "blocked" : "got through"}`));
    for (const step of report.steps) parts.push(make("p", `${step.tried}: ${step.response}.`));
    if (report.note) parts.push(make("p", report.note));
  }
  parts.push(make("p", `Mallory's trust: ${report.reputation_before} → ${report.reputation_after}`));
  if (message) parts.push(make("p", `Then the job stopped, because no honest agent was free to finish it.`));
  box.replaceChildren(...parts);
  box.scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
}

function drawPlan(plan) {
  $("plan").hidden = !plan;
  if (!plan) return;
  const cards = make("div", "", "cards");
  for (const group of plan.groups) {
    const card = make("div");
    card.append(make("h3", group.need), make("div", group.students.join(", "), "soft"), make("p", group.advice || ""));
    cards.append(card);
  }
  $("plan").replaceChildren(make("h2", "The plan for January"), make("p", plan.summary), cards);
}

function drawProfiles(agents) {
  $("profiles").replaceChildren(...agents.map((agent) => {
    const row = make("div", "", "profile");
    const who = make("div");
    who.append(make("h3", agent.name), make("span", `Owner: ${agent.owner}`, "soft"));
    const may = agent.permissions.join(", ").replaceAll("_", " ") || "nothing";
    const jobs = `${agent.jobs} checked ${agent.jobs === 1 ? "job" : "jobs"}`;
    const button = make("button", agent.stopped ? "Resume" : "Stop");
    button.setAttribute("aria-label", `${button.textContent} ${agent.name}`);
    button.onclick = () => post(agent.stopped ? "resume" : "stop", { agent: agent.id });
    row.append(who, make("span", `Can ${agent.skills.join(", ")}. May ${may}. ${jobs}.`), make("strong", agent.score), button);
    return row;
  }));
}

function drawHistory([events, intact]) {
  $("intact").textContent = intact ? "Each entry is chained to the one before it. This history has not been edited." : "Warning: this history was edited.";
  $("earlier").textContent = state.earlier ? `Entries 1 to ${state.earlier} are earlier jobs, where these agents earned their first trust.` : "";
  $("history").replaceChildren(...events.map((event) => {
    const item = make("li", "", event.allowed ? "" : "refused");
    item.value = event.number;
    item.append(make("b", event.who), ` ${event.what}: ${event.why}`);
    return item;
  }));
}

// --- Buttons -----------------------------------------------------------------

const goTo = (id) => {
  const top = $(id).getBoundingClientRect().top + scrollY;
  const inside = scrollY >= top - 5 && scrollY <= top + $(id).offsetHeight - innerHeight + 5;
  if (!inside) scrollTo({ top: top + 2, behavior: calm ? "auto" : "smooth" });
};
$("ask").onclick = () => { goTo("live"); post("ask", { ai: false }); };
$("ask-ai").onclick = () => { goTo("live"); post("ask", { ai: true }); };
$("stop-all").onclick = () => post(state.agents.every((a) => a.stopped) ? "resume" : "stop", { agent: "all" });
$("approve").onclick = () => post("decide", { approve: true });
$("reject").onclick = () => post("decide", { approve: false });
$("launch").onclick = () => {
  if (innerWidth <= 760) goTo("fool");
  post("fool", { hide: $("hide").value, honest_jobs: $("jobs").value, partner: $("partner").checked });
};
for (const button of document.querySelectorAll("[data-attack]")) {
  button.onclick = () => {
    if (innerWidth <= 760) goTo("fool");
    post("attack", { name: button.dataset.attack });
  };
}
for (const id of ["hide", "jobs"]) $(id).oninput = () => { $(`${id}-value`).textContent = $(id).value; };

// --- One loop: scroll in, picture out ----------------------------------------------

const shots = [...document.querySelectorAll(".shot")];
function readScroll() {
  // Hold each view while its section is pinned, and travel between sections.
  let index = 0;
  shots.forEach((shot, i) => { if (shot.getBoundingClientRect().top <= innerHeight) index = i; });
  const top = shots[index].getBoundingClientRect().top;
  const share = index === 0 ? 1 : 1 - Math.max(0, top) / innerHeight;
  scene?.setView(shots[Math.max(0, index - 1)].dataset.view, shots[index].dataset.view, share);

  const dark = $("dark").getBoundingClientRect();
  const darkShare = Math.min(1, Math.max(0, (innerHeight * 0.55 - dark.top) / (innerHeight * 0.9)));
  const paper = document.querySelector(".paper").getBoundingClientRect().top;
  document.body.classList.toggle("on-paper", paper < 80);
  const live = $("live").getBoundingClientRect().top;
  // On a phone the panel scrolls over the scene, so the talk steps aside for it.
  const panel = document.querySelector(".panel").getBoundingClientRect();
  const buried = innerWidth <= 760 && panel.top < innerHeight * 0.4 && panel.bottom > 0;
  return { darkShare, stage: !buried && live < innerHeight * 0.45 && paper > innerHeight * 0.35, covered: paper <= 0 };
}

let last = 0;
function loop(ms) {
  const dt = Math.min(0.05, (ms - last) / 1000);
  last = ms;
  const { darkShare, stage, covered } = readScroll();
  onStage = stage;
  $("bubbles").hidden = !stage;
  talk(ms);
  if (scene && !covered) {
    const reveal = queue.length ? state.class.slice(0, 120).map((s) => ({ move: s.move })) : state.class;
    scene.setWindows(reveal, darkShare, relit && !queue.length);
    scene.frame(dt, ms / 1000);
    placeBubbles();
    placePlates(stage);
  }
  requestAnimationFrame(loop);
}

await refresh();
poll();
requestAnimationFrame(loop);
