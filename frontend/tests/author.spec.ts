import { type APIRequestContext, expect, type Page, test } from "@playwright/test";

import { AUTHOR_PAGE_SIZE } from "@/lib/backend";

import { AUTHOR_HANDLE, countVisibleWords, freshQuery } from "./helpers";

function readHrefs(page: Page, selector: string): Promise<(string | null)[]> {
  return page.locator(selector).evaluateAll((links) => links.map((link) => link.getAttribute("href")));
}

/** The page names its author once, so the authors of the listed posts come from the API. */
async function readAuthors(page: Page, request: APIRequestContext): Promise<string[]> {
  const authors: string[] = [];
  for (const href of await readHrefs(page, ".post-link")) {
    const post = (await (await request.get(`/api${href}`)).json()) as { author: { handle: string } };
    authors.push(post.author.handle);
  }
  return authors;
}

test("profile lists only the posts of its author", async ({ page, request }) => {
  await page.goto(`/u/${AUTHOR_HANDLE}?${freshQuery()}`);
  await expect(page.locator(".post-link")).toHaveCount(AUTHOR_PAGE_SIZE);
  expect(await readAuthors(page, request)).toEqual(Array(AUTHOR_PAGE_SIZE).fill(AUTHOR_HANDLE));
  expect(await countVisibleWords(page)).toBeLessThanOrEqual(150);
});

test("profile adds older posts under the shown ones", async ({ page, request }) => {
  await page.goto(`/u/${AUTHOR_HANDLE}?${freshQuery()}`);
  const address = page.url();
  const firstPage = await readHrefs(page, ".post-link");
  const more = page.getByRole("link", { name: "Показать ещё" });
  const nextAddress = (await more.getAttribute("href")) ?? "";
  await more.click();
  await expect.poll(() => page.locator(".post-link").count()).toBeGreaterThan(firstPage.length);
  expect(page.url()).toBe(address);
  const shown = await readHrefs(page, ".post-link");
  expect(shown.slice(0, firstPage.length)).toEqual(firstPage);
  expect(new Set(shown).size).toBe(shown.length);
  expect(new Set(await readAuthors(page, request))).toEqual(new Set([AUTHOR_HANDLE]));

  await page.goto(nextAddress);
  await expect(page.locator(".post-link").first()).toHaveAttribute("href", shown[firstPage.length] ?? "");
});

test("an author without posts gets an empty line", async ({ page }) => {
  await page.goto(`/u/vera?${freshQuery()}`);
  await expect(page.getByText("Пока ни одного поста.")).toBeVisible();
  await expect(page.locator(".post-link")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Показать ещё" })).toHaveCount(0);
});

test.describe("without scripts", () => {
  test.use({ javaScriptEnabled: false });

  test("the author's posts are still listed", async ({ page }) => {
    await page.goto(`/u/${AUTHOR_HANDLE}?${freshQuery()}`);
    await expect(page.locator(".post-link")).toHaveCount(AUTHOR_PAGE_SIZE);
  });
});
