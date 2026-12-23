import { expect, test } from "@playwright/test";

import { AUTHOR_HANDLE, compose, freshQuery, prepareSubscriber, readAuthorId } from "./helpers";

const PAGE_LIFETIME_MS = 60_000;

test("guests share the cache: the second request is a HIT, no cookies are set", async ({ request }) => {
  for (const path of ["/", "/posts/37", "/u/rehearsal", "/feed"]) {
    const url = `${path}?${freshQuery()}`;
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
    const response = await context.request.get("/u/rehearsal");
    expect(response.headers()["x-cache-status"]).toBe("BYPASS");
  }
});

test("every session cookie bypasses the cache, look-alike cookies do not", async ({ request }) => {
  const authorToken = `${Buffer.from(String(await readAuthorId(request))).toString("base64url")}.x`;
  const subscribe = /<button[^>]*>Подписаться</;
  const url = `/u/${AUTHOR_HANDLE}?${freshQuery()}`;
  for (const cookie of [
    `session=; session=${authorToken}`,
    `session=${authorToken}; session=`,
    `Session=${authorToken}`,
    `a=1, session=${authorToken}`,
    "session",
  ]) {
    const response = await request.get(url, { headers: { Cookie: cookie } });
    expect(response.headers()["x-cache-status"], cookie).toBe("BYPASS");
  }
  const guest = await request.get(url);
  expect(guest.headers()["x-cache-status"]).toBe("MISS");
  expect(await guest.text()).toMatch(subscribe);

  for (const cookie of ["xsession=1", "session_hint=1"]) {
    const response = await request.get(url, { headers: { Cookie: cookie } });
    expect(response.headers()["x-cache-status"], cookie).toBe("HIT");
    expect(await response.text(), cookie).toMatch(subscribe);
  }
});

test("RSC and HTML answers of one address are cached apart, POST is not cached", async ({ request }) => {
  const url = `/posts/36?${freshQuery()}`;
  await request.get(url);
  const flight = await request.get(url, { headers: { RSC: "1" } });
  expect(flight.headers()["content-type"]).toContain("text/x-component");
  expect((await request.get(url)).headers()["content-type"]).toContain("text/html");

  const post = await request.post("/api/session", { data: { user_id: 1 } });
  expect(post.headers()["x-cache-status"]).toBeUndefined();
});

test("arguments the app does not read share one entry", async ({ request }) => {
  const url = `/posts/36?${freshQuery()}`;
  expect((await request.get(url)).headers()["x-cache-status"]).toBe("MISS");
  expect((await request.get(`${url}&fbclid=X`)).headers()["x-cache-status"]).toBe("HIT");

  await request.get(`/api/posts/36/comments?r=${Date.now()}`);
  const comments = await request.get(`/api/posts/36/comments?r=${Date.now()}`);
  // STALE and UPDATING: the shared entry had expired before the first of the two requests
  expect(comments.headers()["x-cache-status"]).toMatch(/^(HIT|STALE|UPDATING)$/);
});

test("one post written in other ways shares one comments entry", async ({ request }) => {
  // The entry lives 10 s, so start from a fresh HIT
  await expect
    .poll(async () => (await request.get("/api/posts/40/comments")).headers()["x-cache-status"], {
      intervals: [50],
      timeout: 10_000,
    })
    .toBe("HIT");
  for (const variant of ["/api/posts/0040/comments", "/api/posts/%34%30/comments"]) {
    expect((await request.get(variant)).headers()["x-cache-status"], variant).toBe("HIT");
  }
  // No post 0: the comments cache does not serve it as another post, the backend rejects it
  const zero = await request.get("/api/posts/0/comments");
  expect(zero.status()).toBe(422);
  expect(zero.headers()["x-cache-status"]).toBeUndefined();
});

test("an unavailable comments answer is not kept for the next guest", async ({ request }) => {
  // The comments service always answers post 13 too late
  for (let guest = 0; guest < 2; guest += 1) {
    const comments = await request.get("/api/posts/13/comments");
    expect(comments.status()).toBe(503);
    expect(comments.headers()["x-cache-status"]).toBe("MISS");
  }
});

test("one page written in other ways shares one page entry", async ({ request }) => {
  const query = freshQuery();
  const plain = await request.get(`/posts/40?${query}`);
  expect(plain.headers()["x-cache-status"]).toBe("MISS");
  const title = (await plain.text()).match(/<h1[^>]*>[^<]+<\/h1>/)?.[0] ?? "";
  expect(title).not.toBe("");
  for (const variant of ["/posts/%34%30", "/posts//40", "/posts/39%2F..%2F40"]) {
    expect((await request.get(`${variant}?${query}`)).headers()["x-cache-status"], variant).toBe("HIT");
  }

  const padded = await request.get(`/posts/0040?${query}`, { maxRedirects: 0 });
  expect(padded.status()).toBe(301);
  expect(padded.headers()["location"]).toBe(`/posts/40?${query}`);
  expect((await request.get(`/posts/0040?${query}`)).headers()["x-cache-status"]).toBe("HIT");

  // The app gets the path of the key, so a path it would read as another page cannot fill this entry
  const dotted = await request.get(`/posts/39%2F..%2F40?${freshQuery()}`);
  expect(dotted.headers()["x-cache-status"]).toBe("MISS");
  expect(await dotted.text()).toContain(title);
});

test("one static file written in other ways shares one asset entry", async ({ request }) => {
  const html = await (await request.get(`/posts/40?${freshQuery()}`)).text();
  const script = html.match(/\/_next\/static\/[^"]+\.js/)?.[0] ?? "";
  expect(script).not.toBe("");
  await request.get(script);
  for (const variant of [script.replace("/_next/", "/_next//"), script.replace("/static/", "/%73tatic/")]) {
    expect((await request.get(variant)).headers()["x-cache-status"], variant).toBe("HIT");
  }
});

test("arguments the app reads keep their own entries", async ({ page, request }) => {
  const cursors: string[] = [];
  for (const limit of [2, 3]) {
    const response = await request.get(`/api/posts?author=rehearsal&limit=${limit}`);
    cursors.push(((await response.json()) as { next_cursor: string }).next_cursor);
  }
  const query = freshQuery();
  const bodies: string[] = [];
  for (const cursor of cursors) {
    const url = `/u/rehearsal?${query}&cursor=${encodeURIComponent(cursor)}`;
    expect((await request.get(url)).headers()["x-cache-status"]).toBe("MISS");
    const second = await request.get(url);
    expect(second.headers()["x-cache-status"]).toBe("HIT");
    bodies.push((await second.text()).match(/href="\/posts\/\d+"/g)?.join() ?? "");
  }
  expect(bodies[0]).not.toBe(bodies[1]);

  const home = `/?${freshQuery()}`;
  const note = page.getByText("Чтобы подписаться, сначала войдите.");
  await page.goto(home);
  await expect(note).toHaveCount(0);
  await page.goto(`${home}&login=required&fbclid=X`);
  await expect(note).toBeVisible();
});

test("arguments that nginx and the app would read differently are not cached", async ({ request }) => {
  const url = `/?${freshQuery()}`;
  for (const extra of ["log%69n=required", "LOGIN=required", "login=required&login=x", "cursor=a&r=1&cursor=b"]) {
    const response = await request.get(`${url}&${extra}`);
    expect(response.headers()["x-cache-status"], extra).toBe("BYPASS");
  }
  expect((await request.get(url)).headers()["x-cache-status"]).toBe("MISS");
});

test("a deleted post leaves the cache", async ({ request }) => {
  test.setTimeout(150_000);
  const sample = (await (await request.get("/api/posts/40")).json()) as { categories: { id: number }[] };
  expect((await request.post("/api/session", { data: { user_id: 1 } })).status()).toBe(204);
  const created = await request.post("/api/posts", {
    data: {
      text: "Тест проверяет, что удалённый пост уходит из кэша",
      media_url: "https://example.com/deleted.webp",
      category_ids: [sample.categories[0]?.id],
    },
  });
  expect(created.status()).toBe(201);
  const { id } = (await created.json()) as { id: number };
  // Without the session, so the pages come through the shared cache
  expect((await request.delete("/api/session")).status()).toBe(204);
  const url = `/posts/${id}?${freshQuery()}`;
  expect((await request.get(url)).status()).toBe(200);

  expect((await request.post("/api/session", { data: { user_id: 1 } })).status()).toBe(204);
  expect((await request.delete(`/api/posts/${id}`)).status()).toBe(204);
  expect((await request.delete("/api/session")).status()).toBe(204);
  expect((await request.get(url)).status(), "still cached").toBe(200);

  await new Promise((resolve) => setTimeout(resolve, PAGE_LIFETIME_MS + 2000));
  await expect.poll(async () => (await request.get(url)).status(), { timeout: 8000 }).toBe(404);
});

test("the public list of posts is cached for guests and signed-in readers", async ({ context, request }) => {
  const url = "/api/posts?author=rehearsal&limit=7";
  const cached = /^(HIT|STALE|UPDATING)$/;
  const first = await request.get(url);
  expect(first.status()).toBe(200);
  const second = await request.get(`${url}&fbclid=X`);
  expect(second.headers()["x-cache-status"]).toMatch(cached);
  expect(await second.text()).toBe(await first.text());
  const other = await request.get("/api/posts?author=anna&limit=7");
  expect(await other.text()).not.toBe(await first.text());

  await prepareSubscriber(context, 1);
  expect((await context.request.get(url)).headers()["x-cache-status"]).toMatch(cached);

  for (const extra of ["auth%6Fr=anna", "Author=anna", "author=anna", "limit=8"]) {
    const response = await request.get(`${url}&${extra}`);
    expect(response.headers()["x-cache-status"], extra).toBe("BYPASS");
  }
  expect(await (await request.get(url)).text()).toBe(await first.text());
  const wrongUrl = `/api/posts?cursor=wrong${Date.now()}`;
  for (let attempt = 0; attempt < 2; attempt += 1) {
    const wrong = await request.get(wrongUrl);
    expect(wrong.status()).toBeGreaterThanOrEqual(400);
    expect(wrong.status()).toBeLessThan(500);
    expect(wrong.headers()["x-cache-status"]).toBe("MISS");
  }
  const created = await request.post("/api/posts", { data: {} });
  expect(created.status()).toBeGreaterThanOrEqual(400);
  expect(created.headers()["x-cache-status"]).toBeUndefined();
});

test("every page has its own tab title", async ({ page }) => {
  const defaultTitle = "После семи: истории о городе, музыке и кухне";
  const description = page.locator('meta[name="description"]');
  const plain = (line: string) => line.replace(/\s+/g, " ").trim();

  const post = (await (await page.request.get("/api/posts/36")).json()) as { text: string };
  const [first = "", second] = post.text.split("\n").map(plain).filter(Boolean);
  await page.goto("/posts/36");
  await expect.poll(() => page.evaluate(() => document.title)).toBe(`${first} | После семи`);
  if (second) {
    await expect(description).toHaveAttribute("content", second);
  }

  const author = (await (await page.request.get("/api/users/rehearsal")).json()) as { name: string; bio: string };
  const phrase = plain(author.bio).replace(/\.$/, "");
  const expected = `${author.name}: ${phrase.charAt(0).toLocaleLowerCase("ru-RU")}${phrase.slice(1)} | После семи`;
  await page.goto("/u/rehearsal");
  await expect.poll(() => page.evaluate(() => document.title)).toBe(expected);
  await expect(description).toHaveAttribute("content", plain(author.bio));

  await page.goto("/feed");
  await expect(page).toHaveTitle("Моя лента | После семи");
  await page.goto("/");
  await expect(page).toHaveTitle(defaultTitle);
  for (const path of ["/posts/999999999", "/u/nobody_here"]) {
    const response = await page.goto(path);
    expect(response?.status(), path).toBe(404);
    await expect(page, path).toHaveTitle(defaultTitle);
  }
});

test("internal routes are not exposed", async ({ request }) => {
  for (const path of ["/internal/stats", "/admin/delay", "/%69nternal/stats"]) {
    expect((await request.get(path)).status(), path).toBe(404);
  }
});

test("a spoofed internal header changes nothing", async ({ request }) => {
  const forged = Buffer.from(JSON.stringify({ kind: "not_found" })).toString("base64");
  const response = await request.get(`/posts/35?${freshQuery()}`, { headers: { "x-page-data": forged } });
  expect(response.status()).toBe(200);
});

test("slow comments do not slow the page down", async ({ page, request }) => {
  compose(["up", "-d", "--wait", "comments"], { COMMENTS_DELAY_MS: "3000" });
  try {
    const url = `/posts/34?${freshQuery()}`;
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
      const response = await page.goto(`${path}?${freshQuery()}`);
      const elapsed = Date.now() - startedAt;
      console.log(`${path} with a hung backend: ${elapsed} ms`);
      expect(response?.status(), path).toBe(503);
      expect(elapsed, path).toBeLessThan(3000);
      await expect(page.getByRole("heading", { name: "Сервер не ответил" })).toBeVisible();
    }
    for (const path of ["/api/posts/33", `/api/posts/999${Date.now() % 1_000_000}/comments`]) {
      const startedAt = Date.now();
      expect((await page.request.get(path)).status(), path).toBe(504);
      expect(Date.now() - startedAt, path).toBeLessThan(3000);
    }
  } finally {
    compose(["unpause", "backend"]);
  }
});

test("with the backend down guests still get the expired page from the cache", async ({ request }) => {
  test.setTimeout(150_000);
  const url = `/posts/32?${freshQuery()}`;
  expect((await request.get(url)).status()).toBe(200);
  await new Promise((resolve) => setTimeout(resolve, PAGE_LIFETIME_MS + 2000));
  compose(["stop", "backend"]);
  try {
    for (let attempt = 0; attempt < 2; attempt += 1) {
      const response = await request.get(url);
      expect(response.status()).toBe(200);
      expect(response.headers()["x-cache-status"]).toMatch(/^(STALE|UPDATING)$/);
      expect(await response.text()).toContain("<h1");
    }
  } finally {
    compose(["start", "backend"]);
    compose(["up", "-d", "--wait"]);
  }
});
