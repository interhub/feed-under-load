import { expect, test } from "@playwright/test";

import { compose, prepareSubscriber } from "./helpers";

const PAGE_LIFETIME_MS = 60_000;

test("guests share the cache: the second request is a HIT, no cookies are set", async ({ request }) => {
  for (const path of ["/", "/posts/37", "/u/duck_walks", "/feed"]) {
    const url = `${path}?probe=${Date.now()}`;
    const first = await request.get(url);
    const startedAt = performance.now();
    const second = await request.get(url);
    console.log(`${path} cache HIT: ${Math.round(performance.now() - startedAt)} ms`);
    expect(first.headers()["x-cache-status"], path).toBe("MISS");
    expect(second.headers()["x-cache-status"], path).toBe("HIT");
    expect(first.headers()["set-cookie"], path).toBeUndefined();
    expect(second.headers()["set-cookie"], path).toBeUndefined();
  }
});

test("a signed-in user bypasses the cache", async ({ context }) => {
  await prepareSubscriber(context, 1);
  for (let attempt = 0; attempt < 2; attempt += 1) {
    const response = await context.request.get("/u/duck_walks");
    expect(response.headers()["x-cache-status"]).toBe("BYPASS");
  }
});

test("RSC and HTML answers of one address are cached apart, POST is not cached", async ({ request }) => {
  const url = `/posts/36?probe=${Date.now()}`;
  await request.get(url);
  const flight = await request.get(url, { headers: { RSC: "1" } });
  expect(flight.headers()["content-type"]).toContain("text/x-component");
  expect((await request.get(url)).headers()["content-type"]).toContain("text/html");

  const post = await request.post("/api/session", { data: { user_id: 1 } });
  expect(post.headers()["x-cache-status"]).toBeUndefined();
});

test("internal routes are not exposed", async ({ request }) => {
  for (const path of ["/internal/stats", "/admin/delay", "/%69nternal/stats"]) {
    expect((await request.get(path)).status(), path).toBe(404);
  }
});

test("a spoofed internal header changes nothing", async ({ request }) => {
  const forged = Buffer.from(JSON.stringify({ kind: "not_found" })).toString("base64");
  const response = await request.get(`/posts/35?probe=${Date.now()}`, { headers: { "x-page-data": forged } });
  expect(response.status()).toBe(200);
});

test("slow comments do not slow the page down", async ({ page, request }) => {
  compose(["up", "-d", "--wait", "comments"], { COMMENTS_DELAY_MS: "3000" });
  try {
    const url = `/posts/34?probe=${Date.now()}`;
    const startedAt = performance.now();
    const response = await request.get(url);
    const elapsed = Math.round(performance.now() - startedAt);
    console.log(`page HTML with 3 s comments: ${elapsed} ms`);
    expect(response.status()).toBe(200);
    expect(elapsed).toBeLessThan(500);
    await page.goto(url);
    await expect(page.getByText("Комментарии загрузим позже.")).toBeVisible({ timeout: 2500 });
  } finally {
    compose(["up", "-d", "--wait", "comments"], { COMMENTS_DELAY_MS: "0" });
  }
});

test("a backend that does not answer gives a friendly 503 in time", async ({ page }) => {
  compose(["pause", "backend"]);
  try {
    for (const path of ["/posts/33", "/u/anna"]) {
      const startedAt = Date.now();
      const response = await page.goto(`${path}?probe=${startedAt}`);
      const elapsed = Date.now() - startedAt;
      console.log(`${path} with a hung backend: ${elapsed} ms`);
      expect(response?.status(), path).toBe(503);
      expect(elapsed, path).toBeLessThan(3000);
      await expect(page.getByRole("heading", { name: "Пруд замутился" })).toBeVisible();
    }
  } finally {
    compose(["unpause", "backend"]);
  }
});

test("with the backend down guests still get the expired page from the cache", async ({ request }) => {
  test.setTimeout(150_000);
  const url = `/posts/32?probe=${Date.now()}`;
  expect((await request.get(url)).status()).toBe(200);
  await new Promise((resolve) => setTimeout(resolve, PAGE_LIFETIME_MS + 2000));
  compose(["stop", "backend"]);
  try {
    for (let attempt = 0; attempt < 2; attempt += 1) {
      const response = await request.get(url);
      expect(response.status()).toBe(200);
      expect(response.headers()["x-cache-status"]).toMatch(/^(STALE|UPDATING)$/);
      expect(await response.text()).toContain("<h1>");
    }
  } finally {
    compose(["start", "backend"]);
    compose(["up", "-d", "--wait"]);
  }
});
