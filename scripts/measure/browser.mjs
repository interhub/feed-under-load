// Browser part of the measurements. Prints a JSON list of milliseconds, one per run.
import { spawn } from "node:child_process";
import { createRequire } from "node:module";
import { createInterface } from "node:readline";

// Playwright of the frontend tests with the installed Chrome: nothing is downloaded
const require = createRequire(new URL("../../frontend/package.json", import.meta.url));
const { chromium } = require("@playwright/test");

const NOTE_TEXT = "Комментарии загрузим позже.";
const WAIT_TIMEOUT_MS = 20_000;
const POLL_PAUSE_MS = 20;
const COMMENTS_READY_LINE = "ready";

// The comments call of stack.py inside the backend container: one post id in, one JSON line out
async function openBackendComments(command) {
  const child = spawn(command[0], command.slice(1), { stdio: ["pipe", "pipe", "inherit"] });
  const lines = createInterface({ input: child.stdout });
  const waiting = [];
  lines.on("line", (line) => waiting.shift()?.resolve(line));
  child.on("close", (code) => {
    for (const pending of waiting.splice(0)) {
      pending.reject(new Error(`Error: the backend comments call exited with code ${code}`));
    }
  });
  const nextLine = () => new Promise((resolve, reject) => waiting.push({ resolve, reject }));
  if ((await nextLine()) !== COMMENTS_READY_LINE) {
    throw new Error("Error: the backend comments call did not start");
  }
  return {
    call(postId) {
      const answer = nextLine();
      child.stdin.write(`${postId}\n`);
      return answer;
    },
    close: () => child.stdin.end(),
  };
}

async function timeNote(context, { baseUrl, pagePath, cookie, postId, backendCommentsCommand }) {
  const [name, value] = cookie.split("=");
  await context.addCookies([{ name, value, url: baseUrl }]);
  const backend = await openBackendComments(backendCommentsCommand);
  try {
    const page = await context.newPage();
    // Answered by the backend itself: through nginx a cached "unavailable" answer would come back
    await page.route("**/api/posts/*/comments", async (route) => {
      const { body } = JSON.parse(await backend.call(postId));
      await route.fulfill({ json: body });
    });
    await page.goto(pagePath, { waitUntil: "commit" });
    const shown = await page.waitForFunction(
      (text) => document.body?.innerText.includes(text) && performance.now(),
      NOTE_TEXT,
      { timeout: WAIT_TIMEOUT_MS },
    );
    return await shown.jsonValue();
  } finally {
    backend.close();
  }
}

async function isFollowing(context, handle) {
  const response = await context.request.get(`/api/users/${handle}`);
  return (await response.json()).is_following;
}

async function timeEarlyClick(context, { userId, handle, cpuRate, scriptDelayMs }) {
  await context.request.post("/api/session", { data: { user_id: userId } });
  const profile = await (await context.request.get(`/api/users/${handle}`)).json();
  await context.request.delete(`/api/follows/author/${profile.id}`);
  if (await isFollowing(context, handle)) {
    throw new Error("Error: the subscription could not be removed before the click");
  }

  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: cpuRate });
  let requested = 0;
  let released = 0;
  await page.route("**/_next/static/**/*.js", async (route) => {
    requested += 1;
    await new Promise((resolve) => setTimeout(resolve, scriptDelayMs));
    released += 1;
    await route.continue().catch(() => {});
  });

  await page.goto(`/u/${handle}`, { waitUntil: "commit" });
  const button = page.getByRole("button", { name: "Подписаться" });
  await button.waitFor();
  const startedAt = performance.now();
  await button.click({ noWaitAfter: true });
  while (!(await isFollowing(context, handle))) {
    if (performance.now() - startedAt > WAIT_TIMEOUT_MS) {
      throw new Error("Error: the click stored no subscription");
    }
    await new Promise((resolve) => setTimeout(resolve, POLL_PAUSE_MS));
  }
  const elapsed = performance.now() - startedAt;
  if (requested === 0 || released > 0) {
    throw new Error(`Error: no proof of a click before the scripts (${released}/${requested})`);
  }
  return elapsed;
}

const SCENARIOS = { note: timeNote, click: timeEarlyClick };

const [scenario, json] = process.argv.slice(2);
const parameters = JSON.parse(json);
const browser = await chromium.launch({ channel: "chrome" });
try {
  const samples = [];
  for (let run = 0; run < parameters.runs; run += 1) {
    const context = await browser.newContext({ baseURL: parameters.baseUrl });
    samples.push(await SCENARIOS[scenario](context, parameters, run));
    await context.close();
  }
  console.log(JSON.stringify(samples));
} finally {
  await browser.close();
}
