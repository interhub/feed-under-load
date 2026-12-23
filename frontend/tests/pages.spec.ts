import { expect, type Page, test } from "@playwright/test";

import { HOME_PAGE_SIZE } from "@/lib/backend";

import { AUTHOR_HANDLE, logIn, prepareSubscriber } from "./helpers";

async function countVisibleWords(page: Page): Promise<number> {
  const text = await page.locator("body").innerText();
  return text.split(/\s+/).filter((word) => /[\p{L}\p{N}]/u.test(word)).length;
}

test("home shows posts and three demo logins", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: /^(Анна|Борис|Вера)$/ })).toHaveCount(3);
  await expect(page.locator("article")).toHaveCount(HOME_PAGE_SIZE);
  expect(await countVisibleWords(page)).toBeLessThanOrEqual(150);
});

test("home lists the newest post from the backend first", async ({ page, request }) => {
  const sample = (await (await request.get("/api/posts/40")).json()) as { categories: { id: number }[] };
  expect((await request.post("/api/session", { data: { user_id: 1 } })).status()).toBe(204);
  const created = await request.post("/api/posts", {
    data: {
      text: "Утка проверяет, что главная показывает свежий пост",
      media_url: "https://picsum.photos/seed/home-newest/800/600",
      category_ids: [sample.categories[0]?.id],
    },
  });
  expect(created.status()).toBe(201);
  const { id } = (await created.json()) as { id: number };
  try {
    const latest = (await (await request.get("/api/posts?limit=1")).json()) as { items: { id: number }[] };
    expect(latest.items[0]?.id).toBe(id);
    await page.goto(`/?probe=${Date.now()}`);
    await expect(page.locator(".post-link").first()).toHaveAttribute("href", `/posts/${id}`);
    expect(await countVisibleWords(page)).toBeLessThanOrEqual(150);
  } finally {
    expect((await request.delete(`/api/posts/${id}`)).status()).toBe(204);
  }
});

test("home pages on with the cursor button", async ({ page }) => {
  await page.goto(`/?probe=${Date.now()}`);
  const firstPage = await page.locator(".post-link").evaluateAll((links) => links.map((link) => link.getAttribute("href")));
  await page.getByRole("link", { name: "Ещё" }).click();
  await expect(page).toHaveURL(/\?cursor=/);
  await expect(page.locator(".post-link")).toHaveCount(HOME_PAGE_SIZE);
  for (const href of firstPage) {
    await expect(page.locator(`.post-link[href="${href}"]`)).toHaveCount(0);
  }
  expect(await countVisibleWords(page)).toBeLessThanOrEqual(150);
});

test("a cursor the backend rejects is a missing page, not a broken server", async ({ page }) => {
  await logIn(page, "Борис");
  for (const path of ["/feed?cursor=abc", "/?cursor=abc"]) {
    const response = await page.goto(path);
    expect(response?.status(), path).toBe(404);
    await expect(page.getByRole("heading", { name: "Здесь пусто" })).toBeVisible();
  }
});

test("post and author are in the server HTML, comments arrive from the client", async ({ page, request }) => {
  const html = await (await request.get("/posts/40")).text();
  expect(html).toContain("<h1>");
  expect(html).toContain(`href="/u/`);
  expect(html).not.toContain("comment-list");

  await page.goto("/posts/40");
  await expect(page.locator(".comment-list li")).toHaveCount(3);
  expect(await countVisibleWords(page)).toBeLessThanOrEqual(150);
});

test("profile has a subscribe button and stays short", async ({ page }) => {
  await page.goto(`/u/${AUTHOR_HANDLE}`);
  await expect(page.getByRole("button", { name: "Подписаться" })).toBeVisible();
  expect(await countVisibleWords(page)).toBeLessThanOrEqual(150);
});

test("a missing picture file shows the drawn placeholder", async ({ page }) => {
  await page.route("**/illustrations/*.webp", (route) => route.abort());
  await page.goto("/");
  await expect(page.locator(".blot")).toBeVisible();
});

test("unknown post and unknown author answer 404 with a friendly page", async ({ page }) => {
  for (const path of ["/posts/999999", "/posts/abc", "/u/nobody_here"]) {
    const response = await page.goto(path);
    expect(response?.status(), path).toBe(404);
    await expect(page.getByRole("heading", { name: "Здесь пусто" })).toBeVisible();
  }
});

test("guest feed invites to log in", async ({ page }) => {
  await page.goto("/feed");
  await expect(page.getByRole("link", { name: "Войти" })).toBeVisible();
});

test("my feed pages with the cursor button", async ({ page, context }) => {
  await prepareSubscriber(context, 3);
  for (const handle of ["mops_official", AUTHOR_HANDLE]) {
    const author = (await (await context.request.get(`/api/users/${handle}`)).json()) as { id: number };
    await context.request.post("/api/follows", {
      data: { target_type: "author", target_id: author.id },
    });
  }
  await context.clearCookies();
  await logIn(page, "Вера");

  const more = page.getByRole("link", { name: "Ещё" });
  await expect(async () => {
    await page.reload();
    await expect(more).toBeVisible({ timeout: 1000 });
  }).toPass({ timeout: 20_000 });
  expect(await countVisibleWords(page)).toBeLessThanOrEqual(150);
  const firstPage = await page.locator(".post-link").evaluateAll((links) => links.map((link) => link.getAttribute("href")));

  await more.click();
  await expect(page).toHaveURL(/cursor=/);
  await expect(page.locator(`.post-link[href="${firstPage[0]}"]`)).toHaveCount(0);
  await expect(page.locator(".post-link").first()).toBeVisible();
});

test("comments slower than 1.2 s give way to a note", async ({ page }) => {
  await page.route("**/api/posts/*/comments", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 3000));
    await route.abort().catch(() => {});
  });
  await page.goto("/posts/39");
  await expect(page.getByText("Комментарии загрузим позже.")).toBeVisible({ timeout: 2500 });
});

test("an unavailable answer and a broken one show the same note", async ({ page }) => {
  for (const body of ['{"status":"unavailable","items":[]}', "not json"]) {
    await page.route("**/api/posts/*/comments", (route) => route.fulfill({ body, contentType: "application/json" }));
    await page.goto("/posts/38");
    await expect(page.getByText("Комментарии загрузим позже.")).toBeVisible();
    await page.unroute("**/api/posts/*/comments");
  }
});
