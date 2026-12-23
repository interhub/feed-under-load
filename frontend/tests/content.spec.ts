import { type APIRequestContext, expect, type Page, test } from "@playwright/test";

import { freshQuery, queryDatabase } from "./helpers";

const LONG_WORD = "ква".repeat(80);
const LONG_TEXT = `${Array.from({ length: 45 }, (_, index) => `слово${index + 1}`).join(" ")} ${LONG_WORD}`;

async function withPost(request: APIRequestContext, text: string, check: (id: number) => Promise<void>) {
  const sample = (await (await request.get("/api/posts/40")).json()) as { categories: { id: number }[] };
  expect((await request.post("/api/session", { data: { user_id: 1 } })).status()).toBe(204);
  const created = await request.post("/api/posts", {
    data: {
      text,
      media_url: "https://picsum.photos/seed/content/800/600",
      category_ids: [sample.categories[0]?.id],
    },
  });
  expect(created.status()).toBe(201);
  const { id } = (await created.json()) as { id: number };
  try {
    await check(id);
  } finally {
    expect((await request.delete(`/api/posts/${id}`)).status()).toBe(204);
  }
}

function hasSideScroll(page: Page): Promise<boolean> {
  return page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
}

test("the heading holds the first line, the rest keeps its line breaks", async ({ page, request }) => {
  await withPost(request, "Список:\n1. Хлеб\n2. Молоко", async (id) => {
    await page.goto(`/posts/${id}?${freshQuery()}`);
    await expect(page.locator("h1")).toHaveText("Список:", { useInnerText: true });
    expect(await page.locator(".post-text").innerText()).toBe("1. Хлеб\n2. Молоко");
  });
});

test("a long comment is shown in full and its long word wraps", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await page.route("**/api/posts/*/comments", (route) =>
    route.fulfill({ json: { status: "ok", items: [{ id: 1, author_name: "Анна", text: LONG_TEXT }] } }),
  );
  await page.goto("/posts/38");
  await expect(page.locator(".comment-list li p")).toHaveText(LONG_TEXT);
  expect(await hasSideScroll(page)).toBe(false);
});

test("a long author bio is shown in full and its long word wraps", async ({ page }) => {
  const readBio = "select bio from users where handle = 'morning_run'";
  const writeBio = (bio: string) =>
    queryDatabase(`update users set bio = '${bio.replaceAll("'", "''")}' where handle = 'morning_run'`);
  const original = queryDatabase(readBio);
  writeBio(LONG_TEXT);
  try {
    await page.setViewportSize({ width: 390, height: 800 });
    await page.goto(`/u/morning_run?${freshQuery()}`);
    await expect(page.locator(".lead")).toHaveText(LONG_TEXT);
    expect(await hasSideScroll(page)).toBe(false);
  } finally {
    writeBio(original);
  }
});

test("a 503 comments answer shows the note", async ({ page }) => {
  await page.route("**/api/posts/*/comments", (route) =>
    route.fulfill({ status: 503, json: { status: "unavailable" } }),
  );
  await page.goto("/posts/38");
  await expect(page.getByText("Комментарии загрузим позже.")).toBeVisible();
});
