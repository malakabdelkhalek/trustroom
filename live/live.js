// The live version has no server. Calls to /api go to the Python network in worker.js.
const mailbox = new SharedArrayBuffer(64 * 1024);
const signal = new Int32Array(mailbox, 0, 1);
const size = new Int32Array(mailbox, 4, 1);
const letters = new Uint8Array(mailbox, 8);
const worker = new Worker("worker.js");
const pill = document.createElement("p");
pill.id = "waking";
pill.setAttribute("role", "status");
pill.textContent = "The agents are waking up…";
document.body.append(pill);

let state = fetch("start.json").then((answer) => answer.text()); // shown until Python is ready
let ready = false;
let next = 1;
const waiting = new Map();
const outbox = [];

function deliver() {
  if (!ready || !outbox.length) return;
  if (Atomics.load(size, 0) === 0) {
    const message = new TextEncoder().encode(outbox.shift());
    letters.set(message);
    Atomics.store(size, 0, message.length);
    Atomics.store(signal, 0, 1);
    Atomics.notify(signal, 0);
    worker.postMessage("look");
  }
  if (outbox.length) setTimeout(deliver, 40);
}

worker.onmessage = ({ data }) => {
  if (data.state) state = data.state;
  if (data.ready) { ready = true; pill.remove(); deliver(); }
  if (data.failed) { pill.textContent = "The agents could not start in this browser. The code on GitHub runs on any computer."; console.error(data.failed); }
  if (data.number) {
    waiting.get(data.number)?.(new Response(JSON.stringify(data.error ? { error: data.error } : { ok: true }), { status: data.error ? 400 : 200 }));
    waiting.delete(data.number);
  }
};
worker.postMessage({ mailbox });

const realFetch = window.fetch.bind(window);
window.fetch = async (address, options = {}) => {
  if (typeof address !== "string" || !address.startsWith("/api/")) return realFetch(address, options);
  if (address === "/api/state") return new Response(await state);
  const number = next++;
  outbox.push(JSON.stringify({ number, path: address, body: JSON.parse(options.body || "{}") }));
  deliver();
  return new Promise((done) => waiting.set(number, done));
};
