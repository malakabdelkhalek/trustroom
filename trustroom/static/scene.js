// The stage: Blender pictures drawn on a plain 2D canvas, so it needs no graphics card.
// One school picture with every light on, one with every light off, and puppets.

const WORLD_W = 3000;
const WORLD_H = 1350;
const CELL_W = 340;
const CELL_H = 440;
const PIXELS_PER_UNIT = CELL_H / 3.05; // Blender units to puppet pixels
const FEET = CELL_H - (3.05 / 2 - 1.4) * PIXELS_PER_UNIT; // the ground line in a cell
const SIZE = 0.62; // puppet size on the school picture, for someone at the front

// Puppet frames, in the order they were rendered
const POSE = { left: 0, leftTalk: 1, front: 2, frontTalk: 3, right: 4, rightTalk: 5, blink: 6, happy: 7, sad: 8 };
// Where the lantern glass is in each frame, from the turn used in Blender
const lanternAt = (turn) => {
  const x = 0.44 * Math.cos(turn) + 0.63 * Math.sin(turn);
  return [CELL_W / 2 + x * PIXELS_PER_UNIT, FEET - 0.47 * PIXELS_PER_UNIT];
};
const TURN = [-0.75, -0.75, 0, 0, 0.75, 0.75, 0, 0, 0];

// Where each one stands: x and y in the school picture
const SPOTS = {
  Principal: [1370, 1270], Nour: [1125, 1302], Sami: [950, 1272], Karim: [1635, 1302], Yasmine: [1808, 1272],
  Idris: [1982, 1302], Lina: [2155, 1272], Mallory: [2190, 1312], Trudy: [2400, 1300],
};
const DOOR = [1500, 1215];

// The camera, per page section: centre x, bottom y, and how much of the width it shows.
const VIEWS = {
  hero: [1500, 1350, 3000],
  average: [1790, 1290, 2100],
  dark: [1240, 1290, 2100],
  meet: [1500, 1350, 1800],
  live: [1540, 1350, 1960],
  fool: [1690, 1350, 2350],
};

const clamp = (v, low = 0, high = 1) => Math.min(high, Math.max(low, v));
const mix = (a, b, t) => a + (b - a) * t;
const smooth = (t) => t * t * (3 - 2 * t);

const load = (src) => new Promise((done, fail) => {
  const image = new Image();
  image.onload = () => done(image);
  image.onerror = fail;
  image.src = src;
});

function softTile(source, x, y, width, height) {
  // A window cut out with a soft edge, so its light fades into the wall.
  const tile = document.createElement("canvas");
  tile.width = width;
  tile.height = height;
  const ctx = tile.getContext("2d");
  ctx.drawImage(source, x, y, width, height, 0, 0, width, height);
  ctx.globalCompositeOperation = "destination-in";
  for (const [x1, y1, edge] of [[width, 0, 0.06], [0, height, 0.06]]) {
    const fade = ctx.createLinearGradient(0, 0, x1, y1);
    fade.addColorStop(0, "#0000");
    fade.addColorStop(edge, "#000");
    fade.addColorStop(1 - edge, "#000");
    fade.addColorStop(1, "#0000");
    ctx.fillStyle = fade;
    ctx.fillRect(0, 0, width, height);
  }
  return tile;
}

function glowSprite(color) {
  const sprite = document.createElement("canvas");
  sprite.width = sprite.height = 128;
  const ctx = sprite.getContext("2d");
  const fade = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
  fade.addColorStop(0, `rgba(${color},1)`);
  fade.addColorStop(0.25, `rgba(${color},.42)`);
  fade.addColorStop(1, `rgba(${color},0)`);
  ctx.fillStyle = fade;
  ctx.fillRect(0, 0, 128, 128);
  return sprite;
}

export async function createScene(canvas, calm) {
  const ctx = canvas.getContext("2d");
  const cast = { Principal: "principal", Nour: "analyst", Karim: "planner", Idris: "auditor", Sami: "sami", Yasmine: "yasmine", Lina: "lina", Mallory: "mallory", Trudy: "trudy", Fan: "fan" };
  const [lit, dark, places, ...sheets] = await Promise.all([
    load("school-lit.webp"), load("school-dark.webp"), fetch("windows.json").then((r) => r.json()),
    ...Object.values(cast).map((file) => load(`${file}.webp`)),
  ]);
  const puppets = Object.fromEntries(Object.keys(cast).map((name, i) => [name, sheets[i]]));
  const warmGlow = glowSprite("255,176,84");
  const whiteGlow = glowSprite("255,246,205");
  const redGlow = glowSprite("255,60,50");

  // --- Windows: painted once, then only where a light changes --------------------

  const world = document.createElement("canvas");
  world.width = WORLD_W;
  world.height = WORLD_H;
  const paint = world.getContext("2d");
  paint.drawImage(lit, 0, 0);
  const tileW = 62;
  const tileH = 82;
  const windows = places.map(([px, py], index) => {
    const x = Math.round(px * WORLD_W - tileW / 2);
    const y = Math.round(py * WORLD_H - tileH / 2);
    const attic = index >= 120;
    return {
      x, y, attic, on: softTile(lit, x, y, tileW, tileH), off: softTile(dark, x, y, tileW, tileH),
      level: attic ? 0 : 1, goal: attic ? 0 : 1, mark: "", wait: 0,
    };
  });
  windows.filter((w) => w.attic).forEach(paintWindow);

  function paintWindow(w) {
    paint.globalAlpha = 1;
    paint.drawImage(w.on, w.x, w.y);
    paint.globalAlpha = 1 - w.level;
    if (w.level < 1) paint.drawImage(w.off, w.x, w.y);
    paint.globalAlpha = 1;
  }

  /** students: the first 120 are real; up to 10 more are the secret ones in the attic. */
  function setWindows(students, darkShare, relit) {
    const total = students.filter((s) => !s.secret && s.move === "dropped").length;
    let dropped = 0;
    windows.forEach((w, i) => {
      const student = students[i];
      let goal = w.attic ? 0 : 1;
      if (w.attic) goal = student ? 1 : 0;
      else if (student && student.move === "dropped") {
        dropped += 1;
        goal = dropped <= Math.round(total * darkShare) && !relit ? 0 : 1;
      }
      w.mark = student && student.hidden ? "hidden" : w.attic && student ? "secret" : "";
      if (goal !== w.goal) {
        w.goal = goal;
        w.wait = relit ? dropped * 0.17 : w.attic ? (i - 120) * 0.09 : Math.random() * 0.35;
      }
    });
  }

  function moveWindows(dt) {
    for (const w of windows) {
      if (w.level === w.goal) continue;
      w.wait -= dt;
      if (w.wait > 0) continue;
      w.level = mix(w.level, w.goal, 1 - Math.exp(-dt * 7));
      if (Math.abs(w.level - w.goal) < 0.01) w.level = w.goal;
      paintWindow(w);
    }
  }

  // --- People ------------------------------------------------------------------

  const people = new Map();
  let speaker = null;
  let talkUntil = 0;
  let clock = 0;
  let party = 0;
  let caughtName = "";
  let caughtAt = 0;
  let reading = false;

  function setPeople(agents) {
    const names = new Set(agents.map((a) => a.name));
    let fans = 0;
    for (const agent of agents) {
      if (!people.has(agent.name)) {
        const spot = SPOTS[agent.name] || [2330 + (fans % 6) * 105, 1290 - (fans % 2) * 32];
        const fromDoor = agent.name === "Principal";
        const side = spot[0] < 1500 ? -1 : 1;
        people.set(agent.name, {
          name: agent.name, sheet: puppets[agent.name] || puppets.Fan, small: !SPOTS[agent.name],
          x: fromDoor ? DOOR[0] : spot[0] + side * 700, y: fromDoor ? DOOR[1] : spot[1],
          home: spot, seed: Math.random() * 9, power: 0.5,
        });
      }
      if (!SPOTS[agent.name]) fans += 1;
      Object.assign(people.get(agent.name), { trust: agent.score, stopped: agent.stopped });
    }
    for (const name of people.keys()) if (!names.has(name)) people.delete(name);
  }

  function movePeople(dt) {
    for (const p of people.values()) {
      const back = caughtName && p.name !== caughtName ? (p.home[0] < SPOTS.Mallory[0] ? -34 : 34) : 0;
      const goalX = p.home[0] + back;
      const dx = goalX - p.x;
      const dy = p.home[1] - p.y;
      const far = Math.hypot(dx, dy);
      const stride = calm ? far : Math.min(far, dt * (90 + far * 1.1));
      if (far > 0.5) { p.x += (dx / far) * stride; p.y += (dy / far) * stride; }
      p.walking = far > 14 && !calm;
      const out = p.stopped || p.name === caughtName;
      const wanted = out ? 0 : 0.2 + (p.trust / 100) * 0.95;
      p.power = mix(p.power, wanted, 1 - Math.exp(-dt * 3));
    }
  }

  function poseOf(p) {
    const talking = speaker === p.name && clock < talkUntil && !p.stopped;
    if (p.stopped) return POSE.blink;
    if (p.walking) return Math.abs(p.home[0] - p.x) < 60 ? POSE.front : p.home[0] > p.x ? POSE.right : POSE.left;
    if (p.name === caughtName) return POSE.sad;
    if (party > clock) return POSE.happy;
    const other = people.get(speaker);
    if (talking) return Math.sin(clock * 15 + p.seed) > -0.25 ? POSE.frontTalk : POSE.front;
    if (other && other !== p && clock < talkUntil + 2.5) return other.x > p.x ? POSE.right : POSE.left;
    return !calm && (clock + p.seed) % 4.1 < 0.13 ? POSE.blink : POSE.front;
  }

  const sizeOf = (p) => SIZE * (0.78 + 0.22 * clamp((p.y - 1215) / 85)) * (p.small ? 0.8 : 1);

  function drawPerson(p) {
    const size = sizeOf(p);
    const pose = poseOf(p);
    const talking = speaker === p.name && clock < talkUntil && !p.stopped;
    const lift = calm ? 0
      : p.walking ? Math.abs(Math.sin(clock * 9 + p.seed)) * 13
      : party > clock ? Math.abs(Math.sin(clock * 7 + p.seed)) * 26
      : talking ? Math.abs(Math.sin(clock * 6)) * 6 : 0;
    const breath = calm || p.stopped ? 1 : 1 + Math.sin(clock * 2 + p.seed) * 0.006;
    const tilt = calm ? 0 : p.name === caughtName ? Math.sin(clock * 30) * 0.018 : p.walking ? Math.sin(clock * 9 + p.seed) * 0.045 : 0;

    ctx.save();
    ctx.translate(p.x, p.y);
    // Shadow, and the lantern's light on the ground
    ctx.globalAlpha = 0.5;
    ctx.fillStyle = "#1b1026";
    ctx.beginPath();
    ctx.ellipse(0, -2, 104 * size, 20 * size, 0, 0, 7);
    ctx.fill();
    const [lx, ly] = lanternAt(TURN[pose]);
    const lanternX = (lx - CELL_W / 2) * size;
    const lanternY = (ly - FEET) * size;
    ctx.globalCompositeOperation = "lighter";
    ctx.globalAlpha = p.power * 0.5;
    ctx.drawImage(warmGlow, lanternX - 190 * size, -46 * size, 380 * size, 92 * size);
    ctx.globalCompositeOperation = "source-over";
    ctx.globalAlpha = p.stopped ? 0.72 : 1;
    ctx.translate(0, -lift);
    ctx.rotate(tilt);
    ctx.scale(size, size * breath);
    ctx.drawImage(p.sheet, pose * CELL_W, 0, CELL_W, CELL_H, -CELL_W / 2, -FEET, CELL_W, CELL_H);
    ctx.scale(1 / size, 1 / (size * breath));
    ctx.globalCompositeOperation = "lighter";
    const flicker = calm ? 1 : 0.92 + 0.08 * Math.sin(clock * 11 + p.seed * 5);
    const reach = (70 + 190 * p.power) * size;
    ctx.globalAlpha = clamp(p.power * flicker);
    ctx.drawImage(warmGlow, lanternX - reach / 2, lanternY - reach / 2, reach, reach);
    ctx.globalAlpha = clamp(p.power * 1.3);
    ctx.drawImage(whiteGlow, lanternX - 24 * size, lanternY - 29 * size, 48 * size, 58 * size);
    ctx.restore();
  }

  // --- Light effects -------------------------------------------------------------

  function drawMarks() {
    ctx.save();
    const pulse = calm ? 0.8 : 0.72 + 0.28 * Math.sin(clock * 4);
    for (const w of windows) {
      const x = w.x + tileW / 2;
      const y = w.y + tileH / 2;
      if (w.mark === "secret" && w.level > 0.05) {
        ctx.globalCompositeOperation = "lighter";
        ctx.globalAlpha = w.level * pulse * 0.8;
        ctx.drawImage(whiteGlow, x - 85, y - 95, 170, 190);
      }
      if (w.mark === "hidden") {
        ctx.globalCompositeOperation = "source-over";
        ctx.globalAlpha = 0.82;
        ctx.fillStyle = "#e3281f";
        ctx.fillRect(x - 17, y - 29, 34, 58);
        ctx.globalCompositeOperation = "lighter";
        ctx.globalAlpha = pulse * 0.75;
        ctx.drawImage(redGlow, x - 75, y - 85, 150, 170);
      }
    }
    // While the Analyst reads, a light passes over the school, window by window.
    if (reading && !calm) {
      ctx.globalCompositeOperation = "lighter";
      const at = (clock * 34) % 150;
      for (let i = 0; i < 120; i++) {
        const strength = 1 - Math.abs(i - at) / 7;
        if (strength <= 0) continue;
        const w = windows[i];
        ctx.globalAlpha = strength * 0.7;
        ctx.drawImage(warmGlow, w.x + tileW / 2 - 70, w.y + tileH / 2 - 80, 140, 160);
      }
    }
    ctx.restore();
  }

  let beam = 0;
  function drawBeam(dt) {
    const guilty = people.get(caughtName);
    beam = mix(beam, guilty ? 1 : 0, 1 - Math.exp(-dt * 6));
    if (beam < 0.01) return;
    const [x, y] = guilty ? [guilty.x, guilty.y] : SPOTS.Mallory;
    ctx.save();
    const calmDown = clamp((clock - caughtAt - 3.5) / 2); // then let people see the school
    ctx.fillStyle = `rgba(8,8,34,${mix(0.5, 0.2, calmDown) * beam})`;
    ctx.beginPath();
    ctx.rect(-600, -900, WORLD_W + 1200, WORLD_H + 1200);
    ctx.moveTo(1500, 285);
    ctx.lineTo(x - 125, y);
    ctx.ellipse(x, y, 125, 25, 0, Math.PI, 0, true);
    ctx.closePath();
    ctx.fill("evenodd");
    ctx.globalCompositeOperation = "lighter";
    const light = ctx.createLinearGradient(1500, 285, x, y);
    light.addColorStop(0, `rgba(255,226,150,${0.42 * beam})`);
    light.addColorStop(1, `rgba(255,226,150,${0.13 * beam})`);
    ctx.fillStyle = light;
    ctx.beginPath();
    ctx.moveTo(1500, 285);
    ctx.lineTo(x - 125, y);
    ctx.ellipse(x, y, 125, 25, 0, Math.PI, 0, true);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  // Strings of light between agents who worked together. A cheat's string is torn.
  let links = [];
  function drawLinks() {
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    for (const { pair, jobs, broken } of links) {
      const [a, b] = pair.map((name) => people.get(name));
      if (!a || !b || a.walking || b.walking) continue;
      const [from, to] = a.x < b.x ? [a, b] : [b, a];
      const x0 = from.x + 44, y0 = from.y - 62, x1 = to.x - 30, y1 = to.y - 62;
      const sag = 8 + Math.abs(x1 - x0) * 0.045;
      const bulbs = Math.max(5, Math.round(Math.abs(x1 - x0) / 26));
      const live = speaker === a.name || speaker === b.name;
      for (let i = 0; i <= bulbs; i++) {
        const t = i / bulbs;
        if (broken && Math.abs(t - 0.5) < 0.13) continue;
        const drop = broken ? (0.5 - Math.abs(t - 0.5)) * 90 : 0;
        const x = mix(x0, x1, t);
        const y = mix(y0, y1, t) + Math.sin(Math.PI * t) * sag + drop;
        const wave = calm ? 1 : 0.8 + 0.2 * Math.sin(clock * 3 - i * 0.8);
        ctx.globalAlpha = clamp((broken ? 0.9 : 0.25 + Math.min(jobs, 8) * 0.06 + (live ? 0.25 : 0)) * wave);
        ctx.drawImage(broken ? redGlow : warmGlow, x - 17, y - 17, 34, 34);
        ctx.drawImage(broken ? redGlow : whiteGlow, x - 5, y - 5, 10, 10);
      }
    }
    ctx.restore();
  }

  /** The person under a point on the screen, if any. */
  function personAt(px, py) {
    const x = (px + left) / zoom;
    const y = (py + top) / zoom;
    const hit = [...people.values()].sort((a, b) => b.y - a.y).find((p) => Math.abs(x - p.x) < 75 * sizeOf(p) / SIZE && y < p.y + 8 && y > p.y - 390 * sizeOf(p));
    return hit ? hit.name : null;
  }

  let ring = 0;
  function drawBell() {
    const age = clock - ring;
    if (!ring || age > 1.6 || calm) return;
    ctx.save();
    ctx.strokeStyle = "#ffd98a";
    ctx.lineWidth = 5;
    for (let i = 0; i < 3; i++) {
      const t = age * 1.3 - i * 0.28;
      if (t <= 0 || t > 1) continue;
      ctx.globalAlpha = (1 - t) * 0.8;
      for (const side of [0, Math.PI]) {
        ctx.beginPath();
        ctx.arc(1500, 290, 45 + t * 120, side - 0.6, side + 0.6);
        ctx.stroke();
      }
    }
    ctx.restore();
  }

  // --- Camera ------------------------------------------------------------------

  let view = ["hero", "hero", 0];
  let eye = null;
  let zoom = 1;
  let left = 0;
  let top = 0;

  function moveCamera(dt) {
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    const [from, to, share] = view;
    const t = smooth(clamp(share));
    const goal = VIEWS[from].map((v, i) => mix(v, VIEWS[to][i], t));
    eye = eye && !calm ? eye.map((v, i) => mix(v, goal[i], 1 - Math.exp(-dt * 5))) : goal;
    const phone = width / height < 1.1;
    // Wide windows follow the section's width. Tall ones show less of the school, but whole people.
    const people_ = to === "live" || to === "fool" || to === "meet";
    const shown = phone ? (people_ ? 1400 : 1150) : eye[2];
    zoom = Math.max(width / shown, width / WORLD_W);
    const shift = to === "fool" && !phone ? -0.13 * width * t : 0;
    const stage = people_ && !(from === "dark" && to === "meet") ? 1 : people_ ? t : 0;
    const floor = height * (1 - stage * (phone ? 0.31 : 0.17));
    left = clamp(eye[0] * zoom - width / 2 + shift, 0, WORLD_W * zoom - width);
    top = eye[1] * zoom - floor;
  }

  function resize() {
    const ratio = Math.min(devicePixelRatio || 1, 1.5);
    canvas.width = Math.round(canvas.clientWidth * ratio);
    canvas.height = Math.round(canvas.clientHeight * ratio);
  }
  addEventListener("resize", resize);
  resize();

  // Tall windows show more sky than the picture has, and more ground.
  const stars = Array.from({ length: 170 }, () => [Math.random() * WORLD_W, 330 - Math.random() * 1500, 0.8 + Math.random() * 1.7, Math.random() * 9]);
  const sky = paint.getImageData(700, 2, 1, 1).data;
  function drawSkyAbove() {
    const fade = ctx.createLinearGradient(0, 0, 0, -1100);
    fade.addColorStop(0, `rgb(${sky[0]},${sky[1]},${sky[2]})`);
    fade.addColorStop(1, "#081640");
    ctx.fillStyle = fade;
    ctx.fillRect(0, -2600, WORLD_W, 2602);
    ctx.fillStyle = "#dfe8ff";
    for (const [x, y, size, seed] of stars) {
      if (y > 0) continue;
      ctx.globalAlpha = calm ? 0.6 : 0.45 + 0.35 * Math.sin(clock * 1.4 + seed);
      ctx.fillRect(x, y, size, size);
    }
    ctx.globalAlpha = 1;
  }
  function drawGroundBelow() {
    const strip = 48; // the front tiles, mirrored
    for (let i = 0; i < 7; i++) {
      ctx.save();
      ctx.translate(0, WORLD_H + i * strip + (i % 2 ? 0 : strip) - 1);
      ctx.scale(1, i % 2 ? 1 : -1);
      ctx.drawImage(world, 0, WORLD_H - strip, WORLD_W, strip, 0, 0, WORLD_W, strip);
      ctx.restore();
    }
    const fade = ctx.createLinearGradient(0, WORLD_H - 20, 0, WORLD_H + 300);
    fade.addColorStop(0, "rgba(18,16,46,0)");
    fade.addColorStop(1, "rgba(18,16,46,.96)");
    ctx.fillStyle = fade;
    ctx.fillRect(0, WORLD_H - 20, WORLD_W, 1500);
  }

  function frame(dt, time) {
    clock = time;
    moveCamera(dt);
    moveWindows(dt);
    movePeople(dt);
    const ratio = canvas.width / canvas.clientWidth;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = "#10316f";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.setTransform(zoom * ratio, 0, 0, zoom * ratio, -left * ratio, -top * ratio);
    drawSkyAbove();
    ctx.drawImage(world, 0, 0);
    drawGroundBelow();
    const order = [...people.values()].sort((a, b) => a.y - b.y);
    order.filter((p) => p.name !== caughtName).forEach(drawPerson);
    drawLinks();
    drawBeam(dt);
    drawMarks();
    order.filter((p) => p.name === caughtName).forEach(drawPerson);
    drawBell();
  }

  /** Where someone's head (height 1) or feet (height 0) is on screen, in pixels. */
  function place(name, height) {
    let x = 1500;
    let y = 245;
    if (name !== "network") {
      const p = people.get(name);
      if (!p) return null;
      const tall = { Idris: 2.72, Lina: 2.72, Principal: 2.42 }[name] || 2.3;
      x = p.x;
      y = p.y - height * tall * PIXELS_PER_UNIT * sizeOf(p);
    }
    return { x: x * zoom - left, y: y * zoom - top, seen: true };
  }

  return {
    frame, place, personAt, setPeople, setWindows,
    setLinks: (list) => { links = list; },
    setView: (from, to, share) => { view = [from, to, share]; },
    speak: (name, seconds = 2) => {
      speaker = name;
      talkUntil = clock + seconds;
      if (name === "network") ring = clock;
    },
    setReading: (on) => { reading = on; },
    setCaught: (name) => { caughtName = name || ""; caughtAt = clock; },
    celebrate: () => { party = clock + 5; },
  };
}
