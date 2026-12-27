// Runs the Python network away from the page, so the page stays smooth.
importScripts("pyodide/pyodide.js");

let signal, size, letters, listen;

const page = {
  show: (state) => postMessage({ state }),
  reply: (number, error) => postMessage({ number, error }),
  wait: (ms) => { Atomics.wait(signal, 0, 0, ms); },
  take() {
    const length = Atomics.load(size, 0);
    if (!length) return null;
    const text = new TextDecoder().decode(letters.slice(0, length));
    Atomics.store(size, 0, 0);
    Atomics.store(signal, 0, 0);
    return text;
  },
};

onmessage = async ({ data }) => {
  if (!data.mailbox) return listen && listen();
  signal = new Int32Array(data.mailbox, 0, 1);
  size = new Int32Array(data.mailbox, 4, 1);
  letters = new Uint8Array(data.mailbox, 8);
  try {
    const python = await loadPyodide({ indexURL: "pyodide/" });
    await python.loadPackage("cryptography", { messageCallback() {} });
    python.unpackArchive(await (await fetch("trustroom.zip")).arrayBuffer(), "zip");
    const network = python.pyimport("browser");
    listen = network.listen;
    network.begin(page);
    postMessage({ ready: true });
    listen();
  } catch (error) {
    postMessage({ failed: String(error).slice(-300) });
  }
};
