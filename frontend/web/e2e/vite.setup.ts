import { spawn } from "node:child_process";
import { createConnection } from "node:net";
import { setTimeout as delay } from "node:timers/promises";

const port = 4173;

function listenerExists() {
  return new Promise<boolean>((resolve) => {
    const socket = createConnection({ host: "127.0.0.1", port });
    socket.setTimeout(500);
    socket.once("connect", () => { socket.destroy(); resolve(true); });
    socket.once("timeout", () => { socket.destroy(); resolve(false); });
    socket.once("error", () => { socket.destroy(); resolve(false); });
  });
}

export default async function startVite() {
  if (await listenerExists()) throw new Error("Playwright needs an unused loopback port 4173");
  const child = spawn(process.execPath, ["node_modules/vite/bin/vite.js", "--host", "127.0.0.1",
    "--port", String(port), "--strictPort"], {
    cwd: process.cwd(), detached: false, shell: false, stdio: "ignore", windowsHide: true,
    env: { ...process.env, VITE_USE_MOCK_API: process.env.E2E_BACKEND_URL ? "false" : "true",
      ...(process.env.E2E_BACKEND_URL ? { VITE_API_BASE_URL: "/" } : {}) },
  });
  let exited = false;
  const finished = new Promise<void>((resolve) => {
    const done = () => { exited = true; resolve(); };
    child.once("exit", done);
    child.once("error", done);
  });
  async function stop() {
    if (exited) return;
    child.kill();
    await Promise.race([finished, delay(5000, undefined, { ref: false })]);
    if (!exited) {
      child.kill("SIGKILL");
      await Promise.race([finished, delay(5000, undefined, { ref: false })]);
    }
    if (!exited) throw new Error("Playwright could not stop its Vite process");
  }
  try {
    const deadline = Date.now() + 20_000;
    while (!exited && Date.now() < deadline) {
      const result = await fetch(`http://127.0.0.1:${port}/`, { signal: AbortSignal.timeout(1200) })
        .catch(() => null);
      if (!exited && result?.ok) {
        await result.body?.cancel();
        return stop;
      }
      await result?.body?.cancel();
      await delay(200);
    }
    throw new Error("Playwright Vite did not become ready");
  } catch (error) {
    await stop();
    throw error;
  }
}
